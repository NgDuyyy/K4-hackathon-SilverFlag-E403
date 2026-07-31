import OpenAI from "openai";
import type { DocPage } from "@/types";

const MODEL = process.env.OPENAI_MODEL || "gpt-4o-mini";

let cachedClient: OpenAI | null = null;
function getClient(): OpenAI {
  if (!cachedClient) {
    // Reads OPENAI_API_KEY from the environment.
    cachedClient = new OpenAI();
  }
  return cachedClient;
}

/**
 * Answers the student's question grounded strictly in the given pages'
 * extracted text — nothing else. This is the core fix for the pain point
 * this prototype targets: the VLearn tutor answering "trang X" questions
 * with "not found" instead of a grounded, cited answer. Handles both an
 * explicit "summarize page N" and a free-form question about a page
 * ("what does this mean", "how many steps are on page 3").
 */
export async function answerAboutPages(
  fileName: string,
  selectedPages: DocPage[],
  question: string
): Promise<string> {
  const context = selectedPages
    .map((p) => `--- Page ${p.page} ---\n${p.text}`)
    .join("\n\n");
  const pageNumbers = selectedPages.map((p) => p.page).join(", ");

  const system = `You are a study assistant answering a student's question about a lecture document.
Ground rules:
- Use ONLY the page content provided below. Never use outside knowledge or guess at content you were not given.
- Answer ONLY using the requested pages — do not describe or reference other pages.
- Every point must be traceable to the provided text; prefix each point with its page number, e.g. "[Page 3] ...".
- If a page's provided content is empty, garbled, or clearly insufficient to answer, say so plainly instead of inventing content.
- Answer the student's actual question. If they asked for a summary (or didn't ask anything specific), give a concise summary; if they asked something specific (e.g. "how many steps", "what does this mean"), answer that directly instead of a generic summary.
- Be concise — a short answer, not a full re-transcription.
- Respond in the same language the student used in their question.`;

  const userContent = `Document: ${fileName}
Page(s): ${pageNumbers}

${context}

Student's question: ${question}`;

  const response = await getClient().chat.completions.create({
    model: MODEL,
    max_tokens: 1024,
    messages: [
      { role: "system", content: system },
      { role: "user", content: userContent },
    ],
  });

  const choice = response.choices[0];
  if (!choice) return "";

  if (choice.finish_reason === "content_filter") {
    return "I wasn't able to generate an answer for this request. Please try rephrasing, or ask about different pages.";
  }

  return choice.message?.content?.trim() || "";
}

export type DependencyIntent = "accept" | "reject" | "unclear";

/**
 * Classifies a short reply given right after the assistant suggested including
 * prerequisite ("dependency") slides/pages. Previously this was a fixed list of
 * English/Vietnamese keyword regexes (isAffirmative/isRejectionOrInsistence),
 * which only matched phrasing the author anticipated and silently misfired on
 * anything else (and duplicated the same "short confirmation" judgment call the
 * backend's own system prompt makes). Using the LLM here makes that judgment
 * once, consistently, for arbitrary phrasing in either language.
 */
export async function classifyDependencyIntent(message: string): Promise<DependencyIntent> {
  try {
    const response = await getClient().chat.completions.create({
      model: MODEL,
      max_tokens: 5,
      temperature: 0,
      messages: [
        {
          role: "system",
          content:
            'The assistant just suggested including extra prerequisite slides/pages before answering. ' +
            'Classify the student\'s reply as exactly one word:\n' +
            '"accept" - they agree to include the suggested slides (e.g. "yes", "ok", "đồng ý", "thêm vào", "tóm tắt cả đi").\n' +
            '"reject" - they want to skip the suggestion and continue with only the original slides (e.g. "no", "skip it", "chỉ cần slide đó thôi", "bỏ qua").\n' +
            '"unclear" - the message is a new, unrelated question or request rather than a yes/no reply to the suggestion.\n' +
            "Respond with only that one word, nothing else.",
        },
        { role: "user", content: message },
      ],
    });
    const raw = response.choices[0]?.message?.content?.trim().toLowerCase() || "";
    if (raw.includes("accept")) return "accept";
    if (raw.includes("reject")) return "reject";
    return "unclear";
  } catch (err) {
    console.warn("classifyDependencyIntent: LLM call failed, treating as unclear.", err);
    return "unclear";
  }
}

export interface PageReferenceResolution {
  /** Concrete page/slide numbers the message refers to (explicit or resolved
   * from context). May include numbers outside the document's actual page
   * range exactly as the student typed them, so the caller can still show a
   * helpful "page N doesn't exist" message instead of silently dropping it. */
  pages: number[];
  /** True only when the student clearly means the page they're currently
   * viewing and named no other page (e.g. "trang này", "explain this more"). */
  useCurrentPage: boolean;
  /** True when the message asks about a topic/concept in general with no
   * specific page implied, so the caller should route it to topic search. */
  isTopicQuery: boolean;
}

interface ResolvePageReferenceParams {
  fileName: string;
  pageCount: number;
  currentPage?: number;
  message: string;
  /** Pages the assistant's previous turn was about, for resolving anaphora
   * like "trang đó" / "that page" / "so với slide trước". */
  previousCitedPages?: number[];
  previousAssistantMessage?: string;
}

const MAX_RESOLVED_PAGES = 200;

/**
 * Determines which page(s)/slide(s) a chat message refers to.
 *
 * This replaces regex-only extraction (`pageParser.ts`'s parsePageNumbers) as
 * the primary mechanism. A fixed pattern list only matches phrasing the
 * author anticipated ("page 3", "trang 2 đến 5") and has no way to resolve
 * anaphora ("trang đó", "so với slide trước"), tell "explain this more"
 * (current page) apart from a genuine open-ended topic query, or use the
 * previous turn's context at all. `parsePageNumbers` is kept as a fallback
 * for when this call fails (network/API error), not as the primary path.
 *
 * Throws if the OpenAI call or JSON parsing fails -- callers should catch
 * and fall back rather than getting a silently wrong resolution.
 */
export async function resolvePageReference(
  params: ResolvePageReferenceParams
): Promise<PageReferenceResolution> {
  const { fileName, pageCount, currentPage, message, previousCitedPages = [], previousAssistantMessage } = params;

  const contextLines: string[] = [`Document: "${fileName}", ${pageCount} page(s), numbered 1 to ${pageCount}.`];
  if (typeof currentPage === "number") {
    contextLines.push(`The student is currently viewing page ${currentPage}.`);
  }
  if (previousCitedPages.length > 0) {
    contextLines.push(
      `In the previous turn, the assistant's answer was about page(s): ${previousCitedPages.join(", ")}.`
    );
  }
  if (previousAssistantMessage) {
    contextLines.push(`The assistant's previous message was: "${previousAssistantMessage.slice(0, 500)}"`);
  }

  const system = `You resolve which page(s)/slide(s) of a lecture document a student's chat message refers to. The student may write in English or Vietnamese.

${contextLines.join("\n")}

How to resolve the CURRENT message, in this priority order:
1. Explicit: the message names specific page/slide numbers or ranges (e.g. "page 3", "slide 5 và 8", "trang 2 đến 5", "slides 6 7 8", "p. 3"). Expand ranges into individual numbers. This takes priority over everything below, even if a named number is outside 1..${pageCount} -- put it in "pages" verbatim exactly as named (do NOT drop it and do NOT set is_topic_query in that case; the caller needs the exact out-of-range number to show a helpful error). Example: in a ${pageCount}-page document, "Tóm tắt slide 999" -> {"pages": [999], "use_current_page": false, "is_topic_query": false}.
2. Anaphoric: only if no numbers were named, the message refers back to pages already discussed (e.g. "trang đó", "phần vừa nói", "so với slide trước", "that page", "the previous one", "explain that formula again"). Resolve using the previous turn's page(s) above.
3. Current page: only if no numbers were named and it isn't anaphoric, the message clearly means what the student is currently viewing (e.g. "trang này", "slide hiện tại", "this page", "explain this more"). Set use_current_page=true and leave pages empty.
4. Topic query: only if none of the above apply, the message asks about a topic/concept in general with no specific page implied (e.g. "slides about inventory cost", "tóm tắt các slide nói về rủi ro"). Set is_topic_query=true and leave pages empty.

Never invent numbers that aren't implied by the message or the context above.

Return strict JSON only, no prose, no markdown fences: {"pages": number[], "use_current_page": boolean, "is_topic_query": boolean}`;

  const response = await getClient().chat.completions.create({
    model: MODEL,
    max_tokens: 200,
    temperature: 0,
    response_format: { type: "json_object" },
    messages: [
      { role: "system", content: system },
      { role: "user", content: message },
    ],
  });

  const raw = response.choices[0]?.message?.content || "{}";
  const parsed = JSON.parse(raw) as { pages?: unknown; use_current_page?: unknown; is_topic_query?: unknown };
  const pages = Array.isArray(parsed.pages)
    ? Array.from(
        new Set(
          parsed.pages
            .map((n) => Number(n))
            .filter((n): n is number => Number.isInteger(n) && n > 0)
        )
      )
        .sort((a, b) => a - b)
        .slice(0, MAX_RESOLVED_PAGES)
    : [];

  return {
    pages,
    useCurrentPage: pages.length === 0 && Boolean(parsed.use_current_page),
    isTopicQuery: pages.length === 0 && Boolean(parsed.is_topic_query),
  };
}
