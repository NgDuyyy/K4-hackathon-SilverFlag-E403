"use client";

import { useRef, useState } from "react";

interface Props {
  onFile: (file: File) => void;
  uploading: boolean;
  error: string | null;
}

const ACCEPTED = ".pdf,.docx,.pptx";

export default function UploadDropzone({ onFile, uploading, error }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  function handleFiles(files: FileList | null) {
    if (uploading || !files || files.length === 0) return;
    onFile(files[0]);
  }

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (!uploading) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        handleFiles(e.dataTransfer.files);
      }}
      onClick={() => {
        if (!uploading) inputRef.current?.click();
      }}
      aria-disabled={uploading}
      className={`flex w-full max-w-md flex-col items-center gap-3 rounded-2xl border-2 border-dashed px-8 py-14 text-center transition ${
        uploading
          ? "cursor-not-allowed border-slate-200 bg-slate-50 opacity-70"
          : "cursor-pointer border-slate-300 bg-white hover:border-accent-400 hover:bg-accent-50/40"
      } ${dragging && !uploading ? "border-accent-500 bg-accent-50" : ""}`}
    >
      <div className="flex h-12 w-12 items-center justify-center rounded-full bg-accent-100 text-accent-600">
        <svg
          xmlns="http://www.w3.org/2000/svg"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.8}
          className="h-6 w-6"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M12 16.5V3m0 0-4 4m4-4 4 4M4 15v3.4A2.6 2.6 0 0 0 6.6 21h10.8a2.6 2.6 0 0 0 2.6-2.6V15"
          />
        </svg>
      </div>
      <p className="text-sm font-medium text-slate-700">
        {uploading
          ? "Uploading…"
          : "Drag & drop a document, or click to browse"}
      </p>
      <p className="text-xs text-slate-400">PDF, DOCX, or PPTX</p>
      {error && <p className="text-xs font-medium text-red-600">{error}</p>}
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED}
        disabled={uploading}
        className="hidden"
        onChange={(e) => handleFiles(e.target.files)}
      />
    </div>
  );
}
