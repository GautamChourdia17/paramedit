export type FileInfo = {
  path: string;
  exists: boolean;
  size_bytes: number;
  mime_hint: string;
  module: string | null;
  details: Record<string, unknown>;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      /* ignore */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ ok: boolean; version: string; tagline: string }>("/api/health"),
  doctor: () => request<Record<string, unknown>>("/api/doctor"),
  capabilities: () => request<Record<string, unknown>>("/api/capabilities"),
  session: () =>
    request<{ history: unknown[]; errors: unknown[]; timeline: unknown[] }>("/api/session"),
  settings: () =>
    request<{ settings: Record<string, unknown>; has_api_key: boolean; workspace_default: string }>(
      "/api/settings",
    ),
  saveSettings: (settings: Record<string, unknown>, api_key?: string | null) =>
    request("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ settings, api_key }),
    }),
  upload: async (file: File, workspace?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (workspace) form.append("workspace", workspace);
    return request<{ path: string; info: FileInfo }>("/api/upload", {
      method: "POST",
      body: form,
    });
  },
  inspect: (path: string, workspace?: string) =>
    request<FileInfo>("/api/inspect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path, workspace }),
    }),
  bridgePrompt: (payload: {
    instruction: string;
    path?: string;
    assistant: string;
    include_full_instructions?: boolean;
  }) =>
    request<{ prompt: string; help: { steps: string; note: string }; assistant: string }>(
      "/api/bridge/prompt",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      },
    ),
  validatePep: (text: string, selected_path?: string) =>
    request<{
      ok: boolean;
      errors: string[];
      warnings: string[];
      requires_confirmation: boolean;
      document: Record<string, unknown> | null;
    }>("/api/pep/validate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, selected_path }),
    }),
  dryRunPep: (document: Record<string, unknown>, selected_path?: string) =>
    request<Record<string, unknown>>("/api/pep/dry-run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ document, selected_path }),
    }),
  executePep: (
    document: Record<string, unknown>,
    selected_path: string | undefined,
    allow_destructive: boolean,
  ) =>
    request<Record<string, unknown>>("/api/pep/execute", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ document, selected_path, allow_destructive }),
    }),
  undo: () =>
    request<Record<string, unknown>>("/api/undo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    }),
  generateAi: (instruction: string, path?: string, assistant = "chatgpt") =>
    request<Record<string, unknown>>("/api/ai/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ instruction, path, assistant }),
    }),
  fileUrl: (path: string) => `/api/file?path=${encodeURIComponent(path)}`,
  exportUrl: (path: string) => `/api/export?path=${encodeURIComponent(path)}`,
};

export const ASSISTANTS = [
  { id: "chatgpt", label: "ChatGPT Free" },
  { id: "claude", label: "Claude Free" },
  { id: "gemini", label: "Gemini" },
  { id: "grok", label: "Grok" },
  { id: "cursor", label: "Cursor" },
] as const;
