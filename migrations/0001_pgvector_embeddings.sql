CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS target_profiles (
    id text PRIMARY KEY,
    target_roles jsonb NOT NULL,
    skills jsonb NOT NULL,
    preferred_company_categories jsonb NOT NULL,
    created_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS embeddings (
    id text PRIMARY KEY,
    source_type text NOT NULL,
    source_id text NOT NULL,
    model_name text NOT NULL,
    embedding vector(1536) NOT NULL,
    text_hash text NOT NULL,
    created_at timestamptz NOT NULL,
    UNIQUE (source_type, source_id, model_name, text_hash)
);

CREATE INDEX IF NOT EXISTS embeddings_source_lookup_idx
    ON embeddings (source_type, source_id, model_name, created_at DESC);

CREATE INDEX IF NOT EXISTS embeddings_text_hash_idx
    ON embeddings (model_name, text_hash);

CREATE INDEX IF NOT EXISTS embeddings_vector_cosine_idx
    ON embeddings
    USING hnsw (embedding vector_cosine_ops);
