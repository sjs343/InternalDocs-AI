export interface KnowledgeBase {
  id: number;
  name: string;
  description: string | null;
}

export type DocumentStatus = "processing" | "ready" | "failed";

export interface DocumentSummary {
  document_id: number;
  filename: string;
  format: string;
  status: DocumentStatus;
  status_message: string | null;
  version_number: number | null;
  chunk_count: number;
  created_at: string;
}

export interface Source {
  document_id: number;
  filename: string;
  location: string | null;
  snippet: string;
}

export interface AskResponse {
  conversation_id: number;
  answer: string;
  sources: Source[];
}

export interface ConversationSummary {
  id: number;
  created_at: string;
  message_count: number;
  preview: string | null;
}

export interface ChatMessageRecord {
  id: number;
  role: "user" | "assistant";
  content: string;
  sources: Source[] | null;
}

export interface ChatMessage {
  id: number | string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
}
