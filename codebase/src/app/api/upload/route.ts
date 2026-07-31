import { NextRequest, NextResponse } from "next/server";
import { v4 as uuidv4 } from "uuid";
import { extractPages, inferDocType } from "@/lib/extract";
import { saveDocument } from "@/lib/store";
import type { StoredDocument, UploadResponse } from "@/types";

export const runtime = "nodejs";

// The whole file is buffered into process memory (extraction libraries need
// a full Buffer, not a stream) and, for PDFs, kept in the in-memory store
// for the life of the session — an unbounded upload size is a real memory
// exhaustion risk on a single-process demo server.
const MAX_UPLOAD_BYTES = 25 * 1024 * 1024; // 25 MB

export async function POST(request: NextRequest) {
  let formData: FormData;
  try {
    formData = await request.formData();
  } catch (err) {
    console.error("Failed to parse upload form data:", err);
    return NextResponse.json(
      { error: "Could not read the upload. Please try again." },
      { status: 400 }
    );
  }
  const file = formData.get("file");

  if (!file || !(file instanceof File) || file.size === 0) {
    return NextResponse.json({ error: "No file uploaded." }, { status: 400 });
  }

  if (file.size > MAX_UPLOAD_BYTES) {
    return NextResponse.json(
      {
        error: `File is too large (${(file.size / 1024 / 1024).toFixed(
          1
        )} MB). Maximum is ${MAX_UPLOAD_BYTES / 1024 / 1024} MB.`,
      },
      { status: 413 }
    );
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
  const doc: StoredDocument = {
    docId,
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
    fileName: file.name,
    type,
    pageCount: pages.length,
    pages: pages.map((p) => ({ page: p.page, text: p.text })),
    hasRenderableFile: type === "pdf",
  };

  return NextResponse.json(response);
}
