# Archive App Backend

Flask API for local archive ingestion, search, embeddings, document workers, idea extraction, and idea graph management.

## Run

From the repository root:

```bash
npm run dev
```

The dev launcher sets local model defaults from `roadmap.md`:

```bash
EMBEDDING_MODEL_PATH=/storage/gguf/nomic-embed-text-v2-moe.Q8_0.gguf
EMBEDDING_MODEL_NAME=nomic_embed_text_v2_moe_q8_0
GENERATION_MODEL_PATH=/storage/gguf/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf
GENERATION_MODEL_NAME=Qwen3.6-35B-A3B
```

Export any of those variables before running `npm run dev` to override the defaults.

Backend only:

```bash
cd app
python3 server.py
```

The API listens on `http://127.0.0.1:5000` and stores data in `app/archive.db`. The database schema is initialized from `app/schema.sql` on first use.

## Dependencies

Install Python dependencies from `app/requirements.txt`:

```bash
pip install -r requirements.txt
```

Required packages:

- `Flask`
- `PyMuPDF`
- `llama-cpp-python`

## Model Configuration

When running `python3 server.py` directly, set the model variables yourself.

Embedding routes require:

```bash
export EMBEDDING_MODEL_PATH=/path/to/embedding-model.gguf
export EMBEDDING_MODEL_NAME=model-name
```

Worker and idea extraction routes require:

```bash
export GENERATION_MODEL_PATH=/path/to/generation-model.gguf
export GENERATION_MODEL_NAME=model-name
```

## Supported Ingest Files

The importer supports text, code, and PDF inputs. Supported extensions are defined in `ingest.py`; common examples include `.md`, `.txt`, `.py`, `.js`, `.jsx`, `.ts`, `.tsx`, `.html`, `.css`, and `.pdf`.

## Response Conventions

Most mutating routes return:

```json
{ "ok": true }
```

Errors usually return:

```json
{ "ok": false, "error": "message" }
```

Some read routes return plain arrays or objects without an `ok` field.

## Routes

### Health and Stats

| Method | Route | Description |
| --- | --- | --- |
| `GET` | `/stats` | Returns counts for files, documents, chunks, runs, embeddings, ideas, and graph edges. |

### Files, Documents, and Ingest

| Method | Route | Description |
| --- | --- | --- |
| `GET` | `/files` | Lists imported raw files with linked document metadata and chunk counts. |
| `DELETE` | `/files/<raw_file_id>` | Deletes a raw file record and its dependent records through SQLite cascades. |
| `GET` | `/documents/<document_id>` | Returns document text, metadata, first 20 chunks, and latest worker runs. |
| `GET` | `/browse?path=<path>` | Lists directories and supported files for the local file picker. Defaults to the user's home directory. |
| `POST` | `/ingest` | Imports a folder or file path into the archive. Body: `{ "folder_path": "/path/to/source" }`. |

### Search

| Method | Route | Description |
| --- | --- | --- |
| `GET` | `/search?q=<query>` | Keyword search across filenames, paths, document titles, document text, and chunks. |
| `GET` | `/semantic-search?q=<query>&limit=20` | Embedding similarity search across embedded chunks. Requires embedding model env vars. |

### Embeddings

| Method | Route | Description |
| --- | --- | --- |
| `POST` | `/embeddings/backfill` | Generates missing chunk embeddings. Optional body: `{ "limit": 50 }`. |

### Workers

| Method | Route | Description |
| --- | --- | --- |
| `GET` | `/workers/definitions` | Lists worker definitions. Optional query filters: `input_type`, `enabled=0|1`. |
| `POST` | `/workers/definitions` | Creates a worker definition. Required fields: `name`, `input_type`, `system_prompt`, `user_prompt_template`. |
| `PUT` | `/workers/definitions/<definition_id>` | Updates worker fields including `name`, `description`, prompts, model fields, and `enabled`. |
| `GET` | `/workers/runs?document_id=<id>` | Lists worker runs for one document. |
| `POST` | `/workers/run` | Runs a worker definition. Body: `{ "worker_definition_id": 1, "input_type": "document", "input_id": 1 }`. |
| `POST` | `/workers/summarize-document` | Runs the default summarizer for a document. Body: `{ "document_id": 1 }`. |

Worker runs currently support `input_type: "document"` only.

### Ideas

| Method | Route | Description |
| --- | --- | --- |
| `POST` | `/ideas/extract` | Starts idea extraction. Body: `{ "scope_type": "document", "scope_id": 1 }` or `{ "scope_type": "all_unprocessed" }`. |
| `GET` | `/ideas/extraction-runs` | Lists the latest 20 idea extraction runs. |
| `POST` | `/ideas/extraction-runs/<run_id>/cancel` | Requests cancellation for a running idea extraction job. |
| `GET` | `/ideas` | Lists ideas. Optional filters: `idea_type`, `status`, `document_id`. |
| `GET` | `/ideas/<idea_id>` | Returns idea detail plus source chunks. |

Only one idea extraction job can run at a time. Jobs run in a background thread.

### Graph

| Method | Route | Description |
| --- | --- | --- |
| `GET` | `/graph/edges` | Lists graph edges. Optional filters: `source_type`, `source_id`, `target_type`, `target_id`, `edge_type`. |
| `POST` | `/graph/edges` | Creates an edge between graph nodes. |
| `PUT` | `/graph/edges/<edge_id>` | Updates `edge_type`, `note`, or `confidence`. |
| `DELETE` | `/graph/edges/<edge_id>` | Deletes a graph edge. |
| `GET` | `/graph/ideas/<idea_id>` | Returns an idea with incoming and outgoing idea graph links. |

Graph edges currently validate idea nodes. Supported `edge_type` values are:

- `supports`
- `contradicts`
- `develops`
- `echoes`
- `applies_to`
- `emerged_from`
- `refines`
- `reframes`
- `depends_on`
- `example_of`
- `related_to`

Example create body:

```json
{
  "source_type": "idea",
  "source_id": 1,
  "target_type": "idea",
  "target_id": 2,
  "edge_type": "related_to",
  "note": "Optional note",
  "confidence": 1
}
```
