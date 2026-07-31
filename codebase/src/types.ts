export type DocType = "pdf" | "docx" | "pptx";

export interface DocPage {
  page: number;
  text: string;
}

export interface StoredDocument {
  docId: string;
  backendLectureId?: string;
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
  backendLectureId?: string;
  fileName: string;
  type: DocType;
  pageCount: number;
  pages: UploadResponsePage[];
  hasRenderableFile: boolean;
}

export interface ChatMessageItem {
  role: "user" | "assistant";
  content: string;
  citedPages?: number[];
}

export interface ChatRequestBody {
  docId: string;
  message: string;
  /** Current viewer page; used when the message does not name a page/slide. */
  currentPage?: number;
  /** Conversation history for multi-turn dependency confirmation & context tracking. */
  history?: ChatMessageItem[];
}

export interface ToolCallTrace {
  step: number;
  actor: "system" | "agent" | "tool";
  tool: string;
  inputSummary: string;
  outputSummary: string;
  status: "ok" | "skipped" | "error";
}

export interface ChatResponseBody {
  reply: string;
  citedPages: number[];
  invalidPages: number[];
  cacheHit?: boolean;
  toolCalls?: ToolCallTrace[];
  usedCurrentPage?: boolean;
}
