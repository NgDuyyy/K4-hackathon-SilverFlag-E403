"use client";

import { useState } from "react";
import DocumentViewer from "@/components/DocumentViewer";
import ChatPanel from "@/components/ChatPanel";
import type { UploadResponse } from "@/types";

export default function Home() {
  const [doc, setDoc] = useState<UploadResponse | null>(null);
  const [currentPage, setCurrentPage] = useState(1);

  function handleUploaded(uploaded: UploadResponse) {
    setDoc(uploaded);
    setCurrentPage(1);
  }

  function handleReset() {
    setDoc(null);
    setCurrentPage(1);
  }

  return (
    <div className="flex h-full flex-col">
      <header className="flex shrink-0 items-center justify-between border-b border-slate-200 bg-white px-6 py-3">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent-600 text-sm font-bold text-white">
            PT
          </div>
          <div>
            <h1 className="text-sm font-semibold leading-tight text-slate-900">
              Page Tutor
            </h1>
            <p className="text-xs leading-tight text-slate-500">
              Document viewer + page-grounded AI assistant
            </p>
          </div>
        </div>
        {doc && (
          <button
            onClick={handleReset}
            className="rounded-md border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:border-slate-300 hover:bg-slate-50"
          >
            Upload a different document
          </button>
        )}
      </header>

      <main className="flex min-h-0 flex-1 flex-col md:flex-row">
        <section className="flex min-h-0 flex-[1.6] flex-col border-slate-200 md:border-r">
          <DocumentViewer
            doc={doc}
            currentPage={currentPage}
            onPageChange={setCurrentPage}
            onUploaded={handleUploaded}
          />
        </section>

        <section className="flex min-h-0 flex-1 flex-col border-t border-slate-200 md:border-t-0">
          <ChatPanel doc={doc} currentPage={currentPage} />
        </section>
      </main>
    </div>
  );
}
