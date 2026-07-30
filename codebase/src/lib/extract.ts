import mammoth from "mammoth";
import JSZip from "jszip";
import type { DocPage, DocType } from "@/types";

export function inferDocType(
  fileName: string,
  mimeType: string
): DocType | null {
  const lower = fileName.toLowerCase();
  if (lower.endsWith(".pdf") || mimeType === "application/pdf") return "pdf";
  if (lower.endsWith(".docx") || mimeType.includes("wordprocessingml"))
    return "docx";
  if (lower.endsWith(".pptx") || mimeType.includes("presentationml"))
    return "pptx";
  return null;
}

export async function extractPages(
  buffer: Buffer,
  type: DocType
): Promise<DocPage[]> {
  switch (type) {
    case "pdf":
      return extractPdfPages(buffer);
    case "docx":
      return extractDocxPages(buffer);
    case "pptx":
      return extractPptxPages(buffer);
  }
}

// ---------------------------------------------------------------------------
// PDF — real per-page text extraction via pdf-parse's pagerender hook.
// ---------------------------------------------------------------------------

interface PdfTextItem {
  str: string;
  transform: number[];
}

interface PdfPageData {
  getTextContent: () => Promise<{ items: PdfTextItem[] }>;
}

async function extractPdfPages(buffer: Buffer): Promise<DocPage[]> {
  const pdfParse = (await import("pdf-parse")).default;
  const pages: DocPage[] = [];
  let counter = 0;

  await pdfParse(buffer, {
    pagerender: async (pageData: PdfPageData) => {
      counter += 1;
      const pageNumber = counter;
      const textContent = await pageData.getTextContent();
      let lastY: number | undefined;
      let text = "";
      for (const item of textContent.items) {
        const y = item.transform[5];
        if (lastY === undefined || lastY === y) {
          text += item.str;
        } else {
          text += "\n" + item.str;
        }
        lastY = y;
      }
      const trimmed = text.trim();
      pages.push({
        page: pageNumber,
        text: trimmed || "(Trang này không có nội dung văn bản trích xuất được.)",
      });
      return text;
    },
  });

  if (pages.length === 0) {
    return [{ page: 1, text: "(Không trích xuất được nội dung từ tệp PDF.)" }];
  }
  return pages;
}

// ---------------------------------------------------------------------------
// DOCX — mammoth extracts raw text; DOCX has no fixed page boundaries, so we
// approximate pages by packing paragraphs up to a word budget per page.
// ---------------------------------------------------------------------------

async function extractDocxPages(buffer: Buffer): Promise<DocPage[]> {
  const { value: rawText } = await mammoth.extractRawText({ buffer });
  return chunkTextIntoPages(rawText);
}

export function chunkTextIntoPages(
  text: string,
  wordsPerPage = 350
): DocPage[] {
  const paragraphs = text
    .split(/\r?\n+/)
    .map((p) => p.trim())
    .filter(Boolean);

  if (paragraphs.length === 0) {
    return [
      { page: 1, text: "(Tài liệu không có nội dung văn bản trích xuất được.)" },
    ];
  }

  const pages: DocPage[] = [];
  let current: string[] = [];
  let wordCount = 0;

  const flush = () => {
    if (current.length === 0) return;
    pages.push({ page: pages.length + 1, text: current.join("\n\n") });
    current = [];
    wordCount = 0;
  };

  for (const para of paragraphs) {
    const paraWords = para.split(/\s+/).length;
    if (wordCount > 0 && wordCount + paraWords > wordsPerPage) {
      flush();
    }
    current.push(para);
    wordCount += paraWords;
  }
  flush();

  return pages;
}

// ---------------------------------------------------------------------------
// PPTX — each slide XML part is one page. No image rendering; text only.
// ---------------------------------------------------------------------------

async function extractPptxPages(buffer: Buffer): Promise<DocPage[]> {
  const zip = await JSZip.loadAsync(buffer);
  const slideFiles = Object.keys(zip.files)
    .filter((name) => /^ppt\/slides\/slide\d+\.xml$/.test(name))
    .sort((a, b) => slideIndex(a) - slideIndex(b));

  if (slideFiles.length === 0) {
    return [{ page: 1, text: "(Không tìm thấy slide nào trong tệp PPTX.)" }];
  }

  const pages: DocPage[] = [];
  for (let i = 0; i < slideFiles.length; i++) {
    const xml = await zip.files[slideFiles[i]].async("text");
    const text = extractTextFromSlideXml(xml);
    pages.push({
      page: i + 1,
      text: text || "(Slide không có nội dung văn bản.)",
    });
  }
  return pages;
}

function slideIndex(fileName: string): number {
  const match = fileName.match(/slide(\d+)\.xml$/);
  return match ? parseInt(match[1], 10) : 0;
}

function extractTextFromSlideXml(xml: string): string {
  const paraBlocks = xml.split(/<a:p[ >]/).slice(1);
  const lines: string[] = [];
  for (const block of paraBlocks) {
    const runs = [...block.matchAll(/<a:t>([\s\S]*?)<\/a:t>/g)];
    const paraText = runs.map((m) => decodeXmlEntities(m[1])).join("");
    if (paraText.trim()) lines.push(paraText.trim());
  }
  if (lines.length === 0) {
    const runs = [...xml.matchAll(/<a:t>([\s\S]*?)<\/a:t>/g)];
    if (runs.length > 0) {
      lines.push(runs.map((m) => decodeXmlEntities(m[1])).join(" "));
    }
  }
  return lines.join("\n");
}

function decodeXmlEntities(s: string): string {
  return s
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'");
}
