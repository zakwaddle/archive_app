PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS raw_files (
    id INTEGER PRIMARY KEY,
    original_path TEXT NOT NULL,
    filename TEXT NOT NULL,
    extension TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    modified_at TEXT NOT NULL,
    sha256 TEXT NOT NULL UNIQUE,
    imported_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    raw_file_id INTEGER NOT NULL UNIQUE,
    title TEXT NOT NULL,
    source_type TEXT NOT NULL,
    normalized_text TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (raw_file_id) REFERENCES raw_files(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS document_summaries (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL,
    model_name TEXT NOT NULL,
    model_path TEXT NOT NULL,
    summary_text TEXT NOT NULL,
    key_ideas_json TEXT NOT NULL DEFAULT '[]',
    notable_terms_json TEXT NOT NULL DEFAULT '[]',
    open_questions_json TEXT NOT NULL DEFAULT '[]',
    possible_related_concepts_json TEXT NOT NULL DEFAULT '[]',
    prompt_system TEXT NOT NULL,
    prompt_user TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    start_char INTEGER NOT NULL,
    end_char INTEGER NOT NULL,
    token_estimate INTEGER NOT NULL,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    UNIQUE (document_id, chunk_index)
);

CREATE TABLE IF NOT EXISTS processing_runs (
    id INTEGER PRIMARY KEY,
    raw_file_id INTEGER,
    input_path TEXT NOT NULL,
    importer_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('success', 'failure', 'skipped_duplicate')),
    error_message TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    FOREIGN KEY (raw_file_id) REFERENCES raw_files(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS chunk_embeddings (
    id INTEGER PRIMARY KEY,
    chunk_id INTEGER NOT NULL,
    model_name TEXT NOT NULL,
    model_path TEXT NOT NULL,
    dimensions INTEGER NOT NULL,
    embedding BLOB NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (chunk_id) REFERENCES chunks(id) ON DELETE CASCADE,
    UNIQUE (chunk_id, model_name, model_path)
);

CREATE TABLE IF NOT EXISTS idea_embeddings (
    id INTEGER PRIMARY KEY,
    idea_id INTEGER NOT NULL,
    model_name TEXT NOT NULL,
    model_path TEXT NOT NULL,
    dimensions INTEGER NOT NULL,
    embedding BLOB NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (idea_id) REFERENCES ideas(id) ON DELETE CASCADE,
    UNIQUE (idea_id, model_name, model_path)
);

CREATE TABLE IF NOT EXISTS worker_runs (
    id INTEGER PRIMARY KEY,
    worker_definition_id INTEGER,
    worker_name TEXT NOT NULL,
    model_name TEXT NOT NULL,
    model_path TEXT NOT NULL,
    input_type TEXT NOT NULL,
    input_id INTEGER NOT NULL,
    prompt_system TEXT NOT NULL,
    prompt_user TEXT NOT NULL,
    output_text TEXT,
    output_json TEXT,
    status TEXT NOT NULL CHECK (status IN ('success', 'failure')),
    error_message TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    finished_at TEXT NOT NULL,
    FOREIGN KEY (worker_definition_id) REFERENCES worker_definitions(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS worker_definitions (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    input_type TEXT NOT NULL,
    system_prompt TEXT NOT NULL,
    user_prompt_template TEXT NOT NULL,
    model_name TEXT NOT NULL,
    model_path TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS idea_extraction_runs (
    id INTEGER PRIMARY KEY,
    scope_type TEXT NOT NULL CHECK (scope_type IN ('document', 'all_unprocessed')),
    scope_id INTEGER,
    model_name TEXT NOT NULL,
    model_path TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('running', 'success', 'failure', 'canceled')),
    cancel_requested INTEGER NOT NULL DEFAULT 0,
    total_chunks INTEGER NOT NULL DEFAULT 0,
    processed_chunks INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS ideas (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    idea_type TEXT NOT NULL,
    short_description TEXT NOT NULL,
    source_text_excerpt TEXT NOT NULL,
    why_it_matters TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK (status IN ('candidate', 'accepted', 'rejected', 'developed', 'merged')) DEFAULT 'candidate',
    open_questions_json TEXT NOT NULL DEFAULT '[]',
    possible_related_terms_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS idea_sources (
    id INTEGER PRIMARY KEY,
    idea_id INTEGER NOT NULL,
    extraction_run_id INTEGER NOT NULL,
    raw_file_id INTEGER,
    document_id INTEGER NOT NULL,
    chunk_id INTEGER NOT NULL,
    source_path TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (idea_id) REFERENCES ideas(id) ON DELETE CASCADE,
    FOREIGN KEY (extraction_run_id) REFERENCES idea_extraction_runs(id) ON DELETE CASCADE,
    FOREIGN KEY (raw_file_id) REFERENCES raw_files(id) ON DELETE SET NULL,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    FOREIGN KEY (chunk_id) REFERENCES chunks(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS graph_edges (
    id INTEGER PRIMARY KEY,
    source_type TEXT NOT NULL,
    source_id INTEGER NOT NULL,
    target_type TEXT NOT NULL,
    target_id INTEGER NOT NULL,
    edge_type TEXT NOT NULL CHECK (edge_type IN (
        'supports',
        'contradicts',
        'develops',
        'echoes',
        'applies_to',
        'emerged_from',
        'refines',
        'reframes',
        'depends_on',
        'example_of',
        'related_to'
    )),
    note TEXT NOT NULL DEFAULT '',
    confidence REAL NOT NULL DEFAULT 1.0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK (confidence >= 0 AND confidence <= 1)
);

CREATE TABLE IF NOT EXISTS idea_relation_suggestions (
    id INTEGER PRIMARY KEY,
    source_idea_id INTEGER NOT NULL,
    target_idea_id INTEGER NOT NULL,
    suggested_edge_type TEXT NOT NULL CHECK (suggested_edge_type IN (
        'supports',
        'contradicts',
        'develops',
        'echoes',
        'applies_to',
        'emerged_from',
        'refines',
        'reframes',
        'depends_on',
        'example_of',
        'related_to',
        'possible_duplicate'
    )),
    rationale TEXT NOT NULL DEFAULT '',
    confidence REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK (status IN ('candidate', 'accepted', 'rejected', 'ignored')) DEFAULT 'candidate',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (source_idea_id) REFERENCES ideas(id) ON DELETE CASCADE,
    FOREIGN KEY (target_idea_id) REFERENCES ideas(id) ON DELETE CASCADE,
    CHECK (source_idea_id <> target_idea_id),
    CHECK (confidence >= 0 AND confidence <= 1)
);

CREATE TABLE IF NOT EXISTS concepts (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    concept_type TEXT NOT NULL DEFAULT 'concept',
    status TEXT NOT NULL CHECK (status IN ('active', 'archived')) DEFAULT 'active',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS concept_members (
    id INTEGER PRIMARY KEY,
    concept_id INTEGER NOT NULL,
    idea_id INTEGER NOT NULL,
    relationship_type TEXT NOT NULL CHECK (relationship_type IN (
        'rendering_of',
        'example_of',
        'supports',
        'develops',
        'application_of',
        'tension_with',
        'related_to'
    )),
    note TEXT NOT NULL DEFAULT '',
    confidence REAL NOT NULL DEFAULT 1.0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (concept_id) REFERENCES concepts(id) ON DELETE CASCADE,
    FOREIGN KEY (idea_id) REFERENCES ideas(id) ON DELETE CASCADE,
    UNIQUE (concept_id, idea_id),
    CHECK (confidence >= 0 AND confidence <= 1)
);

CREATE TABLE IF NOT EXISTS concept_suggestions (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    suggested_concept_type TEXT NOT NULL DEFAULT 'concept',
    idea_ids_json TEXT NOT NULL DEFAULT '[]',
    rationale TEXT NOT NULL DEFAULT '',
    confidence REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK (status IN ('candidate', 'accepted', 'rejected', 'ignored')) DEFAULT 'candidate',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK (confidence >= 0 AND confidence <= 1)
);

CREATE INDEX IF NOT EXISTS idx_raw_files_sha256 ON raw_files (sha256);
CREATE INDEX IF NOT EXISTS idx_raw_files_original_path ON raw_files (original_path);
CREATE INDEX IF NOT EXISTS idx_documents_raw_file_id ON documents (raw_file_id);
CREATE INDEX IF NOT EXISTS idx_document_summaries_document ON document_summaries (document_id, created_at);
CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks (document_id);
CREATE INDEX IF NOT EXISTS idx_processing_runs_status ON processing_runs (status);
CREATE INDEX IF NOT EXISTS idx_processing_runs_input_path ON processing_runs (input_path);
CREATE INDEX IF NOT EXISTS idx_chunk_embeddings_chunk_id ON chunk_embeddings (chunk_id);
CREATE INDEX IF NOT EXISTS idx_chunk_embeddings_model ON chunk_embeddings (model_name, model_path);
CREATE INDEX IF NOT EXISTS idx_idea_embeddings_idea_id ON idea_embeddings (idea_id);
CREATE INDEX IF NOT EXISTS idx_idea_embeddings_model ON idea_embeddings (model_name, model_path);
CREATE INDEX IF NOT EXISTS idx_worker_runs_input ON worker_runs (input_type, input_id);
CREATE INDEX IF NOT EXISTS idx_worker_runs_worker ON worker_runs (worker_name);
CREATE INDEX IF NOT EXISTS idx_worker_runs_definition ON worker_runs (worker_definition_id);
CREATE INDEX IF NOT EXISTS idx_worker_definitions_enabled ON worker_definitions (enabled, input_type);
CREATE INDEX IF NOT EXISTS idx_idea_extraction_runs_status ON idea_extraction_runs (status, started_at);
CREATE INDEX IF NOT EXISTS idx_ideas_type_status ON ideas (idea_type, status);
CREATE INDEX IF NOT EXISTS idx_idea_sources_idea ON idea_sources (idea_id);
CREATE INDEX IF NOT EXISTS idx_idea_sources_chunk ON idea_sources (chunk_id);
CREATE INDEX IF NOT EXISTS idx_idea_sources_document ON idea_sources (document_id);
CREATE INDEX IF NOT EXISTS idx_graph_edges_source ON graph_edges (source_type, source_id);
CREATE INDEX IF NOT EXISTS idx_graph_edges_target ON graph_edges (target_type, target_id);
CREATE INDEX IF NOT EXISTS idx_graph_edges_type ON graph_edges (edge_type);
CREATE INDEX IF NOT EXISTS idx_relation_suggestions_status ON idea_relation_suggestions (status, updated_at);
CREATE INDEX IF NOT EXISTS idx_relation_suggestions_source ON idea_relation_suggestions (source_idea_id);
CREATE INDEX IF NOT EXISTS idx_relation_suggestions_target ON idea_relation_suggestions (target_idea_id);
CREATE INDEX IF NOT EXISTS idx_relation_suggestions_type ON idea_relation_suggestions (suggested_edge_type);
CREATE INDEX IF NOT EXISTS idx_concepts_status ON concepts (status, updated_at);
CREATE INDEX IF NOT EXISTS idx_concept_members_concept ON concept_members (concept_id);
CREATE INDEX IF NOT EXISTS idx_concept_members_idea ON concept_members (idea_id);
CREATE INDEX IF NOT EXISTS idx_concept_suggestions_status ON concept_suggestions (status, updated_at);
