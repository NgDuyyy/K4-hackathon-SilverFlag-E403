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
