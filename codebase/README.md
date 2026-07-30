# Page Tutor — prototype

Split-screen document viewer + page-grounded AI assistant. Upload a PDF /
DOCX / PPTX, page through it, and ask the assistant to summarize exactly the
pages you point to — it only ever sees the text of those pages, so it can't
hallucinate content from pages it wasn't given.

## Run it

```bash
npm install
cp .env.example .env.local   # then put a real OPENAI_API_KEY in it
npm run dev
```

Open http://localhost:3000.

## What's real vs. mocked

| Part | Status |
|---|---|
| PDF: per-page text extraction | Real (`pdf-parse`, one page at a time) |
| PDF: visual page rendering | Real (`pdfjs-dist`, rendered client-side to a `<canvas>`) |
| DOCX: text extraction | Real (`mammoth`) |
| DOCX: pagination | **Approximated.** DOCX has no fixed page boundaries (that's a rendering-time concept), so text is packed into ~350-word pages at paragraph boundaries. Visual rendering is plain styled text, not the original Word layout. |
| PPTX: text + page extraction | Real — each slide's XML part is parsed directly (one slide = one page); no external dependency on PowerPoint/LibreOffice. |
| PPTX: visual rendering | **Text-only.** Slides render as styled cards showing extracted text, not the original slide graphics/images. |
| Chat → page-number parsing | Real (`src/lib/pageParser.ts`) — handles "page 3", "pages 2, 4, and 5", ranges ("2-5", "2 to 5"), and the Vietnamese equivalents ("trang 3", "trang 2 và 5"). |
| AI summarization | **Real OpenAI API call** (`src/lib/openai.ts`), grounded strictly in the extracted text of the requested pages only. If a requested page doesn't exist, the app refuses honestly instead of calling the model — no hallucinated summaries. |
| Document storage | In-memory (`src/lib/store.ts`), per server process. No database — fine for a demo, not for production. |

## Why grounded, page-only summarization

This targets a specific, evidenced pain point in VLearn's existing AI
tutor: ~24% of tutor replies are some form of "I couldn't find that page,"
and citation presence correlates strongly with up-voted answers. This
prototype's core bet is that if the retrieval step is trivial and exact
(the user names the page, the server reads that literal page's text), the
model has no excuse to say "not found" — and no room to fabricate content
from pages it was never shown.

## Env vars

See `.env.example`. `OPENAI_MODEL` defaults to `gpt-4o-mini`.

## Project layout

```
src/
  app/
    page.tsx              split-screen shell (state lives here)
    api/upload/route.ts    POST: parse a file, extract per-page text, store it
    api/file/[docId]/      GET: streams the original PDF bytes for pdfjs
    api/chat/route.ts      POST: parse page numbers, ground + call OpenAI
  components/
    DocumentViewer.tsx     upload dropzone + strict prev/next page nav
    PdfPageCanvas.tsx       client-side pdf.js page rendering
    TextPage.tsx            DOCX/PPTX page rendering (styled text)
    ChatPanel.tsx            chat UI, citation chips
  lib/
    extract.ts              PDF/DOCX/PPTX → per-page text
    pageParser.ts            "page 3" / "trang 2 và 5" → [2, 5]
    openai.ts                grounded summarization call
    store.ts                 in-memory per-process document store
```
