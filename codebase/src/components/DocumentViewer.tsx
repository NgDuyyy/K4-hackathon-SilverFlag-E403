"use client";

import { useCallback, useRef, useState } from "react";
import type { UploadResponse } from "@/types";
import UploadDropzone from "./UploadDropzone";
import PdfPageCanvas from "./PdfPageCanvas";
import TextPage from "./TextPage";

interface Props {
  doc: UploadResponse | null;
  currentPage: number;
  onPageChange: (page: number) => void;
  onUploaded: (doc: UploadResponse) => void;
}

export default function DocumentViewer({
  doc,
  currentPage,
  onPageChange,
  onUploaded,
}: Props) {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Synchronous re-entry guard: `uploading` state only updates on the next
  // render, so a second file dropped/picked in the same tick (rapid click,
  // drag-and-drop firing twice) could slip past a state-only check and fire
  // a second concurrent upload. A ref is read/written immediately.
  const uploadInFlight = useRef(false);

  const handleFile = useCallback(
    async (file: File) => {
      if (uploadInFlight.current) return;
      uploadInFlight.current = true;
      setUploading(true);
      setError(null);
      try {
        const formData = new FormData();
        formData.append("file", file);
        const res = await fetch("/api/upload", {
          method: "POST",
          body: formData,
        });
        const data = await res.json();
        if (!res.ok) {
          throw new Error(data.error || "Upload failed.");
        }
        onUploaded(data as UploadResponse);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Upload failed.");
      } finally {
        uploadInFlight.current = false;
        setUploading(false);
      }
    },
    [onUploaded]
  );

  if (!doc) {
    return (
      <div className="flex flex-1 items-center justify-center p-8">
        <UploadDropzone
          onFile={handleFile}
          uploading={uploading}
          error={error}
        />
      </div>
    );
  }

  const page = doc.pages.find((p) => p.page === currentPage);
  const canGoPrev = currentPage > 1;
  const canGoNext = currentPage < doc.pageCount;

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-2">
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-slate-800">
            {doc.fileName}
          </p>
          <p className="text-xs uppercase tracking-wide text-slate-400">
            {doc.type}
          </p>
        </div>
      </div>

      <div className="flex min-h-0 flex-1 items-center justify-center overflow-auto bg-slate-100 p-6">
        {doc.hasRenderableFile ? (
          <PdfPageCanvas docId={doc.docId} pageNumber={currentPage} />
        ) : (
          <TextPage
            type={doc.type === "docx" ? "docx" : "pptx"}
            pageNumber={currentPage}
            text={page?.text ?? ""}
          />
        )}
      </div>

      <div className="flex shrink-0 items-center justify-center gap-4 border-t border-slate-200 bg-white px-4 py-3">
        <button
          onClick={() => onPageChange(currentPage - 1)}
          disabled={!canGoPrev}
          className="rounded-md border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          ← Previous
        </button>
        <span className="min-w-[110px] text-center text-sm font-medium text-slate-600">
          Page {currentPage} of {doc.pageCount}
        </span>
        <button
          onClick={() => onPageChange(currentPage + 1)}
          disabled={!canGoNext}
          className="rounded-md bg-accent-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-accent-700 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Next →
        </button>
      </div>
    </div>
  );
}
