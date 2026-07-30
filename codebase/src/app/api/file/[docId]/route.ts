import { NextRequest, NextResponse } from "next/server";
import { getDocument } from "@/lib/store";

export const runtime = "nodejs";

export async function GET(
  _request: NextRequest,
  { params }: { params: Promise<{ docId: string }> }
) {
  const { docId } = await params;
  const doc = getDocument(docId);

  if (!doc || !doc.originalBuffer) {
    return NextResponse.json({ error: "Not found" }, { status: 404 });
  }

  return new NextResponse(new Uint8Array(doc.originalBuffer), {
    headers: {
      "Content-Type": doc.originalMimeType || "application/octet-stream",
      "Content-Disposition": `inline; filename="${encodeURIComponent(
        doc.fileName
      )}"`,
      "Cache-Control": "private, max-age=3600",
    },
  });
}
