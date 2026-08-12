import { useEffect, useState } from "react";
import { askInConversation, createConversation, getMessages, listConversations } from "../api";
import type { ChatMessage, ConversationSummary } from "../types";

interface Props {
  knowledgeBaseId: number;
  knowledgeBaseName: string;
}

export function ChatPanel({ knowledgeBaseId, knowledgeBaseName }: Props) {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // On selecting a Knowledge Base: load its conversation list, and resume
  // the most recent one automatically (or start fresh if it has none).
  useEffect(() => {
    let cancelled = false;
    setError(null);
    setMessages([]);
    setConversationId(null);

    listConversations(knowledgeBaseId)
      .then(async (convos) => {
        if (cancelled) return;
        setConversations(convos);
        if (convos.length > 0) {
          await resumeConversation(convos[0].id);
        } else {
          await startNewChat();
        }
      })
      .catch((err) => !cancelled && setError(err instanceof Error ? err.message : "Failed to load"));

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [knowledgeBaseId]);

  async function resumeConversation(id: number) {
    setError(null);
    try {
      const records = await getMessages(id);
      setConversationId(id);
      setMessages(
        records.map((m) => ({ id: m.id, role: m.role, content: m.content, sources: m.sources ?? undefined }))
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversation");
    }
  }

  async function startNewChat() {
    setError(null);
    try {
      const conv = await createConversation(knowledgeBaseId);
      setConversationId(conv.id);
      setMessages([]);
      setConversations((prev) => [
        { id: conv.id, created_at: new Date().toISOString(), message_count: 0, preview: null },
        ...prev,
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start conversation");
    }
  }

  async function handleAsk(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || asking || conversationId === null) return;

    const userMessage: ChatMessage = { id: crypto.randomUUID(), role: "user", content: trimmed };
    setMessages((prev) => [...prev, userMessage]);
    setQuestion("");
    setAsking(true);

    try {
      const response = await askInConversation(conversationId, trimmed);
      setMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: response.answer,
          sources: response.sources,
        },
      ]);
      setConversations((prev) =>
        prev.map((c) =>
          c.id === conversationId ? { ...c, message_count: c.message_count + 2, preview: c.preview ?? trimmed } : c
        )
      );
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: `Error: ${err instanceof Error ? err.message : "Something went wrong"}`,
        },
      ]);
    } finally {
      setAsking(false);
    }
  }

  return (
    <div className="chat-panel">
      <div className="chat-panel-header">
        <h2>Ask {knowledgeBaseName}</h2>
        <button className="secondary-button" onClick={startNewChat} disabled={asking}>
          + New chat
        </button>
      </div>

      {conversations.length > 1 && (
        <div className="conversation-tabs">
          {conversations.map((c) => (
            <button
              key={c.id}
              className={`conversation-tab ${c.id === conversationId ? "conversation-tab-active" : ""}`}
              onClick={() => resumeConversation(c.id)}
            >
              {c.preview ?? "New chat"}
            </button>
          ))}
        </div>
      )}

      <div className="chat-messages">
        {error && <p className="form-error">{error}</p>}
        {messages.length === 0 && !error && (
          <p className="chat-empty">Ask a question about the documents in this Knowledge Base.</p>
        )}
        {messages.map((msg) => (
          <div key={msg.id} className={`chat-message chat-message-${msg.role}`}>
            <p>{msg.content}</p>
            {msg.sources && msg.sources.length > 0 && (
              <div className="chat-sources">
                <span className="chat-sources-label">Sources:</span>
                <ul>
                  {msg.sources.map((source, idx) => (
                    <li key={idx} title={source.snippet}>
                      {source.filename}
                      {source.location ? ` (${source.location})` : ""}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        ))}
        {asking && <div className="chat-message chat-message-assistant chat-thinking">Thinking...</div>}
      </div>

      <form className="chat-input" onSubmit={handleAsk}>
        <input
          placeholder="Ask a question..."
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={asking || conversationId === null}
        />
        <button type="submit" disabled={asking || !question.trim() || conversationId === null}>
          Send
        </button>
      </form>
    </div>
  );
}
