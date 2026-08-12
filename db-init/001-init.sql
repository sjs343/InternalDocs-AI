-- Runs automatically on first container start (only when the data volume is empty).
-- pgvector/pgvector images ship the extension binary, but it still needs to be
-- enabled per-database before "vector" columns can be used.
CREATE EXTENSION IF NOT EXISTS vector;
