export type DocType = "pdf" | "docx" | "pptx";

export interface DocPage {
  page: number;
  text: string;
}

export interface StoredDocument {
  docId: string;
  fileName: string;
  type: DocType;
  pages: DocPage[];
  /** Original file bytes, kept only for types the client renders directly (PDF). */
  originalBuffer?: Buffer;
  originalMimeType?: string;
  createdAt: number;
}

export interface UploadResponsePage {
  page: number;
  text: string;
}

export interface UploadResponse {
  docId: string;
  fileName: string;
  type: DocType;
  pageCount: number;
  pages: UploadResponsePage[];
  hasRenderableFile: boolean;
}

export interface ChatRequestBody {
  docId: string;
  message: string;
  /** The page currently shown in the viewer — used as the implied page
   * when the message doesn't name one explicitly (e.g. "summarize this
   * slide", "what does this say"). */
  currentPage?: number;
}

export interface ChatResponseBody {
  reply: string;
  citedPages: number[];
  invalidPages: number[];
  /** True when no page number was named and the reply fell back to
   * `currentPage` — lets the UI make that implicit choice visible. */
  usedCurrentPage?: boolean;
}
