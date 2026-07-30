/**
 * `crypto.randomUUID()` only exists in secure contexts (HTTPS or
 * `localhost`) — it throws/undefined when the app is opened over plain
 * HTTP via a LAN IP, which is common when testing from another device.
 * These IDs are only used as React list keys, so no cryptographic
 * randomness is needed — fall back to a cheap unique-enough string.
 */
export function genId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}
