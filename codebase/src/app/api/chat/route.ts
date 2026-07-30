import { NextRequest, NextResponse } from "next/server";
import { getDocument } from "@/lib/store";
import { formatPageList, parsePageNumbers } from "@/lib/pageParser";
import { answerAboutPages } from "@/lib/openai";
import type { ChatRequestBody, ChatResponseBody, ToolCallTrace } from "@/types";

export const runtime = "nodejs";

export async function POST(request: NextRequest) {
  let body: ChatRequestBody;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid request body." }, { status: 400 });
  }

  const { docId, message, currentPage } = body;
  if (!docId || !message?.trim()) {
    return NextResponse.json({ error: "docId and message are required." }, { status: 400 });
  }

  const doc = getDocument(docId);
  if (!doc) {
    return NextResponse.json(
      { error: "This document is no longer available on the server. Please upload it again." },
      { status: 404 }
    );
  }

  const parseTrace: ToolCallTrace[] = [];
  let requestedPages = parsePageNumbers(message);
  let usedCurrentPage = false;
  parseTrace.push({
    step: 1,
    actor: "system",
    tool: "parsePageNumbers",
    inputSummary: `message=${message}`,
    outputSummary: `slide_ids=${JSON.stringify(requestedPages)}`,
    status: "ok",
  });

  if (requestedPages.length === 0) {
    const viewedPageExists =
      typeof currentPage === "number" && doc.pages.some((p) => p.page === currentPage);
    if (viewedPageExists && shouldUseCurrentPageFallback(message)) {
      requestedPages = [currentPage as number];
      usedCurrentPage = true;
      parseTrace.push({
        step: 2,
        actor: "system",
        tool: "useCurrentPageFallback",
        inputSummary: `currentPage=${currentPage}`,
        outputSummary: `slide_ids=${JSON.stringify(requestedPages)}`,
        status: "ok",
      });
    } else {
      parseTrace.push({
        step: 2,
        actor: "system",
        tool: "routeTopicQueryToBackend",
        inputSummary: `message=${message}`,
        outputSummary: "slide_ids=[]; backend should search by topic",
        status: "ok",
      });
    }
  }

  const validPages = doc.pages.filter((p) => requestedPages.includes(p.page));
  const invalidPages = requestedPages.filter((n) => !doc.pages.some((p) => p.page === n));

  if (requestedPages.length > 0 && validPages.length === 0) {
    const plural = invalidPages.length > 1;
    const reply: ChatResponseBody = {
      reply: `Page${plural ? "s" : ""} ${formatPageList(invalidPages)} ${
        plural ? "don't" : "doesn't"
      } exist in "${doc.fileName}" - it has ${doc.pages.length} page${
        doc.pages.length > 1 ? "s" : ""
      }. Please ask about a page between 1 and ${doc.pages.length}.`,
      citedPages: [],
      invalidPages,
      toolCalls: parseTrace,
    };
    return NextResponse.json(reply);
  }

  try {
    const backendAnswer = await summarizeWithBackend(doc.backendLectureId, requestedPages, message);
    const answer =
      backendAnswer?.reply ??
      (validPages.length > 0
        ? await answerAboutPages(doc.fileName, validPages, message)
        : `I can search this lecture by topic only when the lecture backend is available. Try naming a specific slide, such as "Summarize slide 6".`);
    const invalidPlural = invalidPages.length > 1;
    const invalidNote =
      invalidPages.length > 0
        ? `\n\n(Note: page${invalidPlural ? "s" : ""} ${formatPageList(invalidPages)} ${
            invalidPlural ? "don't" : "doesn't"
          } exist in this document and ${invalidPlural ? "were" : "was"} skipped.)`
        : "";

    const fallbackTrace: ToolCallTrace[] = backendAnswer
      ? []
      : [
          {
            step: parseTrace.length + 1,
            actor: "system",
            tool: "answerAboutPagesFallback",
            inputSummary: `validPages=${validPages.map((p) => p.page).join(",")}`,
            outputSummary: "used Next local grounded-answer fallback",
            status: "ok",
          },
        ];
    const reply: ChatResponseBody = {
      reply: answer + invalidNote,
      citedPages: backendAnswer?.citedPages ?? validPages.map((p) => p.page),
      invalidPages,
      cacheHit: backendAnswer?.cacheHit,
      toolCalls: renumberToolCalls([...parseTrace, ...(backendAnswer?.toolCalls || []), ...fallbackTrace]),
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

interface BackendToolCallTrace {
  step: number;
  actor: "system" | "agent" | "tool";
  tool: string;
  input_summary: string;
  output_summary: string;
  status: "ok" | "skipped" | "error";
}

interface BackendSummaryResponse {
  status: "completed" | "dependency_confirmation_required";
  summary?: string;
  selected_slide_ids?: number[];
  included_slide_ids?: number[];
  source_slides?: number[];
  suggested_dependencies?: Array<{
    slide_id: number;
    required_by: number[];
    reason: string;
    is_essential: boolean;
  }>;
  cache_hit?: boolean;
  tool_calls?: BackendToolCallTrace[];
}

async function summarizeWithBackend(
  lectureId: string | undefined,
  slideIds: number[],
  query: string
): Promise<{ reply: string; citedPages: number[]; cacheHit: boolean; toolCalls: ToolCallTrace[] } | null> {
  if (!lectureId) return null;
  const backendUrl = process.env.AI_BACKEND_URL || "http://127.0.0.1:8000";
  try {
    const res = await fetch(`${backendUrl}/api/summarize-lecture`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        lecture_id: lectureId,
        slide_ids: slideIds,
        query,
        summary_mode: inferSummaryMode(query),
        output_language: inferOutputLanguage(query),
        include_dependencies: false,
        accepted_dependency_slide_ids: [],
      }),
    });
    if (!res.ok) return null;
    const data = (await res.json()) as BackendSummaryResponse;
    const toolCalls = (data.tool_calls || []).map(toClientToolCall);
    if (data.status === "dependency_confirmation_required") {
      const suggestions = data.suggested_dependencies || [];
      const lines = suggestions.map(
        (dep) =>
          `- Add slide ${dep.slide_id}: ${dep.reason} (needed by slide${
            dep.required_by.length > 1 ? "s" : ""
          } ${dep.required_by.join(", ")})`
      );
      return {
        reply:
          "This slide may be missing prerequisite context. Suggested source slide(s):\n" +
          lines.join("\n") +
          "\n\nAsk again including those slides, or say you want to continue without them.",
        citedPages: data.selected_slide_ids || slideIds,
        cacheHit: false,
        toolCalls,
      };
    }
    return {
      reply: data.summary || "",
      citedPages: data.source_slides || data.included_slide_ids || slideIds,
      cacheHit: Boolean(data.cache_hit),
      toolCalls,
    };
  } catch (err) {
    console.warn("Lecture backend chat unavailable; using local fallback.", err);
    return null;
  }
}

function toClientToolCall(call: BackendToolCallTrace): ToolCallTrace {
  return {
    step: call.step,
    actor: call.actor,
    tool: call.tool,
    inputSummary: call.input_summary,
    outputSummary: call.output_summary,
    status: call.status,
  };
}

function renumberToolCalls(calls: ToolCallTrace[]): ToolCallTrace[] {
  return calls.map((call, index) => ({ ...call, step: index + 1 }));
}

function shouldUseCurrentPageFallback(query: string): boolean {
  const lower = query.toLowerCase();
  if (/\b(this|current)\s+(slide|page)\b/.test(lower)) return true;
  if (/(slide|trang)\s+(này|nay|hiện tại|hien tai|đang xem|dang xem)/i.test(lower)) {
    return true;
  }
  return /(cụ thể hơn|cu the hon|nói rõ hơn|noi ro hon|giải thích thêm|giai thich them)/i.test(lower);
}

function inferSummaryMode(query: string): "brief" | "detailed" | "study_notes" {
  const lower = query.toLowerCase();
  if (/\b(brief|short|quick|ngắn|tóm tắt nhanh)\b/.test(lower)) return "brief";
  if (/\b(detailed|detail|chi tiết|kỹ)\b/.test(lower)) return "detailed";
  return "study_notes";
}

function inferOutputLanguage(query: string): "vi" | "en" {
  return /[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]/i.test(query)
    ? "vi"
    : "en";
}
