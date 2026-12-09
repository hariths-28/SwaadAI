// Fetch helpers for the FastAPI backend (PRD 9.3). Owner: Person 4.
import type { PantryItem, Settings } from "./types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { cache: "no-store", ...init });
  if (!res.ok) throw new Error(`${init?.method ?? "GET"} ${path} -> ${res.status}`);
  return res.json() as Promise<T>;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, {
    method: "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });

export const api = {
  health: () => request<{ ok: boolean }>("/api/health"),
  reset: () => post<{ ok: boolean }>("/api/demo/reset"),
  pantry: () => request<PantryItem[]>("/api/households/1/pantry"),
  settings: () => request<Settings>("/api/households/1/settings"),
  // TODO(P4): add the rest of 9.3 as the backend routes land.
};
