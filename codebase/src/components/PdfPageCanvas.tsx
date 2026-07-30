"use client";

import { useEffect, useRef, useState } from "react";
import type { PDFDocumentProxy } from "pdfjs-dist";

interface Props {
  docId: string;
  pageNumber: number;
}

// Cache the parsed PDF per docId so paging back and forth doesn't re-fetch
// or re-parse the whole file each time.
const docCache = new Map<string, Promise<PDFDocumentProxy>>();

export default function PdfPageCanvas({ docId, pageNumber }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function render() {
      setLoading(true);
      setError(null);
      try {
        const pdfjsLib = await import("pdfjs-dist");
        // Bundle the worker as a same-origin static asset instead of
        // pointing at a CDN — keeps rendering working offline / behind
        // restrictive network policies, and can't drift out of version sync
        // with the installed pdfjs-dist.
        pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
          "pdfjs-dist/build/pdf.worker.min.mjs",
          import.meta.url
        ).toString();

        let loadPromise = docCache.get(docId);
        if (!loadPromise) {
          loadPromise = pdfjsLib.getDocument(`/api/file/${docId}`).promise;
          docCache.set(docId, loadPromise);
        }
        const pdf = await loadPromise;
        if (cancelled) return;

        const page = await pdf.getPage(pageNumber);
        if (cancelled) return;

        const canvas = canvasRef.current;
        const context = canvas?.getContext("2d");
        if (!canvas || !context) return;

        // Fit to the container's width — the viewer area scrolls
        // vertically (see DocumentViewer's `overflow-auto`), so a page
        // taller than the viewport just scrolls instead of shrinking to
        // fit height, which made wide slide decks render illegibly small.
        const containerWidth = canvas.parentElement?.clientWidth ?? 800;
        const baseViewport = page.getViewport({ scale: 1 });
        const scale = Math.min(
          2.5,
          Math.max(0.5, (containerWidth - 32) / baseViewport.width)
        );
        const viewport = page.getViewport({ scale });

        canvas.width = viewport.width;
        canvas.height = viewport.height;

        await page.render({ canvasContext: context, viewport }).promise;
        if (!cancelled) setLoading(false);
      } catch (err) {
        console.error("PDF render failed:", err);
        if (!cancelled) {
          setError("Could not render this page.");
          setLoading(false);
        }
      }
    }

    render();
    return () => {
      cancelled = true;
    };
  }, [docId, pageNumber]);

  return (
    <div className="flex w-full flex-col items-center gap-2">
      {loading && <p className="text-xs text-slate-400">Rendering page…</p>}
      {error && <p className="text-xs font-medium text-red-600">{error}</p>}
      <canvas
        ref={canvasRef}
        className="max-h-full max-w-full rounded-lg bg-white shadow-md"
      />
    </div>
  );
}
