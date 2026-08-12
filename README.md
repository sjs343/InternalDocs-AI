# InternalDocs AI

A multi-Knowledge-Base RAG assistant (HR / IT / Engineering / Finance style document Q&A with citations).
Full design notes, architecture, and rationale live in `PROJECT_DOCUMENTATION.md`. This README covers
running the project locally.

**Live demo:** https://internaldocs-ai.vercel.app

## Status

Feature-complete and deployed. The full stack — Postgres+pgvector, FastAPI backend, and the React
frontend — runs via a single `docker compose up --build`, with authentication, multiple isolated
Knowledge Bases per user, multi-format ingestion, document versioning, persisted multi-turn chat
with query condensing and history browsing, hybrid search, original file storage, a retrieval
evaluation script, and a pytest suite. See `PROJECT_DOCUMENTATION.md` for the full write-up,
including limitations and future improvements.

## Quick start (local dev, everything dockerized)

```bash
cp backend/.env.example backend/.env
# then edit backend/.env and set GROQ_API_KEY (get a free one at https://console.groq.com/keys)
docker compose up --build
```

This starts Postgres, the backend (http://localhost:8000), and the frontend
(http://localhost:3000) together. Migrations run automatically on backend container start.

Check the API is up and can reach the database:

```bash
curl http://localhost:8000/health
```

Sign up and save the token (every endpoint below except `/health` and `/auth/*` requires it):

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email": "you@example.com", "password": "correcthorsebattery"}' | python -c "import json,sys; print(json.load(sys.stdin)['access_token'])")
```

(Already signed up? Log in instead: `curl -X POST http://localhost:8000/auth/login -d "username=you@example.com&password=..."`
with `Content-Type: application/x-www-form-urlencoded` — it's an OAuth2 password form, not JSON.)

Create a Knowledge Base:

```bash
curl -X POST http://localhost:8000/knowledge-bases \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name": "HR", "description": "Human Resources policies"}'
```

Upload a document to it (sample docs for each department live in `sample-docs/`):

```bash
curl -X POST http://localhost:8000/knowledge-bases/1/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@sample-docs/hr_leave_policy.pdf;type=application/pdf"
```

Check ingestion status (processing happens in the background):

```bash
curl http://localhost:8000/knowledge-bases/1/documents -H "Authorization: Bearer $TOKEN"
```

Start a conversation and ask a question, scoped to that Knowledge Base (retrieval uses hybrid
vector + full-text search, and follow-up questions are condensed against chat history):

```bash
curl -X POST http://localhost:8000/knowledge-bases/1/conversations -H "Authorization: Bearer $TOKEN"
# -> {"id": 1, "knowledge_base_id": 1}

curl -X POST http://localhost:8000/conversations/1/ask \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"question": "How many days of annual leave do I get?"}'

curl -X POST http://localhost:8000/conversations/1/ask \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"question": "What about sick leave?"}'
```

Re-upload a document to create a new version (old chunks stop being retrieved, but aren't deleted):

```bash
curl -X POST http://localhost:8000/documents/1/reupload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@sample-docs/hr_leave_policy.pdf;type=application/pdf"
```

Interactive API docs (Swagger UI): http://localhost:8000/docs — use the "Authorize" button (top
right) with your email/password to try authenticated endpoints directly from the browser.

## Frontend without Docker (faster iteration, hot reload)

The dockerized frontend (`docker compose up`) rebuilds the whole static bundle on every change,
which is slow for UI work. For active frontend development, run it outside Docker instead:

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Opens on http://localhost:5173 (or the next free port — Vite auto-increments if taken). Requires
the backend to be running (either dockerized or separately) with `CORS_ORIGINS` in `backend/.env`
including whichever port Vite actually picked.

## RAG evaluation

A small golden-set script measures retrieval hit-rate (did the expected document show up in the
top-K results?) — independent of how good the generated answer text reads. Assumes you've signed
up and uploaded the `sample-docs/` files to matching Knowledge Bases (HR, IT, Engineering, Finance)
under that account (Knowledge Base names are only unique per-account, so the script needs to know
whose):

```bash
docker compose exec backend python -m app.eval.evaluate_retrieval --email you@example.com
```

## Tests

```bash
docker compose exec backend pytest -v
```

Runs against a separate `ragdb_test` database (auto-created on the same Postgres server) — never
your dev data. Covers pure logic (chunking, format loaders), DB-backed integration tests for the
two safety-critical behaviors (Knowledge Base isolation, document versioning), and an API test with
the LLM mocked out (no real `GROQ_API_KEY` or network access needed to run the suite).

## Database migrations

Schema changes go through Alembic, not `create_all()`. After changing a model in
`backend/app/db/models.py`:

```bash
docker compose run --rm backend alembic revision --autogenerate -m "describe the change"
```

Review the generated file in `backend/alembic/versions/` (autogenerate doesn't always import
`pgvector.sqlalchemy` correctly for `Vector` columns — check it manually), then apply it:

```bash
docker compose up -d --build
```

(the container's start command runs `alembic upgrade head` automatically before serving)

## Stop everything

```bash
docker compose down
```

Add `-v` to also delete the Postgres data volume (useful if you want a totally clean database):

```bash
docker compose down -v
```
