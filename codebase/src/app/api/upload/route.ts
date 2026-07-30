import { NextRequest, NextResponse } from "next/server";
import { v4 as uuidv4 } from "uuid";
import { extractPages, inferDocType } from "@/lib/extract";
import { saveDocument } from "@/lib/store";
import type { StoredDocument, UploadResponse } from "@/types";

export const runtime = "nodejs";

export async function POST(request: NextRequest) {
  const formData = await request.formData();
  const file = formData.get("file");

  if (!file || !(file instanceof File)) {
    return NextResponse.json({ error: "No file uploaded." }, { status: 400 });
  }

  const type = inferDocType(file.name, file.type);
  if (!type) {
    return NextResponse.json(
      {
        error:
          "Unsupported file type. Please upload a PDF, DOCX, or PPTX file.",
      },
      { status: 400 }
    );
  }

  const arrayBuffer = await file.arrayBuffer();
  const buffer = Buffer.from(arrayBuffer);

  let pages;
  try {
    pages = await extractPages(buffer, type);
  } catch (err) {
    console.error("Extraction failed:", err);
    return NextResponse.json(
      {
        error:
          "Failed to read this document. It may be corrupted or password-protected.",
      },
      { status: 422 }
    );
  }

  const docId = uuidv4();
  const backendLectureId = await uploadToBackend(file.name, file.type, buffer);
  const doc: StoredDocument = {
    docId,
    backendLectureId,
    fileName: file.name,
    type,
    pages,
    originalBuffer: type === "pdf" ? buffer : undefined,
    originalMimeType: type === "pdf" ? "application/pdf" : undefined,
    createdAt: Date.now(),
  };
  saveDocument(doc);

  const response: UploadResponse = {
    docId,
    backendLectureId,
    fileName: file.name,
    type,
    pageCount: pages.length,
    pages: pages.map((p) => ({ page: p.page, text: p.text })),
    hasRenderableFile: type === "pdf",
  };

  return NextResponse.json(response);
}

async function uploadToBackend(
  fileName: string,
  mimeType: string,
  buffer: Buffer
): Promise<string | undefined> {
  const backendUrl = process.env.AI_BACKEND_URL || "http://127.0.0.1:8000";
  const lower = fileName.toLowerCase();
  if (!lower.endsWith(".pdf") && !lower.endsWith(".pptx")) return undefined;

  try {
    const formData = new FormData();
    formData.append(
      "file",
      new Blob([new Uint8Array(buffer)], {
        type: mimeType || "application/octet-stream",
      }),
      fileName
    );
    const res = await fetch(`${backendUrl}/api/lectures/upload`, {
      method: "POST",
      body: formData,
    });
    if (!res.ok) return undefined;
    const data = await res.json();
    return typeof data.lecture_id === "string" ? data.lecture_id : undefined;
  } catch (err) {
    console.warn("Lecture backend upload unavailable; using local fallback.", err);
    return undefined;
  }
}
