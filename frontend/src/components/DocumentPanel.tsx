import { useEffect, useRef, useState } from "react";
import { deleteDocument, listDocuments, reuploadDocument, uploadDocument } from "../api";
import type { DocumentSummary } from "../types";

interface Props {
  knowledgeBaseId: number;
}

const SUPPORTED_EXTENSIONS = ".pdf,.docx,.xlsx,.txt,.md";
const POLL_INTERVAL_MS = 2000;

export function DocumentPanel({ knowledgeBaseId }: Props) {
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const reuploadInputRef = useRef<HTMLInputElement>(null);
  const [reuploadTargetId, setReuploadTargetId] = useState<number | null>(null);

  async function refresh() {
    try {
      setDocuments(await listDocuments(knowledgeBaseId));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load documents");
    }
  }

  useEffect(() => {
    refresh();
  }, [knowledgeBaseId]);

  // Poll while anything is still processing, so status flips to
  // ready/failed without the user needing to refresh manually.
  useEffect(() => {
    const hasProcessing = documents.some((doc) => doc.status === "processing");
    if (!hasProcessing) return;
    const timer = setInterval(refresh, POLL_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [documents, knowledgeBaseId]);

  async function handleUpload(file: File) {
    setUploading(true);
    setError(null);
    try {
      await uploadDocument(knowledgeBaseId, file);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleReupload(file: File) {
    if (reuploadTargetId === null) return;
    setUploading(true);
    setError(null);
    try {
      await reuploadDocument(reuploadTargetId, file);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Re-upload failed");
    } finally {
      setUploading(false);
      setReuploadTargetId(null);
      if (reuploadInputRef.current) reuploadInputRef.current.value = "";
    }
  }

  async function handleDelete(documentId: number) {
    if (!confirm("Delete this document and all its versions?")) return;
    try {
      await deleteDocument(documentId);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  return (
    <div className="document-panel">
      <div className="document-panel-header">
        <h2>Documents</h2>
        <div>
          <input
            ref={fileInputRef}
            type="file"
            accept={SUPPORTED_EXTENSIONS}
            style={{ display: "none" }}
            onChange={(e) => e.target.files?.[0] && handleUpload(e.target.files[0])}
          />
          <button onClick={() => fileInputRef.current?.click()} disabled={uploading}>
            {uploading ? "Uploading..." : "+ Upload document"}
          </button>
        </div>
      </div>

      <input
        ref={reuploadInputRef}
        type="file"
        accept={SUPPORTED_EXTENSIONS}
        style={{ display: "none" }}
        onChange={(e) => e.target.files?.[0] && handleReupload(e.target.files[0])}
      />

      {error && <p className="form-error">{error}</p>}

      <table className="document-table">
        <thead>
          <tr>
            <th>Filename</th>
            <th>Format</th>
            <th>Status</th>
            <th>Version</th>
            <th>Chunks</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {documents.map((doc) => (
            <tr key={doc.document_id}>
              <td>{doc.filename}</td>
              <td>{doc.format}</td>
              <td>
                <span className={`status-badge status-${doc.status}`}>{doc.status}</span>
                {doc.status === "failed" && doc.status_message && (
                  <span className="status-message" title={doc.status_message}>
                    ⚠
                  </span>
                )}
              </td>
              <td>{doc.version_number ?? "—"}</td>
              <td>{doc.chunk_count}</td>
              <td className="document-actions">
                <button
                  className="link-button"
                  onClick={() => {
                    setReuploadTargetId(doc.document_id);
                    reuploadInputRef.current?.click();
                  }}
                >
                  Re-upload
                </button>
                <button className="link-button danger" onClick={() => handleDelete(doc.document_id)}>
                  Delete
                </button>
              </td>
            </tr>
          ))}
          {documents.length === 0 && (
            <tr>
              <td colSpan={6} className="document-empty">
                No documents yet. Upload a PDF, DOCX, XLSX, TXT, or MD file.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
