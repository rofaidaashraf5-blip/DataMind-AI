"use client";

const KEY = "datamind.session";

export function getSessionId(): string {
  if (typeof window === "undefined") return "server-side-session";
  let id = window.localStorage.getItem(KEY);
  if (!id) {
    id = "dm-" + crypto.randomUUID().replace(/-/g, "").slice(0, 24);
    window.localStorage.setItem(KEY, id);
  }
  return id;
}

export function resetSession(): string {
  window.localStorage.removeItem(KEY);
  return getSessionId();
}
