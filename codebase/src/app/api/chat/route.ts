import { NextRequest, NextResponse } from "next/server";
import { getDocument, docStore } from "@/lib/store";
import { formatPageList, parsePageNumbers } from "@/lib/pageParser";
import { answerAboutPages, classifyDependencyIntent, resolvePageReference, type PageReferenceResolution } from "@/lib/openai";
import type { ChatRequestBody, ChatResponseBody, ChatMessageItem, ToolCallTrace } from "@/types";

const HISTORY_TURNS_SENT_TO_BACKEND = 8;

type Lang = "vi" | "en";

// These two strings are the single source of truth for "the assistant just
// suggested prerequisite slides" -- used both to BUILD the reply (below) and
// to DETECT it again on the next turn in extractContextFromHistory(). They
// must stay in sync with each other, in whichever language the reply was
// actually generated in.
const DEPENDENCY_SUGGESTION_MARKER_VI = "thiếu ngữ cảnh tiền đề";
const DEPENDENCY_SUGGESTION_MARKER_EN = "missing prerequisite context";

export const runtime = "nodejs";

export async function POST(request: NextRequest) {
  let body: ChatRequestBody;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Invalid request body." }, { status: 400 });
  }

  const { docId, message, currentPage, history = [] } = body;
  if (!docId || !message?.trim()) {
    return NextResponse.json({ error: "docId and message are required." }, { status: 400 });
  }

  let doc = getDocument(docId);
  if (!doc) {
    for (const d of docStore.values()) {
      if (d.backendLectureId === docId || d.docId === docId) {
        doc = d;
        break;
      }
    }
  }

  if (!doc) {
    doc = {
      docId: docId,
      backendLectureId: docId,
      fileName: `${docId}.pdf`,
      type: "pdf",
      pages: Array.from({ length: 44 }, (_, i) => ({ page: i + 1, text: "" })),
      createdAt: Date.now(),
    };
  }

  const parseTrace: ToolCallTrace[] = [];
  const lang: Lang = inferOutputLanguage(message);

  const priorAssistantTurn = [...history].reverse().find((h) => h.role === "assistant");

  let resolution: PageReferenceResolution;
  try {
    resolution = await resolvePageReference({
      fileName: doc.fileName,
      pageCount: doc.pages.length,
      currentPage,
      message,
      previousCitedPages: priorAssistantTurn?.citedPages || [],
      previousAssistantMessage: priorAssistantTurn?.content,
    });
    parseTrace.push({
      step: parseTrace.length + 1,
      actor: "system",
      tool: "resolvePageReference",
      inputSummary: `message=${message}`,
      outputSummary: `pages=${JSON.stringify(resolution.pages)}, useCurrentPage=${resolution.useCurrentPage}, isTopicQuery=${resolution.isTopicQuery}`,
      status: "ok",
    });
  } catch (err) {
    // LLM-driven resolution is the primary path; the regex parser is only a
    // safety net so one flaky API call doesn't take the whole feature down.
    console.warn("resolvePageReference failed; falling back to regex page parsing.", err);
    const regexPages = parsePageNumbers(message);
    resolution = {
      pages: regexPages,
      useCurrentPage: regexPages.length === 0 && shouldUseCurrentPageFallback(message),
      isTopicQuery: false,
    };
    parseTrace.push({
      step: parseTrace.length + 1,
      actor: "system",
      tool: "resolvePageReference",
      inputSummary: `message=${message}`,
      outputSummary: `LLM resolution failed (${
        err instanceof Error ? err.message : "unknown error"
      }); used regex fallback: pages=${JSON.stringify(regexPages)}`,
      status: "error",
    });
  }

  let requestedPages = resolution.pages;
  let usedCurrentPage = false;

  const context = await extractContextFromHistory(history, message, requestedPages);
  let effectiveSlideIds = context.combinedSlideIds;

  parseTrace.push({
    step: parseTrace.length + 1,
    actor: "system",
    tool: "extractContextFromHistory",
    inputSummary: `requestedPages=${JSON.stringify(requestedPages)}`,
    outputSummary: `combinedContext=${JSON.stringify(effectiveSlideIds)}, acceptedDeps=${JSON.stringify(context.acceptedSlideIds)}, skipCheck=${context.skipCheck}`,
    status: "ok",
  });

  if (effectiveSlideIds.length === 0) {
    const viewedPageExists =
      typeof currentPage === "number" && doc.pages.some((p) => p.page === currentPage);
    if (viewedPageExists && resolution.useCurrentPage) {
      effectiveSlideIds = [currentPage as number];
      requestedPages = [currentPage as number];
      usedCurrentPage = true;
      parseTrace.push({
        step: parseTrace.length + 1,
        actor: "system",
        tool: "useCurrentPageFallback",
        inputSummary: `currentPage=${currentPage}`,
        outputSummary: `slide_ids=${JSON.stringify(effectiveSlideIds)}`,
        status: "ok",
      });
    } else {
      parseTrace.push({
        step: parseTrace.length + 1,
        actor: "system",
        tool: "routeTopicQueryToBackend",
        inputSummary: `message=${message}`,
        outputSummary: "slide_ids=[]; backend should search by topic",
        status: "ok",
      });
    }
  }

  const validPages = doc.pages.filter((p) => effectiveSlideIds.includes(p.page));
  const invalidPages = effectiveSlideIds.filter((n) => !doc.pages.some((p) => p.page === n));

  if (effectiveSlideIds.length > 0 && validPages.length === 0) {
    const reply: ChatResponseBody = {
      reply: invalidPagesMessage(lang, doc.fileName, invalidPages, doc.pages.length),
      citedPages: [],
      invalidPages,
      toolCalls: parseTrace,
    };
    return NextResponse.json(reply);
  }

  try {
    const backendAnswer = await summarizeWithBackend(
      doc.backendLectureId,
      effectiveSlideIds,
      message,
      lang,
      context.acceptedSlideIds,
      context.includeDeps,
      context.skipCheck,
      history
    );
    const answer =
      backendAnswer?.reply ??
      (validPages.length > 0
        ? await answerAboutPages(doc.fileName, validPages, message)
        : topicSearchUnavailableMessage(lang));
    const invalidNote = invalidPagesNote(lang, invalidPages);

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
  query: string,
  lang: Lang,
  acceptedDependencySlideIds: number[] = [],
  includeDependencies: boolean = false,
  skipDependencyCheck: boolean = false,
  history: ChatMessageItem[] = []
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
        output_language: lang,
        include_dependencies: includeDependencies || acceptedDependencySlideIds.length > 0,
        accepted_dependency_slide_ids: acceptedDependencySlideIds,
        skip_dependency_check: skipDependencyCheck,
        // Real multi-turn memory for the backend LLM agent, instead of it only
        // ever seeing this one flattened request.
        history: history.slice(-HISTORY_TURNS_SENT_TO_BACKEND).map((h) => ({ role: h.role, content: h.content })),
      }),
    });
    if (!res.ok) return null;
    const data = (await res.json()) as BackendSummaryResponse;
    const toolCalls = (data.tool_calls || []).map(toClientToolCall);
    if (data.status === "dependency_confirmation_required") {
      const suggestions = data.suggested_dependencies || [];
      // This reply embeds `reason` text the backend LLM generated (unlike the
      // other boilerplate builders below, which are pure developer strings) --
      // it was asked to write that in `output_language`, but that instruction
      // isn't always followed. Rather than trust the student's own query
      // wording and risk a mismatched "Thêm slide: <English reason>" line, pick
      // the wrapper language from what the agent actually returned, so the
      // whole message is internally consistent.
      const replyLang = suggestions.length > 0 ? inferOutputLanguage(suggestions.map((d) => d.reason).join(" ")) : lang;
      return {
        reply: dependencyConfirmationReply(replyLang, suggestions),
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

function extractSuggestedSlidesFromText(text: string): number[] {
  const slides: number[] = [];
  const matches = text.matchAll(/(?:Add slide|Slide|slide)\s+(\d+)/gi);
  for (const match of matches) {
    const num = parseInt(match[1], 10);
    if (!isNaN(num) && !slides.includes(num)) {
      slides.push(num);
    }
  }
  return slides;
}

async function extractContextFromHistory(
  history: ChatMessageItem[],
  currentMessage: string,
  currentRequestedPages: number[]
) {
  const noPendingSuggestion = {
    combinedSlideIds: currentRequestedPages,
    acceptedSlideIds: [] as number[],
    includeDeps: false,
    skipCheck: false,
  };

  if (!history || history.length < 1) return noPendingSuggestion;

  // Explicit, unambiguous imperative to skip dependency checking (works even
  // without a pending suggestion). This narrow keyword list is fine to keep as
  // a fast local heuristic -- it's not the fragile part. The fragile part was
  // classifying an ambiguous yes/no *reply* to our own suggestion below, which
  // is now handled by the LLM instead of a long guessed keyword list.
  const isExplicitSkipInstruction = /\b(chỉ|duy nhất|không cần|bỏ qua|ignore|skip|only|chỉ tóm tắt)\b/i.test(
    currentMessage.toLowerCase()
  );
  if (isExplicitSkipInstruction && currentRequestedPages.length > 0) {
    return { combinedSlideIds: currentRequestedPages, acceptedSlideIds: [], includeDeps: false, skipCheck: true };
  }

  const reversed = [...history].reverse();
  const lastAssistant = reversed.find((h) => h.role === "assistant");
  if (!lastAssistant) return noPendingSuggestion;

  const isDependencySuggestion =
    lastAssistant.content.includes(DEPENDENCY_SUGGESTION_MARKER_EN) ||
    lastAssistant.content.includes(DEPENDENCY_SUGGESTION_MARKER_VI);
  if (!isDependencySuggestion) return noPendingSuggestion;

  const previousCitedPages = lastAssistant.citedPages || [];
  const suggestedSlides = extractSuggestedSlidesFromText(lastAssistant.content);
  const allHistoricalSlides = Array.from(new Set([...previousCitedPages, ...suggestedSlides]));

  const intent = await classifyDependencyIntent(currentMessage);

  if (intent === "reject") {
    return { combinedSlideIds: currentRequestedPages, acceptedSlideIds: [], includeDeps: false, skipCheck: true };
  }

  if (intent === "accept" && allHistoricalSlides.length > 0) {
    const combined = Array.from(new Set([...allHistoricalSlides, ...currentRequestedPages]));
    const accepted = combined.filter((p) => !previousCitedPages.includes(p));
    return {
      combinedSlideIds: combined,
      acceptedSlideIds: accepted.length > 0 ? accepted : combined,
      includeDeps: true,
      skipCheck: false,
    };
  }

  return noPendingSuggestion;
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

function inferOutputLanguage(query: string): Lang {
  return /[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]/i.test(query)
    ? "vi"
    : "en";
}

// --- Bilingual (vi/en) user-facing reply builders. -------------------------
// Everything below is developer-written boilerplate that the LLM never sees
// or generates, so `output_language` alone doesn't make it follow the
// student's language automatically -- it has to be branched explicitly here.

function dependencyConfirmationReply(
  lang: Lang,
  suggestions: NonNullable<BackendSummaryResponse["suggested_dependencies"]>
): string {
  const lines = suggestions.map((dep) =>
    lang === "vi"
      ? `- Thêm slide ${dep.slide_id}: ${dep.reason} (cần cho slide ${dep.required_by.join(", ")})`
      : `- Add slide ${dep.slide_id}: ${dep.reason} (needed by slide${
          dep.required_by.length > 1 ? "s" : ""
        } ${dep.required_by.join(", ")})`
  );
  if (lang === "vi") {
    return (
      `Slide này có thể ${DEPENDENCY_SUGGESTION_MARKER_VI}. (Các) slide gốc được đề xuất:\n` +
      lines.join("\n") +
      "\n\nHỏi lại kèm các slide đó, hoặc nói bạn muốn tiếp tục mà không cần chúng."
    );
  }
  return (
    `This slide may be ${DEPENDENCY_SUGGESTION_MARKER_EN}. Suggested source slide(s):\n` +
    lines.join("\n") +
    "\n\nAsk again including those slides, or say you want to continue without them."
  );
}

function invalidPagesMessage(lang: Lang, fileName: string, invalidPages: number[], pageCount: number): string {
  const plural = invalidPages.length > 1;
  const pageList = formatPageList(invalidPages);
  if (lang === "vi") {
    return `${plural ? "Các trang" : "Trang"} ${pageList} không tồn tại trong "${fileName}" - tài liệu này có ${pageCount} trang. Vui lòng hỏi về một trang từ 1 đến ${pageCount}.`;
  }
  return `Page${plural ? "s" : ""} ${pageList} ${plural ? "don't" : "doesn't"} exist in "${fileName}" - it has ${pageCount} page${
    pageCount > 1 ? "s" : ""
  }. Please ask about a page between 1 and ${pageCount}.`;
}

function invalidPagesNote(lang: Lang, invalidPages: number[]): string {
  if (invalidPages.length === 0) return "";
  const plural = invalidPages.length > 1;
  const pageList = formatPageList(invalidPages);
  if (lang === "vi") {
    return `\n\n(Lưu ý: ${plural ? "các trang" : "trang"} ${pageList} không tồn tại trong tài liệu này nên đã bị bỏ qua.)`;
  }
  return `\n\n(Note: page${plural ? "s" : ""} ${pageList} ${plural ? "don't" : "doesn't"} exist in this document and ${
    plural ? "were" : "was"
  } skipped.)`;
}

function topicSearchUnavailableMessage(lang: Lang): string {
  return lang === "vi"
    ? `Tôi chỉ có thể tìm theo chủ đề trong bài giảng này khi có kết nối tới lecture backend. Hãy nêu rõ một slide cụ thể, ví dụ "Tóm tắt slide 6".`
    : `I can search this lecture by topic only when the lecture backend is available. Try naming a specific slide, such as "Summarize slide 6".`;
}
