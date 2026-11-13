CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE candidate_embeddings (
    candidate_id uuid PRIMARY KEY REFERENCES candidates (id) ON DELETE CASCADE,
    model_id     text        NOT NULL,
    profile_hash text        NOT NULL,
    embedding    vector(512) NOT NULL,
    updated_at   timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_candidate_embeddings_hnsw
    ON candidate_embeddings USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);