import { useState } from "react";
import type { KnowledgeBase } from "../types";

interface Props {
  knowledgeBases: KnowledgeBase[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  onCreate: (name: string, description: string) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
}

export function KnowledgeBaseSidebar({ knowledgeBases, selectedId, onSelect, onCreate, onDelete }: Props) {
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    setError(null);
    try {
      await onCreate(name.trim(), description.trim());
      setName("");
      setDescription("");
      setShowForm(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create Knowledge Base");
    } finally {
      setCreating(false);
    }
  }

  async function handleDelete(e: React.MouseEvent, kb: KnowledgeBase) {
    e.stopPropagation();
    if (!confirm(`Delete "${kb.name}" and everything in it? This can't be undone.`)) return;
    setDeletingId(kb.id);
    try {
      await onDelete(kb.id);
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <aside className="sidebar">
      <p className="sidebar-subtitle">Knowledge Bases</p>

      <ul className="kb-list">
        {knowledgeBases.map((kb) => (
          <li key={kb.id}>
            <div
              className={`kb-item ${kb.id === selectedId ? "kb-item-active" : ""}`}
              onClick={() => onSelect(kb.id)}
              role="button"
              tabIndex={0}
            >
              <div className="kb-item-text">
                <span className="kb-name">{kb.name}</span>
                {kb.description && <span className="kb-description">{kb.description}</span>}
              </div>
              <button
                className="kb-delete-button"
                title={`Delete ${kb.name}`}
                onClick={(e) => handleDelete(e, kb)}
                disabled={deletingId === kb.id}
              >
                {deletingId === kb.id ? "…" : "✕"}
              </button>
            </div>
          </li>
        ))}
        {knowledgeBases.length === 0 && (
          <li className="kb-empty">No Knowledge Bases yet — create one below.</li>
        )}
      </ul>

      {showForm ? (
        <form className="kb-form" onSubmit={handleCreate}>
          <input
            placeholder="Name (e.g. HR)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            autoFocus
          />
          <input
            placeholder="Description (optional)"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          {error && <p className="form-error">{error}</p>}
          <div className="kb-form-actions">
            <button type="submit" disabled={creating || !name.trim()}>
              {creating ? "Creating..." : "Create"}
            </button>
            <button type="button" className="secondary" onClick={() => setShowForm(false)}>
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <button className="new-kb-button" onClick={() => setShowForm(true)}>
          + New Knowledge Base
        </button>
      )}
    </aside>
  );
}
