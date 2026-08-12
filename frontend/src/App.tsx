import { useEffect, useState } from "react";
import "./App.css";
import {
  clearToken,
  createKnowledgeBase,
  deleteKnowledgeBase,
  getToken,
  listKnowledgeBases,
  setUnauthorizedHandler,
} from "./api";
import { AuthPage } from "./components/AuthPage";
import { ChatPanel } from "./components/ChatPanel";
import { DocumentPanel } from "./components/DocumentPanel";
import { KnowledgeBaseSidebar } from "./components/KnowledgeBaseSidebar";
import { Logo } from "./components/Logo";
import type { KnowledgeBase } from "./types";

function App() {
  const [authenticated, setAuthenticated] = useState(() => getToken() !== null);
  const [knowledgeBases, setKnowledgeBases] = useState<KnowledgeBase[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    setUnauthorizedHandler(() => setAuthenticated(false));
  }, []);

  useEffect(() => {
    if (!authenticated) return;
    listKnowledgeBases()
      .then((kbs) => {
        setKnowledgeBases(kbs);
        if (kbs.length > 0) setSelectedId(kbs[0].id);
      })
      .catch((err) => setLoadError(err instanceof Error ? err.message : "Failed to load"));
  }, [authenticated]);

  async function handleCreate(name: string, description: string) {
    const kb = await createKnowledgeBase(name, description);
    setKnowledgeBases((prev) => [...prev, kb]);
    setSelectedId(kb.id);
  }

  async function handleDelete(id: number) {
    await deleteKnowledgeBase(id);
    setKnowledgeBases((prev) => {
      const remaining = prev.filter((kb) => kb.id !== id);
      setSelectedId((current) => (current === id ? remaining[0]?.id ?? null : current));
      return remaining;
    });
  }

  function handleLogout() {
    clearToken();
    setAuthenticated(false);
    setKnowledgeBases([]);
    setSelectedId(null);
  }

  if (!authenticated) {
    return <AuthPage onAuthenticated={() => setAuthenticated(true)} />;
  }

  const selectedKb = knowledgeBases.find((kb) => kb.id === selectedId) ?? null;

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header-brand">
          <Logo size={26} />
          <span className="app-header-title">InternalDocs AI</span>
        </div>
        <button className="secondary-button" onClick={handleLogout}>
          Log out
        </button>
      </header>

      <div className="app-layout">
        <KnowledgeBaseSidebar
          knowledgeBases={knowledgeBases}
          selectedId={selectedId}
          onSelect={setSelectedId}
          onCreate={handleCreate}
          onDelete={handleDelete}
        />

        <main className="app-main">
          {loadError && <p className="form-error">{loadError}</p>}
          {!selectedKb && !loadError && (
            <p className="app-placeholder">
              Select a Knowledge Base on the left, or create a new one to get started.
            </p>
          )}
          {selectedKb && (
            <>
              <DocumentPanel knowledgeBaseId={selectedKb.id} />
              <ChatPanel knowledgeBaseId={selectedKb.id} knowledgeBaseName={selectedKb.name} />
            </>
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
