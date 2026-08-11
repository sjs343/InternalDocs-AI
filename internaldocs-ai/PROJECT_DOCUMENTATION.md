# InternalDocs AI — Project Documentation

A multi-Knowledge-Base RAG (Retrieval-Augmented Generation) assistant. Employees pick a
department's Knowledge Base (HR, IT, Engineering, Finance, ...) and ask questions that are
answered using only that department's documents, with citations back to the source.

**Live demo:** https://internaldocs-ai.vercel.app
**Backend API:** https://internaldocs-ai-backend.onrender.com/docs (Swagger UI)
**Source:** https://github.com/OmkarAdityaSahooo/internaldocs-ai

---

## 1. Project Overview

Most "RAG demo" projects are a single document you upload and chat with. This project is built
around a more realistic scenario: **an internal company knowledge assistant**, where:

- Documents naturally belong to different, isolated groups (departments) — not one big pile.
- Wrong or outdated answers have real consequences (e.g. quoting last year's leave policy).
- Documents get updated over time and old versions shouldn't silently poison new answers.
- Multiple people ask questions over time, and a running conversation should stay coherent.

Each of those realities drove an actual feature, rather than being decoration:

| Reality | Feature it justifies |
|---|---|
| Documents belong to different departments | Knowledge Bases with hard isolation |
| Wrong answers have consequences | Source citations, grounding, retrieval evaluation |
| Documents get updated | Document versioning / re-indexing |
| Conversations continue over multiple questions | Persisted chat history + query condensing |
| Multiple people use it | Authentication, per-user ownership |

## 2. Features

| Feature | What it does | Why it's here |
|---|---|---|
| **Knowledge Bases** | Named, isolated collections of documents (e.g. "HR") | Core multi-tenancy concept; a query in one KB can never retrieve another KB's content |
| **Multi-format ingestion** | PDF, DOCX, XLSX, TXT, MD | Real company docs aren't all PDFs |
| **Background processing + status** | Upload returns immediately with `processing`; a background task does the actual chunk/embed work | Uploads don't block the client; status is genuinely meaningful (not always instantly "ready") |
| **Document versioning** | Re-uploading a document creates a new version; the old one is deactivated (not deleted) | Policies get updated; stale content must stop being retrieved without losing audit history |
| **Hybrid search** | Combines pgvector cosine similarity with Postgres full-text search via Reciprocal Rank Fusion | Catches both semantic matches ("time off rules") and exact keyword matches ("VPN") |
| **Source citations** | Every answer references the document (and page/sheet where applicable) it came from | Lets someone verify or correct a wrong answer at its source |
| **Persisted multi-turn chat** | Conversations and messages are stored; follow-up questions are condensed against history before retrieval | "What about sick leave?" needs prior context to retrieve the right chunks |
| **Chat history browsing** | Past conversations per Knowledge Base are listed and resumable | Matches how real chat products behave — a session isn't disposable |
| **Authentication** | Email+password with JWT; every Knowledge Base belongs to a user | Multiple people use real deployments; data must not leak across accounts |
| **Original file storage** | Raw uploaded bytes are kept (in Postgres) alongside extracted text | Enables a future "download original" feature; deletion has something real to clean up |
| **Retrieval evaluation** | A small golden-set script measures whether the right document is retrieved | Most fresher RAG projects never measure whether retrieval actually works |

## 3. Tech Stack & Why

| Layer | Choice | Alternatives considered | Why this one |
|---|---|---|---|
| Backend | **FastAPI** | Flask, Django | Async-native, automatic OpenAPI docs, Pydantic validation baked in — the current default for AI-backed APIs |
| Frontend | **React + Vite + TypeScript** | Next.js, Streamlit/Gradio | Streamlit/Gradio are faster to build but aren't "real" frontend engineering; Next.js adds SSR complexity unrelated to RAG. Vite SPA is the middle ground |
| RAG orchestration | **Custom pipeline** (no framework) | LangChain, LlamaIndex | Writing chunking/retrieval/prompting by hand forces understanding every step — the explicit goal of this project. LangChain/LlamaIndex are worth knowing about for interviews, but their abstractions would have hidden exactly what this project set out to teach |
| Embeddings | **sentence-transformers, local** (`BAAI/bge-small-en-v1.5`) | OpenAI/Cohere hosted embeddings | Free, offline, no API key, runs on CPU. Hosted embedding APIs are faster to integrate but cost money and add a network dependency for something that runs fine locally at this scale |
| LLM | **Groq free-tier API** | Ollama (local) | The dev machine didn't have enough free RAM to run a local LLM comfortably. Groq's free tier is fast and requires no GPU. Ollama remains the natural choice if you want a fully offline stack |
| Database | **PostgreSQL + pgvector** | Separate vector DB (Chroma/Qdrant/FAISS) + separate relational DB | One database doing three jobs (relational data, vector search, full-text search) instead of running two systems. FAISS/Chroma/Qdrant are worth knowing as alternatives — they're purpose-built vector stores with more advanced ANN indexing at larger scale |
| Migrations | **Alembic** | Manual SQL, `create_all()` | `create_all()` was used for the very first table, then dropped once the schema started evolving across features — the realistic point to introduce migrations |
| Auth | **JWT (PyJWT + bcrypt)** | Session cookies, OAuth providers | Minimal, stateless, doesn't require a session store; no social login needed for a portfolio project |
| Deployment | **Render (backend) + Vercel (frontend) + Neon (Postgres)** | Railway, Netlify, Supabase | All free-tier. Neon and Supabase both support pgvector; Neon was chosen for being just a database (Supabase bundles auth/storage/realtime this project doesn't use) |

## 4. Architecture

```mermaid
flowchart TB
    subgraph Client["Browser"]
        FE[React + Vite + TS\nVercel]
    end

    subgraph Backend["FastAPI Backend (Render)"]
        AUTH[Auth\nsignup/login, JWT]
        API[REST API]
        ING[Ingestion Pipeline\nload -> chunk -> embed]
        RET[Retrieval Pipeline\nembed query -> hybrid search]
        GEN[Generation\nprompt assembly -> LLM call -> citations]
    end

    subgraph Storage["PostgreSQL + pgvector (Neon)"]
        REL[(Users, Knowledge Bases,\nDocuments, Versions, Chunks\n+ embeddings + full-text,\nConversations, Messages)]
    end

    LLM[Groq Free API\nhosted LLM]

    FE -->|Bearer JWT| API
    API --> AUTH
    API --> ING
    API --> RET
    ING -->|store chunks, vectors,\ntsvector, raw file bytes| REL
    RET -->|WHERE knowledge_base_id = ...\nAND owner_id = current user| REL
    RET --> GEN
    GEN -->|prompt with retrieved context| LLM
    LLM -->|answer| GEN
    GEN -->|answer + citations| API
    API --> FE
```

## 5. Knowledge Base Design (Isolation)

Each `Chunk` row carries a **denormalized `knowledge_base_id`** — copied down from
`document_version -> document -> knowledge_base` at ingestion time — specifically so every
retrieval query can filter with a single `WHERE knowledge_base_id = :kb_id` clause, no joins
required. This is the actual mechanism that guarantees isolation: it happens at the SQL/vector
query level, not as a prompt instruction to the LLM (an LLM can be argued with; a `WHERE` clause
cannot).

On top of that, every `KnowledgeBase` row has an `owner_id` (FK to `users`). All endpoints resolve
"the KB with this id **that belongs to the current user**" via a shared dependency
(`get_owned_knowledge_base` in `app/api/deps.py`) — a KB that exists but belongs to someone else
returns **404, not 403**, so a caller can't use the status code to enumerate which KB ids exist.

## 6. RAG Pipeline, Step by Step

1. **Document loading** (`app/services/loaders.py`) — format-specific parsers extract text as a
   list of `(location, text)` blocks: one per PDF page, one per XLSX sheet, or a single block for
   DOCX/TXT/MD (which have no reliable sub-document unit). Splitting into blocks *before* chunking
   is what lets a PDF chunk cite `p.3` and an XLSX chunk cite a sheet name.
2. **Chunking** (`app/services/chunking.py`) — fixed-size word-based chunks (~350 words) with
   overlap (~50 words), applied per block. Word count approximates token count; overlap prevents a
   sentence straddling a chunk boundary from losing meaning in both halves.
   *Alternative worth knowing:* semantic chunking (splitting at topic boundaries via embeddings or
   an LLM) — more accurate, more expensive, unnecessary at this project's document sizes.
3. **Embeddings** (`app/services/embeddings.py`) — `BAAI/bge-small-en-v1.5` (384-dim), loaded once
   at startup (not per-request) via a FastAPI lifespan hook. Every chunk and every query is
   embedded with the same model — a different model per side would make the vectors incomparable.
4. **Storage** — chunk text, embedding vector, a Postgres-generated `tsvector` column (for
   full-text search), and metadata (`knowledge_base_id`, `location`, `is_active`) all live in the
   `chunks` table.
5. **Retrieval** (`app/services/retrieval.py`) — **hybrid search**: the top 20 candidates by
   pgvector cosine distance and the top 20 by Postgres full-text rank (`ts_rank` on the
   `tsvector`) are combined via **Reciprocal Rank Fusion** (`score = sum(1/(60+rank))` across
   whichever list(s) a chunk appears in). RRF is used specifically because cosine distance and
   `ts_rank` live on incomparable scales — RRF only needs each list's *rank position*, sidestepping
   the need to normalize two different scoring systems.
6. **Query condensing** (`app/services/llm.py::condense_question`) — for any turn after the first
   in a conversation, an LLM call rewrites a follow-up ("What about sick leave?") into a
   standalone question before it's embedded — otherwise a bare follow-up embeds to whatever's
   semantically closest to those few words, which may have nothing to do with the topic just
   discussed.
7. **Context assembly & prompting** — retrieved chunks are formatted with source labels
   (`[filename p.3]`) and the LLM is instructed to answer **only** from that context, citing labels,
   and to say it doesn't know rather than guess.
8. **Generation** — Groq-hosted LLM produces the answer.
9. **Citation mapping** — the same chunks used for context are returned as structured `sources`
   (document id, filename, location, snippet) alongside the answer.
10. **Evaluation** (`app/eval/evaluate_retrieval.py`) — a hand-written golden set of
    (question, expected source document) pairs checks whether **retrieval** surfaces the right
    document, independent of whether the generated answer text reads well. Run via:
    ```bash
    docker compose exec backend python -m app.eval.evaluate_retrieval
    ```

### Grounding vs. hallucination — an observed example

Retrieval always returns its top-K "closest" candidates — there's no relevance threshold, so it
returns *something* even for an off-topic question. Grounding is enforced entirely by the prompt
instructing the LLM to refuse when the context doesn't answer the question. This was verified
directly during development: asking an HR Knowledge Base about VPN setup correctly returned "I
don't have that information" even though 3 (irrelevant) HR chunks were retrieved and shown to the
model as context.

## 7. Authentication & Authorization

- **Signup/login**: `POST /auth/signup` (JSON body), `POST /auth/login` (OAuth2 password form —
  the standard FastAPI shape, which also makes Swagger UI's "Authorize" button work out of the
  box). Passwords are hashed with `bcrypt`; tokens are signed JWTs (`PyJWT`, HS256) with a 7-day
  expiry.
- **Authorization**: every protected endpoint depends on `get_current_user` (decodes the bearer
  token) and, where relevant, `get_owned_knowledge_base` / `get_owned_document` /
  `get_owned_conversation` (`app/api/deps.py`) — each resolves the row **and** checks
  `.owner_id == current_user.id` in one place, reused across every router.
- **Secret**: `JWT_SECRET_KEY` must be a real random value in any deployed environment — the
  fallback default (`dev-insecure-secret-change-before-deploying`) is intentionally named to be
  impossible to miss in a code review.

## 8. Database Schema

```
users
  id, email (unique), hashed_password, created_at

knowledge_bases
  id, owner_id -> users.id, name, description, created_at
  unique(owner_id, name)  -- scoped per-owner, not globally

documents
  id, knowledge_base_id -> knowledge_bases.id, filename, format,
  status (processing|ready|failed), status_message, created_at

document_versions
  id, document_id -> documents.id, version_number, is_active,
  uploaded_at, raw_file (bytea, the original upload)
  unique(document_id, version_number)

chunks
  id, document_version_id -> document_versions.id,
  knowledge_base_id -> knowledge_bases.id  (denormalized for retrieval filtering)
  location (nullable), chunk_index, content, embedding (vector(384)),
  content_tsv (generated tsvector column, GIN-indexed), is_active

conversations
  id, knowledge_base_id -> knowledge_bases.id, created_at

messages
  id, conversation_id -> conversations.id, role (user|assistant),
  content, sources (jsonb snapshot, not a live FK), created_at
```

All child-of-KB foreign keys use `ON DELETE CASCADE`, so deleting a Knowledge Base removes every
document, version, chunk, conversation, and message beneath it in one operation — verified via a
dedicated test (`tests/test_retrieval_isolation.py`) and by manual cascade testing during
development.

`Message.sources` is a JSON **snapshot** taken at answer time, not a live foreign key to specific
chunks — so a message's citations stay meaningful even after the cited chunks are later
deactivated by a document re-index.

## 9. API Overview

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/signup` | Create an account, returns a JWT |
| POST | `/auth/login` | Log in (OAuth2 form), returns a JWT |
| POST | `/knowledge-bases` | Create a Knowledge Base |
| GET | `/knowledge-bases` | List your Knowledge Bases |
| GET | `/knowledge-bases/{id}` | Get one |
| DELETE | `/knowledge-bases/{id}` | Delete (cascades) |
| POST | `/knowledge-bases/{id}/documents/upload` | Upload a document (202, processes in background) |
| GET | `/knowledge-bases/{id}/documents` | List documents + status |
| GET | `/documents/{id}` | Get one document |
| POST | `/documents/{id}/reupload` | Re-index as a new version |
| DELETE | `/documents/{id}` | Delete (cascades) |
| POST | `/knowledge-bases/{id}/conversations` | Start a new conversation |
| GET | `/knowledge-bases/{id}/conversations` | List past conversations |
| GET | `/conversations/{id}/messages` | Get a conversation's messages |
| POST | `/conversations/{id}/ask` | Ask a question in a conversation |
| GET | `/health` | Liveness + DB connectivity check |

Full interactive docs (request/response schemas): `/docs` (Swagger UI), generated automatically by
FastAPI from the Pydantic models.

## 10. Docker Setup

Three services in `docker-compose.yml`:

- **db** — `pgvector/pgvector:pg16`, with `db-init/001-init.sql` enabling the `vector` extension on
  first boot.
- **backend** — multi-stage-free single image; installs a CPU-only PyTorch wheel explicitly (avoids
  pulling multi-GB CUDA libraries with no GPU to use), then the rest of `requirements.txt`. The
  container's start command runs `alembic upgrade head` before `uvicorn`, so the schema is never
  out of sync with the code that just started. `$PORT` (set by Render) and `$APP_ENV` control the
  exact command (no `--reload` outside development).
- **frontend** — multi-stage build: Node builds the static Vite bundle, then an `nginx:alpine`
  image serves it. `VITE_API_BASE_URL` is a **build arg**, not a runtime env var — Vite inlines env
  vars into the JS bundle at build time, and the browser (not the container) is what actually calls
  the API, so it must be a URL reachable from the browser.

## 11. Local Setup

```bash
cp backend/.env.example backend/.env
# edit backend/.env: set GROQ_API_KEY (https://console.groq.com/keys)

cp frontend/.env.example frontend/.env

docker compose up --build
```

- Backend: http://localhost:8000 (Swagger UI at `/docs`)
- Frontend: http://localhost:3000

For fast frontend iteration without a full Docker rebuild per change:
```bash
cd frontend && npm install && npm run dev
```
(runs on http://localhost:5173, hot-reloading; requires the backend running separately with that
origin listed in `CORS_ORIGINS`)

Sample documents for each department live in `sample-docs/`.

## 12. Git/GitHub Workflow

- Commits are organized thematically (backend, frontend, sample docs, deployment prep, auth) rather
  than replaying exact build chronology.
- `gh repo create ... --source=. --remote=origin` created the GitHub repo directly from the local
  clone; `gh auth setup-git` was needed once so plain `git push` uses `gh`'s stored credentials
  instead of hanging on an interactive credential prompt.
- Both Render and Vercel auto-deploy on every push to `master` (Blueprint/GitHub-connected apps
  default to this). Neither runs tests before deploying — `pytest` is only run locally/manually,
  which is a known gap (see Future Improvements).

## 13. Deployment

**Neon** (Postgres): free tier, `pgvector` extension enabled via one SQL command in the Neon SQL
Editor (`CREATE EXTENSION IF NOT EXISTS vector;`).

**Render** (backend): deployed via the committed `render.yaml` Blueprint. Secrets (`DATABASE_URL`,
`GROQ_API_KEY`, `CORS_ORIGINS`, `JWT_SECRET_KEY`) are set directly in Render's dashboard, never
committed. Free tier is 512MB RAM — a real concern given PyTorch + a local embedding model, but in
practice the deployment fit comfortably (verified by uploading and embedding a real document
post-deploy).

**Vercel** (frontend): root directory set to `frontend/`, framework auto-detected as Vite,
`VITE_API_BASE_URL` set to the Render backend's URL as a build-time environment variable.

**CORS**: the backend's `CORS_ORIGINS` env var had to include the exact Vercel origin
(`https://internaldocs-ai.vercel.app`) before the deployed frontend could call the deployed
backend — a common first-deploy gotcha.

## 14. Testing

```bash
docker compose exec backend pytest -v
```

Runs against a separate `ragdb_test` database (auto-created on the same Postgres server). 25 tests
across:

- **Pure logic** — chunking, format loaders (generates its own in-memory PDF/DOCX/XLSX fixtures
  rather than depending on files outside the test's own container filesystem).
- **DB-backed integration tests** for the two properties that matter most if they ever regress:
  Knowledge Base isolation (`test_retrieval_isolation.py`) and document versioning
  (`test_ingestion_versioning.py`).
- **API tests** (`test_conversations_api.py`, `test_auth.py`) using FastAPI's `TestClient`, with the
  LLM call mocked out — the suite never needs a real `GROQ_API_KEY` or network access, which
  matters for CI.

A subtlety worth knowing for interviews: tests that exercise `ingest_document_version` (a
background task that opens its **own** database session) can't share the same
rollback-per-test-wrapped session as the rest of the suite, because that code's own
`commit()`/`rollback()` calls would interfere with the outer test transaction's SAVEPOINT
bookkeeping. Those specific tests use a separate fixture (`real_session`) that commits for real to
the scratch test database instead.

## 15. Limitations

- **No CI**: tests run locally/manually, not automatically on push. A broken push still deploys.
- **No answer feedback (👍/👎)**: scoped out of v1; would need a `feedback` table and a UI affordance.
- **No reranking model**: retrieval stops at Reciprocal Rank Fusion; a cross-encoder reranking pass
  over the fused top-K would likely improve precision further at the cost of latency.
- **No rate limiting**: an authenticated user could hit `/ask` in a tight loop, burning Groq
  free-tier quota.
- **Free-tier deploy caveats**: Render's free web service spins down after 15 minutes of
  inactivity — the first request after idling takes noticeably longer while it spins back up.
- **Single-region, single-instance**: fine for a portfolio project, not a production scaling story.

## 16. Future Improvements

- CI (GitHub Actions running `pytest` on every push, ideally blocking deploy on failure).
- Answer feedback (👍/👎) stored per message, surfaced to whoever owns the source document.
- Cross-encoder reranking of the hybrid-search candidate pool before the final top-K.
- Rate limiting per user/IP.
- Email verification on signup.
- A "download original file" UI feature (the backend already stores the bytes — just needs an
  endpoint + button).
- Scheduled cleanup of very old inactive chunks (currently kept indefinitely for auditability).

## 17. RAG Concepts — Interview Prep

| Concept | This project | Alternatives to mention |
|---|---|---|
| **Document loading** | Format-specific parsers (pypdf, python-docx, openpyxl) | Unstructured.io, LlamaParse for more robust/complex document parsing |
| **Chunking** | Fixed-size word chunks with overlap, per logical block (page/sheet) | Semantic chunking, recursive character splitting, sentence-window chunking |
| **Embeddings** | Local `bge-small-en-v1.5` (384-dim), free/offline | OpenAI `text-embedding-3`, Cohere embed — hosted, cost money, higher quality on some benchmarks |
| **Vector search** | pgvector cosine distance inside Postgres | FAISS (library, no built-in metadata filtering), Chroma (embedded, simple), Qdrant/Weaviate/Pinecone (dedicated vector DB servers, better at very large scale) |
| **Metadata filtering** | `knowledge_base_id` + `is_active` in the `WHERE` clause | Same concept everywhere — the enforcement point (query-level, not prompt-level) is what matters |
| **Retrieval** | Hybrid: vector + Postgres full-text, fused via RRF | Pure vector search (simpler, misses exact keyword matches); BM25 alone (misses semantic matches) |
| **Top-K** | 4 final chunks (from a fused pool of up to 40 candidates) | Larger K = more recall, more context tokens, more chance of noise diluting the answer |
| **Context window management** | Chunks formatted with source labels, concatenated into the prompt | Would need summarization/compression for much larger document sets than this project's |
| **Prompting** | System prompt enforces "answer only from context, cite sources, say you don't know" | Few-shot prompting, structured output (JSON mode) for stricter citation formats |
| **Hallucination / grounding** | Enforced by prompt instruction, not retrieval filtering — retrieval always returns its top-K regardless of relevance | A similarity-score threshold on retrieval would be a complementary, stricter approach |
| **Reranking** | Not implemented — RRF fusion substitutes for it | Cross-encoder reranking (e.g. a `bge-reranker` model) scores query+chunk pairs directly, typically more accurate than embedding similarity alone |
| **Hybrid search** | Reciprocal Rank Fusion over vector + full-text candidate lists | Weighted score combination (needs score normalization, which RRF avoids needing) |
| **RAG evaluation** | Golden-set retrieval hit-rate script | RAGAS, TruLens for more comprehensive automated eval (faithfulness, answer relevance, context precision/recall) |

---

*This document describes the system as of the final build step. For exact current behavior, the
code and its inline comments (written to explain the "why," not just the "what") are the source of
truth.*
