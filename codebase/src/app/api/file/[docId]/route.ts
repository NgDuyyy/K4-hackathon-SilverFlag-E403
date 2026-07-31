import { NextRequest, NextResponse } from "next/server";
import fs from "fs";
import path from "path";
import { getDocument, docStore } from "@/lib/store";

export const runtime = "nodejs";

export async function GET(
  _request: NextRequest,
  { params }: { params: Promise<{ docId: string }> }
) {
  const { docId } = await params;
  let doc = getDocument(docId);

  if (!doc) {
    // Try finding by backendLectureId
    for (const d of docStore.values()) {
      if (d.backendLectureId === docId) {
        doc = d;
        break;
      }
    }
  }

  let buffer: Buffer | undefined = doc?.originalBuffer;
  let fileName = doc?.fileName || `${docId}.pdf`;

  if (!buffer) {
    // Try disk fallback from backend lectures directory
    const candidates = [
      docId,
      doc?.backendLectureId,
    ].filter(Boolean) as string[];

    const baseLecturesDir = path.resolve(process.cwd(), "..", "data", "lectures");

    for (const candidateId of candidates) {
      const lectureDir = path.join(baseLecturesDir, candidateId);
      if (fs.existsSync(lectureDir)) {
        for (const name of ["upload.pdf", "source.pdf", "upload.pptx", "source.pptx"]) {
          const filePath = path.join(lectureDir, name);
          if (fs.existsSync(filePath)) {
            buffer = fs.readFileSync(filePath);
            fileName = name.endsWith(".pdf") ? `${candidateId}.pdf` : `${candidateId}.pptx`;
            break;
          }
        }
      }
      if (buffer) break;
    }
  }

  if (!buffer) {
    return NextResponse.json({ error: "Not found" }, { status: 404 });
  }

  const isPdf = fileName.toLowerCase().endsWith(".pdf");

  return new NextResponse(new Uint8Array(buffer), {
    headers: {
      "Content-Type": isPdf ? "application/pdf" : "application/octet-stream",
      "Content-Disposition": `inline; filename="${encodeURIComponent(fileName)}"`,
      "Cache-Control": "private, max-age=3600",
    },
  });
}
