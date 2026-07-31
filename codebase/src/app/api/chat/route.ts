import { NextRequest, NextResponse } from "next/server";
import { getDocument } from "@/lib/store";
import { formatPageList, parsePageNumbers } from "@/lib/pageParser";
import { answerAboutPages } from "@/lib/openai";
import type { ChatRequestBody, ChatResponseBody } from "@/types";

export const runtime = "nodejs";

// Keeps a spam/paste-bomb message from ballooning token cost and request
// size — generous enough for any real question about a page.
const MAX_MESSAGE_LENGTH = 2000;

export async function POST(request: NextRequest) {
  let body: ChatRequestBody;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error: "Invalid request body." },
      { status: 400 }
    );
  }

  const { docId, message, currentPage } = body;

  if (typeof docId !== "string" || !docId) {
    return NextResponse.json(
      { error: "docId and message are required." },
      { status: 400 }
    );
  }
  if (typeof message !== "string" || !message.trim()) {
    return NextResponse.json(
      { error: "docId and message are required." },
      { status: 400 }
    );
  }
  if (message.length > MAX_MESSAGE_LENGTH) {
    return NextResponse.json(
      {
        error: `Message is too long (max ${MAX_MESSAGE_LENGTH} characters).`,
      },
      { status: 400 }
    );
  }
  if (currentPage !== undefined && typeof currentPage !== "number") {
    return NextResponse.json(
      { error: "currentPage must be a number." },
      { status: 400 }
    );
  }

  const doc = getDocument(docId);
  if (!doc) {
    return NextResponse.json(
      {
        error:
          "This document is no longer available on the server. Please upload it again.",
      },
      { status: 404 }
    );
  }

  let requestedPages = parsePageNumbers(message);
  let usedCurrentPage = false;

  // No page number named explicitly — fall back to whatever page is
  // currently on screen. Users naturally say "summarize this slide" /
  // "what does this mean" while looking at a page rather than always
  // stating its number; grounding on the viewed page instead of refusing
  // is what makes that work without guessing at unseen pages.
  if (requestedPages.length === 0) {
    const viewedPageExists =
      typeof currentPage === "number" &&
      doc.pages.some((p) => p.page === currentPage);
    if (viewedPageExists) {
      requestedPages = [currentPage as number];
      usedCurrentPage = true;
    } else {
      const reply: ChatResponseBody = {
        reply: `I can summarize specific pages of "${doc.fileName}" (${doc.pages.length} pages total). Try something like "Summarize page 3" or "Summarize pages 2, 4, and 5".`,
        citedPages: [],
        invalidPages: [],
      };
      return NextResponse.json(reply);
    }
  }

  const validPages = doc.pages.filter((p) => requestedPages.includes(p.page));
  const invalidPages = requestedPages.filter(
    (n) => !doc.pages.some((p) => p.page === n)
  );

  // Every requested page is out of range — refuse honestly instead of
  // hallucinating a summary with no source.
  if (validPages.length === 0) {
    const plural = invalidPages.length > 1;
    const reply: ChatResponseBody = {
      reply: `Page${plural ? "s" : ""} ${formatPageList(invalidPages)} ${
        plural ? "don't" : "doesn't"
      } exist in "${doc.fileName}" — it has ${doc.pages.length} page${
        doc.pages.length > 1 ? "s" : ""
      }. Please ask about a page between 1 and ${doc.pages.length}.`,
      citedPages: [],
      invalidPages,
    };
    return NextResponse.json(reply);
  }

  try {
    const answer = await answerAboutPages(doc.fileName, validPages, message);
    const invalidPlural = invalidPages.length > 1;
    const invalidNote =
      invalidPages.length > 0
        ? `\n\n(Note: page${invalidPlural ? "s" : ""} ${formatPageList(
            invalidPages
          )} ${invalidPlural ? "don't" : "doesn't"} exist in this document and ${
            invalidPlural ? "were" : "was"
          } skipped.)`
        : "";

    const reply: ChatResponseBody = {
      reply: answer + invalidNote,
      citedPages: validPages.map((p) => p.page),
      invalidPages,
      usedCurrentPage,
    };
    return NextResponse.json(reply);
  } catch (err) {
    console.error("OpenAI call failed:", err);
    return NextResponse.json(
      { error: "The AI assistant is unavailable right now. Please try again." },
      { status: 502 }
    );
  }
}
