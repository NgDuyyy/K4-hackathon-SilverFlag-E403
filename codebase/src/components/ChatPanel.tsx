"use client";

import { useEffect, useRef, useState } from "react";
import type { ChatResponseBody, ToolCallTrace, UploadResponse } from "@/types";
import { genId } from "@/lib/id";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  citedPages?: number[];
  toolCalls?: ToolCallTrace[];
  isError?: boolean;
}

interface Props {
  doc: UploadResponse | null;
  currentPage: number;
}

export default function ChatPanel({ doc, currentPage }: Props) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (doc) {
      setMessages([
        {
          id: "welcome",
          role: "assistant",
          content: `Loaded "${doc.fileName}" (${doc.pageCount} page${
            doc.pageCount > 1 ? "s" : ""
          }). Ask about a specific page — e.g. "Summarize page 3" or "Summarize pages 2, 4, and 5" — or just ask about the page you're currently viewing, e.g. "What does this slide say?".`,
        },
      ]);
    } else {
      setMessages([]);
    }
  }, [doc?.docId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleSend() {
    const text = input.trim();
    if (!text || !doc || sending) return;

    const userMessage: Message = {
      id: genId(),
      role: "user",
      content: text,
    };
    const updatedMessages = [...messages, userMessage];
    setMessages(updatedMessages);
    setInput("");
    setSending(true);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          docId: doc.docId,
          message: text,
          currentPage,
          history: updatedMessages.map((m) => ({
            role: m.role,
            content: m.content,
            citedPages: m.citedPages,
          })),
        }),
      });
      const data = await res.json();

      if (!res.ok) {
        setMessages((prev) => [
          ...prev,
          {
            id: genId(),
            role: "assistant",
            content: data.error || "Something went wrong.",
            isError: true,
          },
        ]);
        return;
      }

      const chatData = data as ChatResponseBody;
      setMessages((prev) => [
        ...prev,
        {
          id: genId(),
          role: "assistant",
          content: chatData.reply,
          citedPages: chatData.citedPages,
          toolCalls: chatData.toolCalls,
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: genId(),
          role: "assistant",
          content: "Network error — please try again.",
          isError: true,
        },
      ]);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col bg-white">
      <div className="flex shrink-0 items-center gap-2 border-b border-slate-200 px-4 py-3">
        <div className="h-2 w-2 rounded-full bg-emerald-500" />
        <h2 className="text-sm font-semibold text-slate-800">AI Assistant</h2>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto px-4 py-4">
        {!doc && (
          <div className="flex h-full items-center justify-center px-6 text-center text-sm text-slate-400">
            Upload a document to start asking about specific pages.
          </div>
        )}

        {messages.map((m) => (
          <div
            key={m.id}
            className={`flex ${
              m.role === "user" ? "justify-end" : "justify-start"
            }`}
          >
            <div
              className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed shadow-sm ${
                m.role === "user"
                  ? "rounded-br-sm bg-accent-600 text-white"
                  : m.isError
                    ? "rounded-bl-sm border border-red-200 bg-red-50 text-red-700"
                    : "rounded-bl-sm border border-slate-200 bg-slate-50 text-slate-800"
              }`}
            >
              <p className="whitespace-pre-wrap">{m.content}</p>
              {m.citedPages && m.citedPages.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {m.citedPages.map((p) => (
                    <span
                      key={p}
                      className="rounded-full bg-accent-100 px-2 py-0.5 text-[11px] font-medium text-accent-700"
                    >
                      Page {p}
                    </span>
                  ))}
                </div>
              )}
              {m.toolCalls && m.toolCalls.length > 0 && (
                <div className="mt-3 border-t border-slate-200 pt-2">
                  <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    Tool trace
                  </p>
                  <div className="space-y-1.5">
                    {m.toolCalls.map((call) => (
                      <div
                        key={`${m.id}-${call.step}-${call.tool}`}
                        className="rounded-md border border-slate-200 bg-white px-2 py-1.5 text-[11px] leading-snug text-slate-600"
                      >
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-semibold text-slate-800">
                            {call.step}. {call.actor}.{call.tool}
                          </span>
                          <span
                            className={`rounded px-1.5 py-0.5 font-medium ${
                              call.status === "ok"
                                ? "bg-emerald-50 text-emerald-700"
                                : call.status === "skipped"
                                  ? "bg-amber-50 text-amber-700"
                                  : "bg-red-50 text-red-700"
                            }`}
                          >
                            {call.status}
                          </span>
                        </div>
                        <p className="mt-1 break-words text-slate-500">
                          In: {call.inputSummary}
                        </p>
                        <p className="break-words text-slate-500">
                          Out: {call.outputSummary}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        ))}

        {sending && (
          <div className="flex justify-start">
            <div className="flex items-center gap-1 rounded-2xl rounded-bl-sm border border-slate-200 bg-slate-50 px-4 py-3">
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400 [animation-delay:-0.2s]" />
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400 [animation-delay:-0.1s]" />
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400" />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="shrink-0 border-t border-slate-200 p-3">
        <div className="flex items-end gap-2">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            disabled={!doc || sending}
            rows={1}
            placeholder={
              doc ? 'e.g. "Summarize page 3"' : "Upload a document first…"
            }
            className="max-h-32 flex-1 resize-none rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none transition focus:border-accent-400 disabled:bg-slate-50 disabled:text-slate-400"
          />
          <button
            onClick={handleSend}
            disabled={!doc || sending || !input.trim()}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-accent-600 text-white transition hover:bg-accent-700 disabled:cursor-not-allowed disabled:opacity-40"
            aria-label="Send"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              viewBox="0 0 24 24"
              fill="currentColor"
              className="h-4 w-4"
            >
              <path d="M2.94 2.94a1.5 1.5 0 0 1 1.61-.34l16.5 6.5a1.5 1.5 0 0 1 0 2.8l-16.5 6.5a1.5 1.5 0 0 1-2.02-1.84L4.5 12 2.53 4.78a1.5 1.5 0 0 1 .41-1.84Z" />
            </svg>
          </button>
        </div>
      </div>
    </div>
  );
}
