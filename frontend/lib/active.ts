"use client";

const KEY = "datamind.activeDataset";

export type ActiveDataset = { id: string; name: string; rows: number; is_demo: boolean };

export function getActiveDataset(): ActiveDataset | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as ActiveDataset) : null;
  } catch {
    return null;
  }
}

export function setActiveDataset(ds: ActiveDataset | null): void {
  if (typeof window === "undefined") return;
  if (ds) window.localStorage.setItem(KEY, JSON.stringify(ds));
  else window.localStorage.removeItem(KEY);
  window.dispatchEvent(new CustomEvent("datamind:dataset", { detail: ds }));
}

export function onDatasetChange(handler: (ds: ActiveDataset | null) => void): () => void {
  const listener = (e: Event) => handler((e as CustomEvent).detail as ActiveDataset | null);
  window.addEventListener("datamind:dataset", listener);
  return () => window.removeEventListener("datamind:dataset", listener);
}
