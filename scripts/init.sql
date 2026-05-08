-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Games table (parent entity)
CREATE TABLE IF NOT EXISTS games (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) UNIQUE NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Rulebooks table (multiple per game)
CREATE TABLE IF NOT EXISTS rulebooks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    game_id UUID REFERENCES games(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    rulebook_type VARCHAR(50) NOT NULL DEFAULT 'base',
    filename VARCHAR(255) NOT NULL,
    file_hash VARCHAR(64),
    total_pages INT,
    uploaded_at TIMESTAMP DEFAULT NOW(),
    processed BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    CONSTRAINT valid_rulebook_type CHECK (rulebook_type IN ('base', 'expansion', 'errata', 'faq'))
);

-- Chunks table with vector embeddings
CREATE TABLE IF NOT EXISTS chunks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    rulebook_id UUID REFERENCES rulebooks(id) ON DELETE CASCADE,
    page_number INT NOT NULL,
    text TEXT NOT NULL,
    chunk_type VARCHAR(50),
    section_title VARCHAR(255),
    embedding vector(1536),
    position JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Page images for screenshot display
CREATE TABLE IF NOT EXISTS page_images (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    rulebook_id UUID REFERENCES rulebooks(id) ON DELETE CASCADE,
    page_number INT NOT NULL,
    image_path VARCHAR(500) NOT NULL,
    width INT,
    height INT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_rulebooks_game ON rulebooks(game_id);
CREATE INDEX IF NOT EXISTS idx_rulebooks_hash ON rulebooks(file_hash);
CREATE INDEX IF NOT EXISTS idx_rulebooks_active ON rulebooks(is_active);
CREATE INDEX IF NOT EXISTS idx_chunks_rulebook ON chunks(rulebook_id);
CREATE INDEX IF NOT EXISTS idx_chunks_page ON chunks(page_number);
CREATE INDEX IF NOT EXISTS idx_page_images_rulebook ON page_images(rulebook_id);
CREATE INDEX IF NOT EXISTS idx_page_images_page ON page_images(page_number);

-- Create IVFFlat index for vector similarity search
-- Note: This index requires some data to exist first, so we create it conditionally
-- For initial setup, we'll use exact search until enough data exists
-- CREATE INDEX ON chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- Function to create vector index after data is loaded
CREATE OR REPLACE FUNCTION create_vector_index_if_needed()
RETURNS void AS $$
DECLARE
    chunk_count INT;
BEGIN
    SELECT COUNT(*) INTO chunk_count FROM chunks WHERE embedding IS NOT NULL;

    -- Create IVFFlat index only if we have enough data (at least 1000 vectors)
    IF chunk_count >= 1000 THEN
        -- Check if index already exists
        IF NOT EXISTS (
            SELECT 1 FROM pg_indexes WHERE indexname = 'chunks_embedding_idx'
        ) THEN
            CREATE INDEX chunks_embedding_idx ON chunks
            USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
        END IF;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- Grant permissions (if needed for specific users)
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO your_user;
-- GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO your_user;
