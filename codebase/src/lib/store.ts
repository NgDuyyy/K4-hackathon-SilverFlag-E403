import type { StoredDocument } from "@/types";

/**
 * In-memory store for the prototype. Attached to globalThis so it survives
 * Next.js dev-server module reloads (otherwise every hot reload of a route
 * file would wipe uploaded documents mid-demo).
 */
const globalForStore = globalThis as unknown as {
  __docStore?: Map<string, StoredDocument>;
};

export const docStore: Map<string, StoredDocument> =
  globalForStore.__docStore ?? new Map();

if (!globalForStore.__docStore) {
  globalForStore.__docStore = docStore;
}

const MAX_DOCS = 20;

export function saveDocument(doc: StoredDocument) {
  // Simple eviction so the demo process doesn't grow unbounded.
  if (docStore.size >= MAX_DOCS) {
    const oldestKey = [...docStore.values()].sort(
      (a, b) => a.createdAt - b.createdAt
    )[0]?.docId;
    if (oldestKey) docStore.delete(oldestKey);
  }
  docStore.set(doc.docId, doc);
}

export function getDocument(docId: string): StoredDocument | undefined {
  return docStore.get(docId);
}
