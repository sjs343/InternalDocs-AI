import type {
  AskResponse,
  ChatMessageRecord,
  ConversationSummary,
  DocumentSummary,
  KnowledgeBase,
} from "./types";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const TOKEN_STORAGE_KEY = "internaldocs_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

function setToken(token: string): void {
  localStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_STORAGE_KEY);
}

// Set by App.tsx so any request that gets a 401 (expired/invalid token) can
// immediately drop the user back to the login screen, instead of every
// component having to check for it individually.
let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(handler: () => void): void {
  onUnauthorized = handler;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (options?.body && !(options.body instanceof FormData) && !(options.body instanceof URLSearchParams)) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { headers, ...options });

  // /auth/* returning 401 means "wrong credentials" (a normal, expected
  // response to show the user) — not "your session expired." Only treat a
  // 401 from an already-authenticated request as a session problem.
  if (response.status === 401 && !path.startsWith("/auth/")) {
    clearToken();
    onUnauthorized?.();
    throw new Error("Session expired — please log in again.");
  }

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = body.detail ?? detail;
    } catch {
      // response wasn't JSON — fall back to statusText
    }
    throw new Error(detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export async function signup(email: string, password: string): Promise<void> {
  const { access_token } = await request<{ access_token: string }>("/auth/signup", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  setToken(access_token);
}

export async function login(email: string, password: string): Promise<void> {
  const { access_token } = await request<{ access_token: string }>("/auth/login", {
    method: "POST",
    body: new URLSearchParams({ username: email, password }),
  });
  setToken(access_token);
}

export function listKnowledgeBases(): Promise<KnowledgeBase[]> {
  return request("/knowledge-bases");
}

export function createKnowledgeBase(name: string, description: string): Promise<KnowledgeBase> {
  return request("/knowledge-bases", {
    method: "POST",
    body: JSON.stringify({ name, description: description || null }),
  });
}

export function deleteKnowledgeBase(kbId: number): Promise<void> {
  return request(`/knowledge-bases/${kbId}`, { method: "DELETE" });
}

export function listDocuments(kbId: number): Promise<DocumentSummary[]> {
  return request(`/knowledge-bases/${kbId}/documents`);
}

export function uploadDocument(kbId: number, file: File): Promise<{ document_id: number }> {
  const formData = new FormData();
  formData.append("file", file);
  return request(`/knowledge-bases/${kbId}/documents/upload`, {
    method: "POST",
    body: formData,
  });
}

export function reuploadDocument(documentId: number, file: File): Promise<{ document_id: number }> {
  const formData = new FormData();
  formData.append("file", file);
  return request(`/documents/${documentId}/reupload`, {
    method: "POST",
    body: formData,
  });
}

export function deleteDocument(documentId: number): Promise<void> {
  return request(`/documents/${documentId}`, { method: "DELETE" });
}

export function listConversations(kbId: number): Promise<ConversationSummary[]> {
  return request(`/knowledge-bases/${kbId}/conversations`);
}

export function createConversation(kbId: number): Promise<{ id: number; knowledge_base_id: number }> {
  return request(`/knowledge-bases/${kbId}/conversations`, { method: "POST" });
}

export function getMessages(conversationId: number): Promise<ChatMessageRecord[]> {
  return request(`/conversations/${conversationId}/messages`);
}

export function askInConversation(conversationId: number, question: string): Promise<AskResponse> {
  return request(`/conversations/${conversationId}/ask`, {
    method: "POST",
    body: JSON.stringify({ question }),
  });
}
