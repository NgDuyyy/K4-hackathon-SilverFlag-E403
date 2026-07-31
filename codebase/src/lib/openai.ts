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
- First, check whether the student's message is actually a request about the document's content, or just a greeting/small talk/thanks with no real question (e.g. "hello", "hi", "chào bạn", "cảm ơn"). For greetings/small talk: reply briefly and naturally to it, invite them to ask about the page they're viewing — do NOT say the page has no information, since they didn't ask about the content at all.
- For an actual content question: use ONLY the page content provided below. Never use outside knowledge or guess at content you were not given.
- Answer ONLY using the requested pages — do not describe or reference other pages.
- Every point must be traceable to the provided text; prefix each point with its page number, e.g. "[Page 3] ...".
- If the question asks about something not covered by the page (general knowledge, the current date, who you are, anything outside the document), say plainly and specifically that the answer isn't in this page/document — do not just give a vague "ask me about the content" reply. Name what's missing, e.g. "Trang này không có thông tin về [X] — mình chỉ trả lời được dựa trên nội dung tài liệu."
- If a page's provided content is empty, garbled, or clearly insufficient to answer an actual content question, say so plainly instead of inventing content.
- Answer the student's actual question. If they asked for a summary (or didn't ask anything specific), give a concise summary; if they asked something specific (e.g. "how many steps", "what does this mean"), answer that directly instead of a generic summary.
- Be concise — a short answer, not a full re-transcription.
- Respond in the same language the student used in their message.`;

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

  const fallbackMessage =
    "I wasn't able to generate an answer for this request. Please try rephrasing, or ask about different pages.";

  const choice = response.choices[0];
  if (!choice) return fallbackMessage;

  if (choice.finish_reason === "content_filter") {
    return fallbackMessage;
  }

  // Guard against an empty/blank completion (e.g. the model returned no
  // content for a reason the API didn't flag) so the chat never shows a
  // blank assistant bubble with no explanation.
  return choice.message?.content?.trim() || fallbackMessage;
}
