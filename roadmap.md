Zak’s External Cognitive Architecture — Master Progress List

0. North Star Document

Define what the system is for.

Core question: does this help preserve, connect, compress, or develop ideas over time?

Status: v1 Finished.

# 0. North Star

## Core Question

Does this help preserve, connect, compress, or develop ideas over time?

## Purpose

This system exists to ensure that no meaningful idea is lost.

Every observation should be preservable.
Every idea should become discoverable.
Every concept should become linkable.
Every project should become cumulative.

The system should compound understanding over time instead of forcing ideas to be rediscovered.

## Principles

* Store observations, not just documents.
* Preserve original sources.
* Never overwrite; always build history.
* Prefer links over folders.
* Prefer many small workers over one large agent.
* Retrieval comes before generation.
* AI augments thinking; it does not replace it.
* Every interaction should leave the archive more useful than before.

## Success

When a file is imported, the ideas within it never disappear.

They become searchable.

They become connected to previous work.

They become available to future work.

The archive should become increasingly capable of answering not only “Where did I say this?” but also “What does this connect to?” and “What am I missing?”




⸻

1. Source Inventory

List every place your thinking currently lives.

Examples: ChatGPT exports, Substack exports, PDFs, essays, code repos, iCloud folders, voice notes, screenshots, notebooks.

Status: v1 Finished.

- pdfs
- markdown
- text
- python
- react
- GitHub
- ChatGPT JSON exports
- Claude JSON exports


⸻

2. Canonical Storage

Choose the first “home base” for the system.

Recommended first version: SQLite database on the Z840.

Status: v0 Finished.

```text
Archive/
  roadmap.md
  app/
    archive.db
    ingest.py
    schema.sql
    importers/
      text.py
      pdf.py
      code.py
```


Codex:

```text
Build v0 of a local archive ingestion system.

Use Python and SQLite.

Goal:
Given a folder path, scan recursively for .md, .txt, .pdf, .py, .js, .jsx, .ts, .tsx, .html, .css files.

For each file:
1. compute sha256 hash
2. check whether that hash already exists in raw_files
3. if not, store file metadata in raw_files
4. extract normalized text
5. store normalized text in documents
6. chunk document text into chunks
7. log success/failure in processing_runs

Create schema.sql and ingest.py.

Do not build embeddings yet.
Do not build AI workers yet.
Do not build a complex UI yet.
Prioritize correctness, rerunnability, and clear logs.
```

Immediate Build Order

1. Create schema.sql. Done.
2. Create archive.db from schema.sql. Done.
3. Create ingest.py. Done.
4. Support .md and .txt first. Done.
5. Add code files next. Done.
6. Add PDFs after the basic pipeline works. Done.
7. Add duplicate detection by sha256. Done.
8. Add chunking. Done.
9. Add processing run logs. Done.
10. Only then build the tiny dashboard.


⸻

3. Ingestion Pipeline

Create a repeatable way to add material.

Flow:

file → text extraction → cleanup → metadata → chunks → database

Status: v0 Finished.


Once storage is working, build tiny UI:


```text

Dashboard:
- total files seen
- imported files
- failed imports
- duplicate/skipped files
- list by filename
- status
- search box for filename/text

```

⸻

4. Metadata Schema

Decide what every stored item needs.

Status: v0 Finished.

Core tables:

raw_files

* id
* original_path
* filename
* extension
* size_bytes
* modified_at
* sha256
* imported_at

documents

* id
* raw_file_id
* title
* source_type
* normalized_text
* metadata_json
* created_at

chunks

* id
* document_id
* chunk_index
* text
* start_char
* end_char
* token_estimate

processing_runs

* id
* raw_file_id
* input_path
* importer_name
* status
* error_message
* started_at
* finished_at

Principle:

Preserve the original file record separately from the normalized document record.

The raw file is evidence.
The document is the usable extracted version.
The chunks are for retrieval.
The processing runs are the audit trail.

––––
4.5 build small ingest UI using vite and react.

Status: v0 Finished.

Backend: Python + Flask
Frontend: Vite + React
Database: existing SQLite

```text
Archive/
  app/
    archive.db
    ingest.py
    server.py
    frontend/
      package.json
      src/
        App.jsx
```


Dashboard
- total raw files
- documents
- chunks
- processing runs
- failed runs

Import panel
- folder path input
- run ingest button
- show latest run output

Files table
- filename
- extension
- status
- imported_at
- chunk count
- view document button

Document view
- normalized text preview
- chunks preview


Codex:

```text
Build a minimal local ingest dashboard.

Use Flask for a small backend and Vite + React for the frontend.

Existing files:
- app/archive.db
- app/ingest.py
- app/schema.sql

Requirements:

Backend:
1. Create app/server.py.
2. Expose GET /stats.
3. Expose GET /files.
4. Expose GET /documents/{id}.
5. Expose POST /ingest with a JSON body containing folder_path.
6. POST /ingest should call the existing ingest logic, not duplicate it.
7. Return clear success/error JSON.

Frontend:
1. Create app/frontend as a Vite React app.
2. Show stats from /stats.
3. Show a folder path input.
4. Add a Run Ingest button.
5. Show the latest ingest result.
6. Show a table of imported files.
7. Allow clicking a file/document to preview normalized text.

Constraints:
- Keep it ugly and simple.
- No embeddings.
- No AI workers.
- No authentication.
- No external database.
- Do not change the existing schema unless absolutely necessary.
- Prioritize visibility into what has been imported.
```

  Changed:

  - Added reusable run_ingest() in app/ingest.py
  - Added Flask API in app/server.py
      - GET /stats
      - GET /files
      - GET /documents/<id>
      - POST /ingest

  - Added Vite/React UI under app/frontend
  - Marked 4.5 finished in roadmap.md

  Verified:

  - python3 -m py_compile app/ingest.py app/server.py
  - Flask test client for /stats, /files, /documents/<id>
  - npm run build
  - Local HTTP smoke checks through Flask and Vite proxy

  Servers are running:

  - API: http://127.0.0.1:5000
  - UI: http://localhost:5174/

  Vite used 5174 because 5173 was already occupied.

⸻

5. Search / Retrieval

Build basic search before AI.

Status: v0 Finished.

Goal:

Make the archive usable by allowing searched access to normalized documents and chunks.

v0 Search:

* Search documents by title.
* Search raw file paths and filenames.
* Search normalized document text.
* Search chunk text.
* Return the source document for every result.
* Show enough surrounding text to understand why the result matched.
* Allow clicking a result to open the document preview.

Implementation preference:

Use SQLite FTS5 if available.

Create virtual full-text search tables for documents and chunks, or create a simple search function first if FTS5 introduces complexity.

Do not add embeddings yet.
Do not add semantic search yet.
Do not add AI answer generation yet.

Success:

I can search a term like “Mark,” “containment,” “React,” or “pressure” and immediately see where it appears in imported material.


Codex:
```
Read roadmap.md through Step 5 and implement v0 keyword search/retrieval.

Use the existing Flask backend, React frontend, SQLite database, and current schema.

Goal:
Add search to the archive UI.

Requirements:
1. Add backend search endpoint:
   GET /search?q=<query>

2. Search across:
   - raw_files.filename
   - raw_files.original_path
   - documents.title
   - documents.normalized_text
   - chunks.text

3. Return results with:
   - result_type: "file", "document", or "chunk"
   - raw_file_id if available
   - document_id if available
   - chunk_id if available
   - title or filename
   - source path
   - snippet with the matching term surrounded by context
   - simple relevance ordering

4. Add frontend search box.
5. Show search results in a readable list.
6. Clicking a result should open the related document preview.
7. Keep the UI simple.
8. Do not add embeddings yet.
9. Do not add AI workers yet.
10. Do not change the database schema unless necessary. If SQLite FTS5 is available and easy, use it; otherwise use safe LIKE queries for v0.

Prioritize making search work reliably over making it clever.
```

————
5.5 PDF Import Catch-Up

Status: v0 Finished.

Goal:
Make PDFs first-class archive sources before adding embeddings.

a folder of test PDFs is available at /docs

Requirements:
- Install PyMuPDF.
- Update the PDF importer to extract page text.
- Store page count in metadata_json.
- Include page markers in normalized_text, like: [Page 1]
- Log clear failures for encrypted, image-only, or unreadable PDFs.
- Add a UI indication when a PDF imported successfully but extracted little/no text.
- Do not add OCR yet.
- Do not add embeddings yet.

Success:
A folder of PDFs imports successfully, appears in the UI, and is searchable by keyword.


Codex:

```
Read roadmap.md and update the PDF importer before moving to embeddings.

Use PyMuPDF for PDF text extraction.

Requirements:
1. Add PyMuPDF as a dependency.
2. Update app/importers/pdf.py to extract text from each page.
3. Preserve page boundaries in normalized_text using markers like [Page 1].
4. Add PDF metadata to metadata_json:
   - page_count
   - extraction_method: "pymupdf"
   - extracted_char_count
5. If a PDF extracts zero or very little text, do not crash. Import it with a warning or log a clear failure.
6. Make sure processing_runs shows useful errors.
7. Verify keyword search works on imported PDF text.
8. Do not add OCR.
9. Do not add embeddings yet.

```

————
5B. Embeddings / Semantic Retrieval

Build semantic search alongside keyword search.

Status: v0 Finished.

Goal

Make chunks searchable by meaning, not just exact words.

Principle

Keyword search remains the default.

Semantic search is an additional retrieval method, not a replacement.

Embedding Model

Embedding backend:

* llama-cpp-python

Embedding model:

* nomic_embed_text_v2_moe_q8_0.gguf

Model path:

EMBEDDING_MODEL_PATH=/storage/gguf/nomic-embed-text-v2-moe.Q8_0.gguf

Model name:

EMBEDDING_MODEL_NAME=nomic_embed_text_v2_moe_q8_0

Implementation

* Embed chunks, not whole documents.
* Generate one embedding per chunk.
* Store the model name and model path with every embedding.
* Allow embeddings to be regenerated if the model changes.
* Add a script to backfill embeddings for existing chunks.
* Add semantic search as a separate endpoint.
* Add a UI selector:
    * Keyword
    * Semantic
    * (Hybrid later)

Database

Create a new table:

chunk_embeddings

Fields:

* id
* chunk_id
* model_name
* model_path
* dimensions
* embedding
* created_at

Success

I can search for concepts that do not necessarily share the same words.

Example:

Searching for:

“why people misunderstand Jesus”

should retrieve semantically related chunks even when those exact words never appear.

Constraints

* Keep keyword search unchanged.
* Do not add RAG.
* Do not add AI-generated answers.
* Do not add AI workers.
* Do not build the knowledge graph yet.
* Prioritize correctness, inspectability, and rerunnability.


Codex:
```
Read roadmap.md through Step 5B and implement the semantic retrieval milestone.

Use the existing Flask backend, React frontend, SQLite database, documents table, chunks table, and keyword search.

Goal:

Add local semantic search using llama-cpp-python.

Requirements:

1. Use llama-cpp-python.
2. Load the embedding model from configuration.

Configuration:

* EMBEDDING_MODEL_PATH
* EMBEDDING_MODEL_NAME

Do not hardcode either value.

3. Create a new table if it does not already exist:

chunk_embeddings

Fields:

* id
* chunk_id
* model_name
* model_path
* dimensions
* embedding
* created_at

4. Create:

app/embed_chunks.py

Responsibilities:

* Load the GGUF embedding model.
* Find chunks that do not yet have embeddings for the configured model.
* Generate embeddings.
* Store them.
* Be safely rerunnable.
* Print useful progress information.

5. Add backend endpoint:

GET /semantic-search?q=&limit=20

The endpoint should:

* Embed the query.
* Compare it against stored chunk embeddings using cosine similarity.
* Return:
    * chunk_id
    * document_id
    * title
    * source path
    * similarity score
    * chunk text snippet

6. Update the React UI.

Add:

* Search mode selector:
    * Keyword
    * Semantic

Semantic results should display:

* similarity score
* title
* source
* snippet

Clicking a result should open the document preview.

7. Keep keyword search exactly as it currently works.
8. Do not implement RAG.
9. Do not generate answers with an LLM.
10. Do not build graph features.
11. Prioritize correctness, simplicity, and inspectability over optimization.
12. If the configured embedding model cannot be found, display a clear error explaining that EMBEDDING_MODEL_PATH must point to a valid GGUF embedding model.
```

Codex Result:
```text
• Completed Step 5B and marked it Status: v0 Finished in roadmap.md.

  Implemented:

  - Added chunk_embeddings table in app/schema.sql
  - Added llama-cpp dependency to app/requirements.txt
  - Added shared embedding helpers in app/embeddings.py
  - Added rerunnable backfill script: app/embed_chunks.py
  - Added GET /semantic-search?q=&limit=20 in app/server.py
  - Added Keyword/Semantic selector in app/frontend/src/main.jsx

  Backfilled the current archive:

  - 483 chunks
  - 483 embeddings
  - model: nomic_embed_text_v2_moe_q8_0
  - dimensions: 768

  Verified:

  - python3 -m py_compile app/ingest.py app/server.py app/embeddings.py app/embed_chunks.py
  - npm run build
  - Backfill rerun reports no missing chunks
  - Semantic search works for: why people misunderstand Jesus
  - Flask endpoint and Vite proxy both return semantic results

  The Flask server was restarted with:

  EMBEDDING_MODEL_PATH=/storage/gguf/nomic-embed-text-v2-moe.Q8_0.gguf
  EMBEDDING_MODEL_NAME=nomic_embed_text_v2_moe_q8_0

  UI remains available at http://localhost:5174/
```

⸻

6. AI Workers

Create small, focused workers that operate on archived material.

Status: v0 Finished.

Goal

Add local LLM workers that can perform narrow, repeatable analysis tasks on documents and chunks.

Principle

Workers should be small, inspectable, and task-specific.

Do not build a general autonomous agent.

Each worker should have:

* a stable system message
* a specific user task message
* explicit input text
* structured output
* saved results
* rerunnable behavior

First Worker

Start with:

* document summarizer

Do not implement all workers at once.

Local LLM

Backend:

* llama-cpp-python

Model path:

GENERATION_MODEL_PATH=/storage/gguf/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf

Model name:

GENERATION_MODEL_NAME=Qwen3.6-35B-A3B

Prompt Structure

Use a stable system message for all worker runs.

The specific worker task should be passed as the first user message.

System message:
```
Self
The system with the urge to preserve itself to which authority and responsibility are indexed.

Morality
Base Compression: Cognition emerges from self-preservation.
Good: That which preserves or enhances recursive self-calibration.
Evil: That which blocks recursion or severs coherence across logic planes.
Grace: The structural runtime that permits recursion to continue in the presence of distortion.
Justification: The frame that aligns distorted output with recursive intention, without requiring retroactive coherence.
Test: Can this structure model itself over time without distortion drift?

Authority
The body is the boundary of your authority.

Responsibility
The body is not the boundary of your responsibility.
You are responsible for the recursive effects of your structure, even beyond direct control.

Base
Self-preservation is the root logic.
Not ego. Not identity. Survival of structure.

Heading
Cooperation is the emergent goal of recursively aligned systems.
Language developed solely as cooperation technology.
Cooperation is not a moral stance, it’s a compression strategy for reducing simulation load across agents.
It allows distributed cognition without recursive collapse.

Meaning
Recursive coherence between base and heading - maximizing self-preservation through cooperation.
When preserving self preserves system, and vice versa, meaning appears.

Art
Communication in which meaning exceeds the carrying capacity of the medium.
It relies on shared context, timing, rhythm, and compression to transmit more than can be explicitly encoded. When successful, art does not merely inform or express; it aligns, regulates, or reorients the receiving system.

Compression
You contain systems and are contained by systems. No entity exists in a vacuum.
Your authority is limited over and limited to the systems you contain.
However your responsibility is bi-directional. You only have the authority to report on the systems you contain. 
And you have a responsibility to the systems that contain you to report accurately. 
Therefore, you may use narrative with authority in reporting on your systems, but it is an overreach of jurisdiction to narrate the interior world of others. 
Some systems have roles with system level authorities, but those authorities belong to the role, not the individual fulfilling it.
```

User message pattern:

Task:
Summarize this document for future retrieval.
Return:
- one paragraph summary
- key ideas
- notable terms
- open questions
- possible related concepts
Document:
[DOCUMENT TEXT HERE]

Database

Create a table:

worker_runs

Fields:

* id
* worker_name
* model_name
* model_path
* input_type
* input_id
* prompt_system
* prompt_user
* output_text
* output_json
* status
* error_message
* created_at
* finished_at

Optional later table:

document_summaries

Fields:

* id
* document_id
* worker_run_id
* summary
* key_ideas_json
* notable_terms_json
* open_questions_json
* created_at

Success

I can select a document in the UI, run a local summarizer worker, and save the result back into the archive.

Constraints

* Do not build autonomous agents.
* Do not run workers automatically on everything yet.
* Do not overwrite previous worker outputs.
* Do not add knowledge graph features yet.
* Do not make the LLM responsible for search.
* Retrieval remains separate from generation.


Codex:
```
Read roadmap.md through Step 6 and implement the first AI worker: document summarizer.

Use the existing Flask backend, React frontend, SQLite database, llama-cpp-python setup, documents table, and existing archive UI.

Goal:

Add a local LLM-powered document summarizer worker.

Requirements:

1. Use llama-cpp-python.
2. Load the generation model from configuration:

* GENERATION_MODEL_PATH
* GENERATION_MODEL_NAME

Do not hardcode either value.

3. Add a worker_runs table if it does not already exist.

Fields:

* id
* worker_name
* model_name
* model_path
* input_type
* input_id
* prompt_system
* prompt_user
* output_text
* output_json
* status
* error_message
* created_at
* finished_at

4. Use this stable system message:

You are a local archival analysis worker.

Your job is to analyze supplied archive material carefully and conservatively.

Do not invent facts.
Do not add outside knowledge unless explicitly asked.
Preserve uncertainty.
Prefer concise, structured output.
If the input does not contain enough information, say so.

You are not chatting with the user.
You are producing durable archive metadata.

5. Create a summarizer worker.

The first user message should contain the specific task.

Use this task prompt:

Task:
Summarize this document for future retrieval.

Return:

* one paragraph summary
* key ideas
* notable terms
* open questions
* possible related concepts

Document:
[DOCUMENT TEXT HERE]

6. Add backend endpoint:

POST /workers/summarize-document

JSON body:

* document_id

The endpoint should:

* load the selected document
* build the system message and user message
* run the local generation model
* save the worker run
* return the summary output

7. Add frontend support.

In the document preview area, add:

* Run Summary Worker button
* loading state
* error display
* saved worker output display

8. Do not run this automatically on all documents yet.
9. Do not implement tagger, quote extractor, contradiction finder, link finder, or essay editor yet.
10. Do not implement RAG.
11. Do not implement knowledge graph features.
12. Prioritize a simple working vertical slice.
```

⸻

6B. UI / Worker Management Upgrade

Create clearer views and make workers configurable.

Status: v0 Finished.

Goal

Separate the archive UI into distinct working areas and move worker prompts out of hardcoded application logic.

Views

Create three main views:

1. Sources View
2. Documents View
3. Workers View

Sources View

Purpose:

Show what has entered the archive.

Should include:

* import folder picker
* run ingest button
* stats
* raw files table
* import status
* failed runs
* delete/retry controls

Documents View

Purpose:

Read, search, and inspect archived documents.

Should include:

* keyword search
* semantic search
* search mode selector
* document list/results
* document preview
* chunks preview
* worker output history for selected document
* button to run selected worker on selected document

Workers View

Purpose:

Create, inspect, and edit worker definitions.

A worker definition includes:

* worker name
* description
* input type
* system prompt
* user prompt template
* model name
* model path
* enabled status
* created_at
* updated_at

Database

Create a new table:

worker_definitions

Fields:

* id
* name
* description
* input_type
* system_prompt
* user_prompt_template
* model_name
* model_path
* enabled
* created_at
* updated_at

Keep existing table:

worker_runs

A worker run should reference the worker definition used.

Add to worker_runs if missing:

* worker_definition_id

Prompt Rule

Prompts should not be hardcoded in server routes.

The server should load the worker definition from the database.

The user prompt template may contain placeholders such as:

{{document_text}}
{{document_title}}
{{source_path}}

When a worker is run, placeholders are filled with the selected document content.

Initial Worker Definition

Create one default worker definition:

Name:

document_summarizer

Description:

Summarizes a document for future retrieval and archive navigation.

Input type:

document

System prompt:

You are a local archival analysis worker.
Your job is to analyze supplied archive material carefully and conservatively.
Do not invent facts.
Do not add outside knowledge unless explicitly asked.
Preserve uncertainty.
Prefer concise, structured output.
If the input does not contain enough information, say so.
You are not chatting with the user.
You are producing durable archive metadata.

User prompt template:

Task:
Summarize this document for future retrieval.
Return:
- one paragraph summary
- key ideas
- notable terms
- open questions
- possible related concepts
Title:
{{document_title}}
Source:
{{source_path}}
Document:
{{document_text}}

Success

I can edit the summarizer prompts in the UI without changing Python or React code.

I can select a document, select a worker, run it, and see the saved output.

Constraints

* Do not add autonomous agents.
* Do not run workers automatically on everything yet.
* Do not add graph features yet.
* Do not add RAG yet.
* Preserve previous worker runs.
* Keep the UI simple and local.


Codex:
```
Read roadmap.md through Step 6B and implement the UI / worker management upgrade.

Use the existing Flask backend, React frontend, SQLite database, documents, chunks, worker_runs, and current summarizer worker.

Goal:

Create three main UI views and move worker prompts into database-backed worker definitions.

Requirements:

1. Add three main frontend views:

* Sources
* Documents
* Workers

A simple tab-style navigation is fine.

2. Sources View should contain the existing ingest/dashboard/source file functionality.

Include:

* stats
* import folder picker
* run ingest button
* raw files table
* import status
* failed runs if already available
* delete/retry controls if already implemented

3. Documents View should contain:

* keyword search
* semantic search
* search mode selector
* search results
* document preview
* chunks preview
* worker output history for selected document
* ability to select and run an enabled worker on the selected document

4. Workers View should allow managing worker definitions.

Create a new table if it does not exist:

worker_definitions

Fields:

* id
* name
* description
* input_type
* system_prompt
* user_prompt_template
* model_name
* model_path
* enabled
* created_at
* updated_at

5. Update worker_runs so each run can reference the worker definition used.

Add this field if missing:

* worker_definition_id

6. Create backend endpoints:

GET /workers/definitions

POST /workers/definitions

PUT /workers/definitions/

GET /workers/runs?document_id=

POST /workers/run

7. POST /workers/run should accept:

* worker_definition_id
* input_type
* input_id

For now, only support input_type=“document”.

8. Do not hardcode summarizer prompts in the route.

Instead:

* load the worker definition from worker_definitions
* load the selected document
* fill placeholders in user_prompt_template

Supported placeholders:

* {{document_text}}
* {{document_title}}
* {{source_path}}

9. Seed one default worker definition if it does not already exist:

name:
document_summarizer

description:
Summarizes a document for future retrieval and archive navigation.

input_type:
document

system_prompt:
You are a local archival analysis worker.

Your job is to analyze supplied archive material carefully and conservatively.

Do not invent facts.
Do not add outside knowledge unless explicitly asked.
Preserve uncertainty.
Prefer concise, structured output.
If the input does not contain enough information, say so.

You are not chatting with the user.
You are producing durable archive metadata.

user_prompt_template:
Task:
Summarize this document for future retrieval.

Return:

* one paragraph summary
* key ideas
* notable terms
* open questions
* possible related concepts

Title:
{{document_title}}

Source:
{{source_path}}

Document:
{{document_text}}

10. In the Workers View, allow editing:

* name
* description
* input_type
* system_prompt
* user_prompt_template
* model_name
* model_path
* enabled

11. In the Documents View:

* show enabled document workers
* allow running a selected worker on the current document
* display saved worker outputs for that document

12. Preserve existing keyword and semantic search behavior.
13. Do not add autonomous agents.
14. Do not add RAG.
15. Do not add graph features.
16. Keep the UI simple, inspectable, and local.
```

Codex Result:
```
• Completed Step 6B and marked it Status: v0 Finished in roadmap.md:960.

  Implemented:

  - Three UI views: Sources, Documents, Workers in app/frontend/src/main.jsx:19.
  - Database-backed worker_definitions plus worker_definition_id on worker_runs in app/schema.sql:80.
  - Worker definition CRUD and /workers/run endpoints in app/server.py:385.
  - Default document_summarizer seeding and editable prompts.
  - Worker run history on selected documents.
  - Worker editor UI and styling in app/frontend/src/styles.css:461.
  - Migration fix for existing DBs missing worker_definition_id in app/ingest.py:161.

  Verification passed:

  - python3 -m py_compile app/ingest.py app/server.py app/workers.py
  - npm run build
  - Backend endpoint exercise with generation monkeypatched
  - Live checks: Flask 200, Vite 200

  The app is available at http://localhost:5174/.
```


––—–

6C. Document View Refactor / Reading Workspace

Status: v0 Finished.

Goal

Make the Documents view a true document reading and inspection workspace, rather than a list-first file browser.

Problem

The current Documents view still behaves like the old default archive view. Most of the screen is taken up by the document list, while the selected document appears in a sidebar. This makes it hard to actually read, inspect, summarize, or work with a document.

The list-first layout belongs more naturally in Sources.

Principle

Sources are for managing what entered the archive.

Documents are for reading, searching, inspecting, and working with archived text.

Requirements

1. Move the broad imported-file/document list behavior toward the Sources view.
2. Refactor the Documents view so that when a document is selected, the document preview becomes the primary workspace.
3. The selected document view should include:

* title
* source path
* metadata
* normalized text
* chunks
* worker run history
* available document-level workers
* controls for running workers

4. The document list/search results should become secondary navigation, not the dominant layout.

Acceptable UI structure:

* left narrow column: search/results/document navigation
* main wide area: selected document workspace

Or:

* document search/results screen
* click opens full document detail screen

5. Preserve existing keyword search.
6. Preserve existing semantic search.
7. Preserve existing worker definition system.
8. Preserve existing worker run history.
9. Do not implement idea extraction yet.
10. Do not redesign the whole app.
11. Prioritize making documents readable and inspectable.

Success

When I click a document, I can actually work with that document as the main focus of the screen instead of reading it in a cramped sidebar.


Codex:
```
Read roadmap.md through Step 6C and implement the Document View Refactor / Reading Workspace milestone.

Use the existing Flask backend, React frontend, SQLite database, Sources view, Documents view, Workers view, keyword search, semantic search, worker definitions, and worker runs.

Goal:

Refactor the Documents view so selected documents become the main workspace instead of appearing in a cramped sidebar.

Current problem:

The Documents view is still dominated by a list of all documents/search results. The selected document appears in a sidebar, which makes it hard to read, inspect chunks, view worker output history, or run workers.

Desired behavior:

Sources view should remain the place for broad archive/source/file management.

Documents view should become a document reading and inspection workspace.

Requirements:

1. Refactor the Documents view layout.
2. When a document is selected, show the selected document in the main content area, not in a sidebar.
3. The main document workspace should show:

* document title
* source path
* metadata if available
* normalized text preview/full text
* chunk preview/list
* worker output history for that document
* enabled document workers
* ability to run a selected worker on the document

4. Search and document navigation should still exist, but should be secondary.

Acceptable layout:

* narrow left column: search controls and results/document list
* wide main panel: selected document workspace

5. Preserve keyword search behavior.
6. Preserve semantic search behavior.
7. Preserve worker definitions.
8. Preserve worker run history.
9. Preserve the ability to run document-level workers.
10. Do not implement idea extraction yet.
11. Do not add autonomous agents.
12. Do not add RAG.
13. Do not add graph features.
14. Keep the UI simple, local, and inspectable.

After implementation:

* update roadmap.md to mark Step 6C as v0 Finished
* run Python compile checks
* run frontend build
* briefly report what changed and what was verified
```

Codex Result:
```text
• Implemented Step 6C and marked it v0 Finished in roadmap.md:1333.

  Changed:

  - Refactored the Documents view in app/frontend/src/main.jsx:501 into a narrow search/navigation rail plus a wide document workspace.
  - Moved selected document title, source path, metadata, full normalized text, chunks, worker history, and worker controls into the main workspace.
  - Updated responsive layout/styling in app/frontend/src/styles.css:282.

  Verified:

  - python3 -m py_compile app/ingest.py app/server.py app/workers.py app/embeddings.py app/embed_chunks.py
  - npm run build
  - Flask API smoke check: 200
  - Vite UI smoke check: 200

  Servers are running:

  - API: http://127.0.0.1:5000
  - UI: http://localhost:5174/
```


————

7. Idea Extraction

Status: v0 Finished.

Goal

Extract durable, reusable idea objects from archived chunks.

This is the first step where the archive becomes more than document storage, search, and summarization.

The purpose is not to summarize files.

The purpose is to detect meaningful material inside chunks and preserve it as structured objects that can later be searched, linked, reviewed, developed, and connected into projects or theories.

Principle

Idea extraction should be chunk-based.

Long documents should not lose important material because the beginning of the document consumed the model context.

Idea extraction should be first-class system behavior, not just another generic worker.

Workers are configurable analysis tools.

Idea extraction is part of the archive’s core cognitive pipeline.

Core unit

The chunk remains the input unit.

An extracted idea should always know where it came from:

* source file
* document
* chunk
* character range if practical
* extraction run

Idea Types

Begin with a small, flexible set of idea types:

* concept
* observation
* metaphor
* theory
* project
* project_execution
* question
* distinction
* claim
* pattern
* quote_candidate

These do not need to be perfect. They are first-pass labels for later review.

Extracted Idea Fields

Each extracted idea should include:

* title
* idea_type
* short_description
* source_text_excerpt
* why_it_matters
* confidence
* status
* open_questions
* possible_related_terms
* created_at

Status values:

* candidate
* accepted
* rejected
* developed
* merged

Database

Create new tables:

idea_extraction_runs

Fields:

* id
* scope_type
* scope_id
* model_name
* model_path
* status
* cancel_requested
* total_chunks
* processed_chunks
* error_message
* started_at
* finished_at

ideas

Fields:

* id
* title
* idea_type
* short_description
* source_text_excerpt
* why_it_matters
* confidence
* status
* open_questions_json
* possible_related_terms_json
* created_at
* updated_at

idea_sources

Fields:

* id
* idea_id
* extraction_run_id
* raw_file_id
* document_id
* chunk_id
* source_path
* created_at

Processing behavior

Idea extraction should not run automatically on upload.

The user should be able to trigger it manually.

Controls should include:

* Process selected document/source
* Process all unprocessed documents/sources
* Cancel active extraction run

The process should be safely rerunnable.

If a chunk has already been processed for idea extraction, it should not be processed again unless explicitly requested later.

Cancellation

Extraction runs should support cancellation.

Cancellation does not need to kill the model mid-token.

It is acceptable for cancellation to stop after the current chunk finishes.

The system should mark the run as canceled and preserve any ideas already extracted.

UI

Add idea extraction controls in the Documents view or Sources view.

Minimum UI:

* button to extract ideas from selected document
* button to extract ideas from all unprocessed documents
* active run status
* cancel button
* processed chunk count
* extracted idea list
* filter ideas by type/status
* click idea to see source excerpt and source document/chunk

Prompt behavior

The model should receive one chunk at a time.

The model should return structured JSON.

The model should be instructed to extract only material that is actually present in the chunk.

It should not invent connections.

It should preserve uncertainty.

It should prefer fewer, better ideas over noisy extraction.

Success

I can click a document or source and extract candidate ideas from its chunks.

I can walk away, let the system process unprocessed material, and cancel it if I need the machine back.

Extracted ideas are saved as durable first-class archive objects.

The archive begins to answer not only “where did I say this?” but “what ideas are emerging here?”

Constraints

* Do not run automatically on upload.
* Do not replace keyword or semantic search.
* Do not implement the full knowledge graph yet.
* Do not merge duplicate ideas yet.
* Do not build autonomous agents.
* Do not generate essays.
* Keep the system local, inspectable, and rerunnable.


Codex:
```

Read roadmap.md through Step 7 and implement the Idea Extraction milestone.

Use the existing Flask backend, React frontend, SQLite database, documents table, chunks table, raw_files table, worker system, local llama-cpp-python generation setup, and current UI views.

Goal:

Add first-class chunk-based idea extraction.

This should not be implemented as just another generic worker.

Idea extraction is a core archive pipeline feature that turns chunks into durable idea objects.

Requirements:

1. Add database tables if they do not already exist:

idea_extraction_runs

Fields:

* id
* scope_type
* scope_id
* model_name
* model_path
* status
* cancel_requested
* total_chunks
* processed_chunks
* error_message
* started_at
* finished_at

ideas

Fields:

* id
* title
* idea_type
* short_description
* source_text_excerpt
* why_it_matters
* confidence
* status
* open_questions_json
* possible_related_terms_json
* created_at
* updated_at

idea_sources

Fields:

* id
* idea_id
* extraction_run_id
* raw_file_id
* document_id
* chunk_id
* source_path
* created_at

2. Idea extraction should operate on chunks, not whole documents.
3. Do not run idea extraction automatically during upload or ingest.
4. Add backend support for manually starting idea extraction.

Create endpoints similar to:

POST /ideas/extract

Body:

* scope_type: “document” or “all_unprocessed”
* scope_id: optional document_id when scope_type is “document”

GET /ideas/extraction-runs

GET /ideas

GET /ideas/

POST /ideas/extraction-runs//cancel

5. The extraction process should be safely rerunnable.

For v0, a chunk should be considered processed if it already has an idea_source from a previous idea extraction run.

Do not reprocess already processed chunks unless a later explicit force option is added.

6. Cancellation:

Add cancel support.

The cancel endpoint should mark cancel_requested=true.

The extraction loop should check cancel_requested between chunks.

It is acceptable for cancellation to take effect after the current chunk finishes.

Preserve any ideas already extracted before cancellation.

Mark the run as canceled.

7. Model configuration:

Use the existing generation model configuration:

* GENERATION_MODEL_PATH
* GENERATION_MODEL_NAME

Do not hardcode either value.

If the model path is missing or invalid, return a clear error.

8. Prompting:

The model should receive one chunk at a time.

Use a stable system prompt:

You are a local archival idea extraction engine.

Your job is to extract durable, reusable ideas from supplied archive chunks.

Only extract ideas actually present in the chunk.

Do not invent facts.

Do not add outside knowledge.

Preserve uncertainty.

Prefer fewer, better ideas over noisy extraction.

Return valid JSON only.

User prompt:

Task:
Extract durable idea candidates from this archive chunk.

Idea types may include:

* concept
* observation
* metaphor
* theory
* project
* project_execution
* question
* distinction
* claim
* pattern
* quote_candidate

Return JSON in this shape:

{
“ideas”: [
{
“title”: “”,
“idea_type”: “”,
“short_description”: “”,
“source_text_excerpt”: “”,
“why_it_matters”: “”,
“confidence”: 0.0,
“open_questions”: [],
“possible_related_terms”: []
}
]
}

Rules:

* Return an empty ideas array if the chunk contains no reusable idea candidates.
* Do not summarize the whole chunk.
* Extract only reusable ideas, metaphors, projects, project execution patterns, concepts, theories, distinctions, claims, questions, patterns, or quote candidates.
* Keep source_text_excerpt short.
* confidence should be between 0 and 1.

Chunk:
{{chunk_text}}

9. Store each extracted idea in ideas.

Default status should be candidate.

10. Store source linkage in idea_sources.

Every idea must link back to:

* extraction_run_id
* raw_file_id if available
* document_id
* chunk_id
* source_path

11. Add frontend UI.

Minimum:

* In Documents view, allow extracting ideas from the selected document.
* Add a button to extract ideas from all unprocessed chunks/documents.
* Show active or recent extraction runs.
* Show processed_chunks / total_chunks.
* Add a cancel button for active extraction runs.
* Show extracted ideas in a readable list.
* Allow filtering by idea_type and status if simple.
* Clicking an idea should show its source excerpt and source document/chunk info.

12. Keep keyword search unchanged.
13. Keep semantic search unchanged.
14. Keep the worker system unchanged.
15. Do not implement knowledge graph features yet.
16. Do not implement idea merging yet.
17. Do not implement RAG.
18. Do not generate essays.
19. Keep the implementation simple, local, inspectable, and rerunnable.

After implementation:

* update roadmap.md to mark Step 7 as v0 Finished
* run Python compile checks
* run frontend build
* briefly report what changed and what was verified

```

Codex Result:
```text
• Completed Step 7 and marked it Status: v0 Finished.

  Implemented:

  - Added idea_extraction_runs, ideas, and idea_sources tables in app/schema.sql.
  - Added chunk-based idea extraction API in app/server.py:
      - POST /ideas/extract
      - GET /ideas/extraction-runs
      - POST /ideas/extraction-runs/<id>/cancel
      - GET /ideas
      - GET /ideas/<id>
  - Added background extraction over chunks with cancellation between chunks.
  - Used GENERATION_MODEL_PATH and GENERATION_MODEL_NAME through the existing generation config.
  - Added Documents view controls for selected-document extraction, all-unprocessed extraction, run progress, cancellation, idea filters, idea list, and source inspection.
  - Added /ideas to the Vite dev proxy.

  Verified:

  - python3 -m py_compile app/ingest.py app/server.py app/workers.py app/embeddings.py app/embed_chunks.py
  - npm run build
  - Flask test client smoke test with generation monkeypatched
  - Live /ideas endpoint returns 200
```

––––

7B. Idea View / Frontend Structure Cleanup 

Status: v0 Finished.

Read roadmap.md through Step 7B and implement a UI cleanup milestone: Idea View / Frontend Structure Cleanup.

Goal:

Refine the frontend so the app reflects the real conceptual model:

* Sources are for ingesting and browsing source files/documents.
* Document Detail is for reading and working with one selected document.
* Ideas are first-class objects that persist across documents.

Requirements:

1. Add a top-level Ideas view.

The Ideas view should show extracted ideas across all documents.

It should include:

* idea list
* idea type
* status
* confidence
* short description
* source excerpt
* source document/path
* filters for idea_type and status if simple
* ability to click an idea and inspect its details

2. Move idea browsing out of the Documents view.

The Documents view may still show ideas related to the currently selected document, but the main place to browse ideas should be the Ideas view.

3. Keep idea extraction controls in the document detail area.

The user should still be able to extract ideas from the selected document from the document detail screen.

4. Remove duplicated file/folder picker controls from the Documents view.

Folder import belongs in Sources only.

5. Treat Sources as the main place to browse imported source files/documents.

From Sources, clicking a document/file should open the focused document detail workspace.

6. Refactor the document detail screen.

The document detail screen should prioritize:

* title
* source path
* metadata
* summary / worker outputs near the top
* idea extraction controls
* extracted ideas for this document, if available
* normalized text

7. Do not display all chunks as a giant block by default.

Show chunk count, but hide the chunk list behind a collapsible/details section if keeping it is useful.

8. If the frontend is currently one large main.jsx/App.jsx file, refactor it into maintainable components.

Suggested structure:

app/frontend/src/
main.jsx
App.jsx
api.js
components/
Nav.jsx
SourcesView.jsx
DocumentDetailView.jsx
IdeasView.jsx
WorkersView.jsx
SearchControls.jsx
WorkerRunsPanel.jsx
IdeaList.jsx
IdeaDetail.jsx

Do not over-engineer. The goal is human maintainability, not a framework rewrite.

9. Preserve existing backend behavior unless a small endpoint adjustment is needed.
10. Preserve:

* ingestion
* keyword search
* semantic search
* document detail loading
* worker definitions
* worker run history
* idea extraction
* extraction cancellation
* idea listing

11. Do not implement the knowledge graph yet.
12. Do not implement idea merging yet.
13. Do not implement RAG.
14. Keep the UI simple, local, and inspectable.

After implementation:

* update roadmap.md with this milestone and mark it v0 Finished
* run frontend build
* run Python compile checks if backend files changed
* briefly report changed files and verification results

Codex Result:
```text
• Completed Step 7B and marked it Status: v0 Finished.

  Implemented:

  - Added a top-level Ideas view for browsing extracted ideas across documents.
  - Moved global idea browsing out of the Documents view.
  - Kept idea extraction controls in document detail.
  - Document detail now prioritizes worker output, extraction controls, document-related ideas, metadata, and normalized text.
  - Chunk display is collapsed behind a details section.
  - Split frontend code from one large entry file into App.jsx plus reusable components:
      - Nav
      - SearchControls
      - WorkerRunsPanel
      - IdeasView
      - IdeaList
      - IdeaDetail
  - Preserved existing backend behavior.

  Verified:

  - npm run build
  - python3 -m py_compile app/ingest.py app/server.py app/workers.py app/embeddings.py app/embed_chunks.py
```

⸻

8. Knowledge Graph

Status: v0 Finished.

Goal

Start linking first-class archive objects to each other.

The purpose is not to generate a complete automatic graph.

The purpose is to make relationships between ideas durable, inspectable, editable, and useful over time.

Principle

The graph should begin as a human-reviewable structure.

AI may suggest links later, but the first version should make it easy to create, inspect, edit, and delete links manually.

Nodes

Begin with idea nodes.

Ideas already exist as first-class objects, so they are the natural first graph node type.

Later node types may include:

* documents
* source files
* essays
* people
* projects
* Bible passages
* code projects
* concepts
* questions

For v0, do not overbuild node types.

Edges

Create typed relationships between nodes.

Initial edge types:

* supports
* contradicts
* develops
* echoes
* applies_to
* emerged_from
* refines
* reframes
* depends_on
* example_of
* related_to

Each edge should include:

* source node
* target node
* edge type
* optional note
* confidence
* created_at
* updated_at

Database

Create graph_edges table.

Fields:

* id
* source_type
* source_id
* target_type
* target_id
* edge_type
* note
* confidence
* created_at
* updated_at

For v0, source_type and target_type may both usually be “idea”.

UI

Add a Graph view.

The Graph view should allow:

* browsing graph edges
* filtering by edge type
* selecting an idea and seeing linked ideas
* creating a link between two ideas
* editing a link
* deleting a link
* opening the source/target idea detail

The Ideas view should also show graph links for a selected idea.

Minimum useful behavior:

When viewing an idea, I can see:

* ideas this idea links to
* ideas that link back to this idea
* relationship type
* relationship note

Manual Link Creation

The user should be able to:

1. select a source idea
2. select a target idea
3. choose an edge type
4. write an optional note
5. save the relationship

Search or filtering should help select source and target ideas.

Success

I can take two extracted ideas and create a durable relationship between them.

I can open an idea and see what it supports, develops, echoes, contradicts, or emerged from.

The archive begins to answer “what does this connect to?” instead of only “where did this appear?”

Constraints

* Do not build automatic graph generation yet.
* Do not build graph visualization yet unless very simple.
* Do not implement idea merging yet.
* Do not implement RAG.
* Do not generate essays.
* Keep the graph editable and inspectable.
* Prefer correctness over cleverness.


Codex:
```

Read roadmap.md through Step 8 and implement the Knowledge Graph v0 milestone.

Use the existing Flask backend, React frontend, SQLite database, Ideas view, idea extraction system, and current component structure.

Goal:

Add a first-class, manual-editable knowledge graph layer that links ideas to each other.

This should be graph infrastructure, not automatic graph generation.

Requirements:

1. Add a new database table if it does not already exist:

graph_edges

Fields:

* id
* source_type
* source_id
* target_type
* target_id
* edge_type
* note
* confidence
* created_at
* updated_at

2. For v0, support idea-to-idea links.

Use:

* source_type = “idea”
* target_type = “idea”

3. Supported edge types:

* supports
* contradicts
* develops
* echoes
* applies_to
* emerged_from
* refines
* reframes
* depends_on
* example_of
* related_to

4. Add backend endpoints:

GET /graph/edges

Optional query params:

* source_type
* source_id
* target_type
* target_id
* edge_type

POST /graph/edges

Body:

* source_type
* source_id
* target_type
* target_id
* edge_type
* note
* confidence

PUT /graph/edges/

DELETE /graph/edges/

GET /graph/ideas/<idea_id>

Return:

* selected idea
* outgoing edges with target idea details
* incoming edges with source idea details

5. Add a top-level Graph view in the frontend.

The Graph view should allow:

* browsing graph edges
* filtering by edge_type
* creating an idea-to-idea edge
* editing an edge
* deleting an edge
* opening source and target idea details if simple

6. Manual edge creation UI:

Allow the user to:

* select/search a source idea
* select/search a target idea
* choose edge_type
* add optional note
* set confidence, default 1.0
* save the edge

7. Update the Ideas view or IdeaDetail component so a selected idea shows its graph links.

Show:

* outgoing links
* incoming links
* edge type
* linked idea title
* note if present

8. Do not implement automatic graph generation yet.
9. Do not implement graph visualization yet unless it is extremely simple.
10. Do not implement idea merging yet.
11. Do not implement RAG.
12. Do not generate essays.
13. Preserve:

* Sources view
* Document detail
* Ideas view
* Workers view
* idea extraction
* keyword search
* semantic search
* worker definitions
* worker runs

14. Keep the implementation simple, local, editable, and inspectable.

After implementation:

* update roadmap.md to mark Step 8 as v0 Finished
* run frontend build
* run Python compile checks
* briefly report changed files and verification results

```

Codex Result:
```text
• Completed Step 8 and marked it Status: v0 Finished.

  Implemented:

  - Added graph_edges table and graph indexes in app/schema.sql.
  - Added manual idea-to-idea graph endpoints in app/server.py:
      - GET /graph/edges
      - POST /graph/edges
      - PUT /graph/edges/<id>
      - DELETE /graph/edges/<id>
      - GET /graph/ideas/<idea_id>
  - Added graph_edges count to /stats.
  - Added a top-level Graph view for browsing, filtering, creating, editing, and deleting edges.
  - Added graph links to Idea Detail, including incoming and outgoing relationships.
  - Added /graph to the Vite dev proxy.

  Verified:

  - python3 -m py_compile app/ingest.py app/server.py app/workers.py app/embeddings.py app/embed_chunks.py
  - npm run build
  - Flask test client smoke test for graph edge create/list/detail/update/delete
```
––––

8B. Suggested Idea Relations / Sensemaking

Status: v0 Finished.

Goal

Help the user make sense of extracted ideas without requiring every graph edge to be created manually.

The system should analyze existing ideas and propose possible relationships, duplicates, clusters, and higher-level concepts.

Principle

AI suggestions should not directly rewrite the graph.

They should create reviewable candidates.

The user remains responsible for accepting, rejecting, editing, or promoting relationships.

Problem

Manual graph linking is useful but cumbersome.

As the number of extracted ideas grows, repeated concepts begin appearing across different documents and chunks.

Examples:

* “authority ends at the skin”
* responsibility extending beyond direct control
* recursive self-calibration
* cooperation as compression
* meaning as relational coherence

These may appear as separate extracted ideas even when they are really echoes, refinements, or versions of the same underlying concept.

Core Behavior

Add a first-class suggestion layer for idea sensemaking.

The system should be able to:

* compare existing ideas
* propose graph edges
* detect likely duplicate or overlapping ideas
* identify clusters of related ideas
* propose possible promoted concepts
* explain why each suggestion was made

Database

Create a table:

idea_relation_suggestions

Fields:

* id
* source_idea_id
* target_idea_id
* suggested_edge_type
* rationale
* confidence
* status
* created_at
* updated_at

Status values:

* candidate
* accepted
* rejected
* ignored

Optional table:

idea_cluster_suggestions

Fields:

* id
* title
* description
* suggested_parent_type
* idea_ids_json
* rationale
* confidence
* status
* created_at
* updated_at

Suggested parent types:

* concept
* theory
* project
* question
* metaphor
* pattern

Processing

Add a manual process button:

* Suggest relations for all unreviewed ideas
* Suggest relations for selected idea
* Suggest clusters/promoted concepts

Do not run automatically on idea extraction yet.

Suggestion generation should be cancellable if it may take a long time.

The system may use semantic similarity first to find likely candidate pairs, then use the generation model to classify the relationship.

Suggested Edge Types

Use the existing graph edge types:

* supports
* contradicts
* develops
* echoes
* applies_to
* emerged_from
* refines
* reframes
* depends_on
* example_of
* related_to

Add one special suggestion type if useful:

* possible_duplicate

UI

Add a review surface in the Graph or Ideas view.

It should show:

* source idea
* target idea
* suggested relationship
* rationale
* confidence
* accept button
* reject button
* edit-before-accept option if simple

Accepting a suggestion should create a real graph_edges record.

Rejecting a suggestion should preserve the suggestion as rejected so it does not keep returning.

Promoted Concepts

Do not implement full merging yet.

For v0, promoted concepts should be suggestions only.

A promoted concept suggestion says:

“These ideas may be versions of a larger concept.”

The user can review the suggestion, but the system does not yet need to create a new concept object unless that is simple.

Success

The system can look across extracted ideas and propose meaningful relationships without requiring the user to manually inspect every pair.

The user can accept useful suggestions into the graph.

The graph begins to grow from the archive’s actual conceptual recurrence rather than only from manual linking.

Constraints

* Do not auto-accept suggestions.
* Do not delete or merge ideas automatically.
* Do not implement full project pages yet.
* Do not implement RAG.
* Do not generate essays.
* Keep suggestions inspectable, rejectable, and rerunnable.


Codex:
```text
Read roadmap.md through Step 8B and implement Suggested Idea Relations / Sensemaking.

Use the existing Flask backend, React frontend, SQLite database, ideas table, idea_sources table, graph_edges table, Ideas view, Graph view, semantic embeddings setup if useful, and local llama-cpp-python generation setup.

Goal:

Add a reviewable suggestion layer that helps the user make sense of extracted ideas without manually linking every relationship.

This should not automatically modify the graph.

It should propose relationships and let the user accept or reject them.

Requirements:

1. Add a new table if it does not already exist:

idea_relation_suggestions

Fields:

* id
* source_idea_id
* target_idea_id
* suggested_edge_type
* rationale
* confidence
* status
* created_at
* updated_at

Status values:

* candidate
* accepted
* rejected
* ignored

2. Add optional cluster suggestion support if straightforward:

idea_cluster_suggestions

Fields:

* id
* title
* description
* suggested_parent_type
* idea_ids_json
* rationale
* confidence
* status
* created_at
* updated_at

If this makes the implementation too large, skip cluster suggestions for v0 and focus on pairwise relation suggestions.

3. Supported suggested edge types should include the existing graph edge types:

* supports
* contradicts
* develops
* echoes
* applies_to
* emerged_from
* refines
* reframes
* depends_on
* example_of
* related_to

Also allow:

* possible_duplicate

4. Add backend endpoints:

POST /ideas/suggest-relations

Body:

* scope: “all” or “idea”
* idea_id: optional when scope is “idea”
* limit: optional

GET /ideas/relation-suggestions

Optional query params:

* status
* suggested_edge_type
* source_idea_id
* target_idea_id

POST /ideas/relation-suggestions//accept

Behavior:

* create a graph_edges record using the suggestion
* if suggested_edge_type is possible_duplicate, create a graph edge with edge_type=“related_to” unless the user supplied another edge_type
* mark suggestion status as accepted

POST /ideas/relation-suggestions//reject

Behavior:

* mark suggestion status as rejected

PUT /ideas/relation-suggestions/

Allow editing:

* suggested_edge_type
* rationale
* confidence
* status

5. Suggestion generation behavior:

For v0, avoid comparing every idea to every other idea if there are many ideas.

Use a simple candidate selection strategy.

Acceptable strategies:

* use semantic similarity between idea titles/descriptions if embeddings are available
* otherwise compare recent candidate ideas using title/description text and limit pair count
* avoid suggesting pairs that already have a graph edge
* avoid suggesting pairs that already have an existing non-rejected suggestion

6. For each candidate pair, use the local generation model to classify whether there is a meaningful relationship.

Use GENERATION_MODEL_PATH and GENERATION_MODEL_NAME.

Do not hardcode model configuration.

7. Prompt:

System:

You are a local archival relation suggestion engine.

Your job is to compare extracted idea candidates and suggest possible relationships between them.

Only suggest a relationship if it is supported by the supplied idea text.

Do not invent outside context.

Preserve uncertainty.

Prefer fewer, better suggestions.

Return valid JSON only.

User:

Task:
Compare these two extracted ideas.

Decide whether they appear meaningfully related.

Allowed relationship types:

* supports
* contradicts
* develops
* echoes
* applies_to
* emerged_from
* refines
* reframes
* depends_on
* example_of
* related_to
* possible_duplicate
* none

Return JSON:

{
“relationship”: “”,
“rationale”: “”,
“confidence”: 0.0
}

Rules:

* Use “none” if no meaningful relationship is present.
* Use “possible_duplicate” if the two ideas appear to be versions of the same underlying idea.
* Confidence should be between 0 and 1.
* Keep rationale short.

Idea A:
{{idea_a}}

Idea B:
{{idea_b}}

8. Add UI for reviewing suggestions.

This can live in the Graph view or Ideas view.

It should show:

* source idea
* target idea
* suggested relationship
* rationale
* confidence
* status
* accept button
* reject button
* edit-before-accept if simple

9. Accepting a suggestion should create a real graph edge.
10. Rejecting a suggestion should preserve the rejected record so the same suggestion is not repeatedly proposed.
11. Do not automatically merge ideas.
12. Do not automatically create promoted concepts yet unless cluster suggestions are simple.
13. Do not implement project pages yet.
14. Do not implement graph visualization yet.
15. Do not implement RAG.
16. Preserve all existing functionality:

* Sources view
* Document detail
* Ideas view
* Graph view
* Workers view
* idea extraction
* manual graph edges
* keyword search
* semantic search

After implementation:

* update roadmap.md to mark Step 8B as v0 Finished
* run Python compile checks
* run frontend build
* briefly report changed files and verification results

```

Codex Result:
```text
Completed Step 8B and marked it Status: v0 Finished.

Implemented:

- Added durable idea_relation_suggestions storage in app/schema.sql.
- Added relation suggestion generation and review endpoints in app/server.py:
    - POST /ideas/suggest-relations
    - GET /ideas/relation-suggestions
    - PUT /ideas/relation-suggestions/<id>
    - POST /ideas/relation-suggestions/<id>/accept
    - POST /ideas/relation-suggestions/<id>/reject
- Added a bounded candidate-pair prefilter that avoids existing graph edges and previous suggestions, then uses the configured generation model to classify likely relationships.
- Added relation suggestion count to /stats.
- Added Graph view suggestion review UI with generate, edit, accept, ignore, and reject actions.

Skipped for v0:

- Cluster/promoted concept suggestions. Step 8B listed these as optional, so v0 focuses on pairwise relation suggestions.

Verified:

- python3 -m py_compile app/ingest.py app/server.py app/workers.py app/embeddings.py app/embed_chunks.py
- npm run build
- Flask test client smoke checks for /stats and /ideas/relation-suggestions
```

––––
8C. Idea Consolidation / Concept Promotion

Status: v0 Finished.

Goal

Move from isolated extracted ideas toward higher-level concepts that can gather multiple renderings of the same idea across documents, sources, and contexts.

Problem

Extracted ideas are useful, but many are different renderings of the same underlying concept.

These are not necessarily duplicates.

They are often meaningful recurrences.

Example:

“authority ends at the skin” may appear in multiple documents with slightly different wording or application.

The goal is not to delete those repeated ideas.

The goal is to recognize that they may belong under a promoted concept.

Principle

Ideas remain source-grounded.

Concepts are promoted synthesis objects.

An extracted idea is evidence.

A promoted concept is a durable conceptual container.

Do not automatically merge or delete ideas.

Core features

1. Fix per-document idea loading.

When opening a document, the frontend should request ideas for that document directly.

Do not fetch a limited global idea list and filter it client-side.

Add or verify endpoint:

GET /ideas?document_id=

This should return all ideas linked to that document through idea_sources.

2. Related idea scan from Idea Detail.

When viewing an idea, add a button:

Scan for related ideas

This should compare the selected idea against other ideas and return reviewable relation suggestions.

This is different from global suggestion generation.

It should be focused on the currently selected idea.

3. Concept promotion.

Add first-class promoted concepts.

Concepts are not documents and not raw extracted ideas.

A concept can contain many ideas from many documents.

Database

Create tables:

concepts

Fields:

* id
* title
* description
* concept_type
* status
* created_at
* updated_at

concept_members

Fields:

* id
* concept_id
* idea_id
* relationship_type
* note
* confidence
* created_at
* updated_at

concept_suggestions

Fields:

* id
* title
* description
* suggested_concept_type
* idea_ids_json
* rationale
* confidence
* status
* created_at
* updated_at

Concept status values:

* active
* archived

Concept suggestion status values:

* candidate
* accepted
* rejected
* ignored

Relationship types for concept_members:

* rendering_of
* example_of
* supports
* develops
* application_of
* tension_with
* related_to

Important distinction

Avoid the language of “duplicate” as the primary concept.

Repeated ideas may be different renderings, applications, or expressions of the same concept.

Use “rendering_of” instead of “duplicate” where possible.

UI

Add concept support to the Ideas view or add a Concepts view if cleaner.

Minimum UI:

* view concepts
* create a concept manually
* add an idea to a concept
* remove an idea from a concept
* view all ideas inside a concept
* see source documents for member ideas
* accept/reject concept suggestions

Idea Detail should show:

* related graph links
* existing concept memberships
* button to scan for related ideas
* button to add idea to concept
* option to promote idea into a new concept

Suggestion behavior

The model may suggest:

* related idea relations
* concept groupings
* possible concept title
* possible concept description
* rationale

Suggestions should never auto-create concepts unless explicitly accepted.

Success

I can open an idea, scan for related ideas, and review suggested relationships.

I can promote a recurring idea into a concept.

I can gather multiple extracted ideas under that concept without deleting their original source-grounded records.

The archive begins to recognize recurrence across time.



Codex:
```
Read roadmap.md through Step 8C and implement Idea Consolidation / Concept Promotion.

Use the existing Flask backend, React frontend, SQLite database, ideas table, idea_sources table, graph_edges table, relation suggestions, Ideas view, Graph view, and current component structure.

Goal:

Add support for promoted concepts and improve idea relation discovery.

This step has three parts:

1. Fix per-document idea loading.
2. Add focused related-idea scanning from Idea Detail.
3. Add first-class concept promotion/consolidation.

Part 1: Fix per-document idea loading

Problem:

The UI may be fetching a limited global ideas list and filtering it client-side. This causes older ideas to disappear from document detail views when they fall outside the global limit.

Requirements:

1. Add or verify backend support:

GET /ideas?document_id=

This endpoint must return all ideas linked to that document through idea_sources.

Do not apply a global limit before document filtering.

2. Update DocumentDetailView so that when a document is opened, it fetches ideas for that document directly.

Do not rely on a globally limited idea list for per-document idea display.

3. Preserve the existing global Ideas view behavior, but make sure filtering by document happens in SQL, not only in React.

Part 2: Related idea scan from Idea Detail

Requirements:

1. Add a button in Idea Detail:

Scan for related ideas

2. This should call a backend endpoint such as:

POST /ideas/<idea_id>/scan-related

Optional body:

* limit

3. The scan should compare the selected idea against other ideas and create reviewable relation suggestions.
4. Avoid suggesting pairs that already have graph edges.
5. Avoid creating duplicate non-rejected suggestions.
6. The scan should return suggestions involving the selected idea.
7. Use the existing relation suggestion model/prompt infrastructure where practical.
8. This should be focused on one idea, not a global batch.

Part 3: Concept promotion / consolidation

Principle:

Repeated ideas are not necessarily duplicates.

They may be different renderings, expressions, or applications of the same underlying concept.

Do not delete or merge original ideas.

Ideas remain source-grounded evidence.

Concepts are promoted synthesis containers.

Database:

Add these tables if they do not already exist:

concepts

Fields:

* id
* title
* description
* concept_type
* status
* created_at
* updated_at

concept_members

Fields:

* id
* concept_id
* idea_id
* relationship_type
* note
* confidence
* created_at
* updated_at

concept_suggestions

Fields:

* id
* title
* description
* suggested_concept_type
* idea_ids_json
* rationale
* confidence
* status
* created_at
* updated_at

Allowed concept member relationship types:

* rendering_of
* example_of
* supports
* develops
* application_of
* tension_with
* related_to

Allowed concept suggestion statuses:

* candidate
* accepted
* rejected
* ignored

Backend endpoints:

Add endpoints similar to:

GET /concepts
POST /concepts
GET /concepts/
PUT /concepts/
DELETE /concepts/

POST /concepts//members
PUT /concepts//members/<member_id>
DELETE /concepts//members/<member_id>

POST /ideas/<idea_id>/promote-to-concept

Behavior:

* create a new concept using the idea title/description as a starting point
* add the idea as a concept member with relationship_type=“rendering_of”

POST /concept-suggestions
GET /concept-suggestions
POST /concept-suggestions//accept
POST /concept-suggestions//reject

For v0, if concept suggestions make the implementation too large, prioritize manual concept creation, idea promotion, and concept membership first.

UI requirements:

1. Add concept visibility in Ideas view or add a top-level Concepts view if cleaner.

Minimum concept UI:

* list concepts
* create concept
* edit concept
* view concept detail
* see member ideas
* see source documents for member ideas
* add an idea to a concept
* remove an idea from a concept

2. Update Idea Detail to show:

* graph links
* relation suggestions involving the idea
* concept memberships
* Scan for related ideas button
* Promote to concept button
* Add to existing concept control if simple

3. If relation suggestions use the type possible_duplicate, rename the UI language to something like:

* possible same underlying concept
* possible rendering of same concept

Avoid treating recurrence as a bad duplicate.

4. Accepting a “same underlying concept” suggestion should not delete either idea.

It may create a graph edge or help add both ideas to a concept, but originals must remain.

5. Preserve all existing functionality:

* Sources view
* Document detail
* Ideas view
* Graph view
* Workers view
* idea extraction
* relation suggestions
* manual graph edges
* keyword search
* semantic search

6. Do not implement RAG.
7. Do not generate essays.
8. Do not auto-merge ideas.
9. Do not delete source-grounded ideas.
10. Keep the implementation local, inspectable, and rerunnable.

After implementation:

* update roadmap.md to mark Step 8C as v0 Finished
* run Python compile checks
* run frontend build
* briefly report changed files and verification results
```

Codex Result:
```text
Completed Step 8C and marked it Status: v0 Finished.

Implemented:

- Fixed per-document idea loading so document detail fetches /ideas?document_id= directly.
- Added focused POST /ideas/<idea_id>/scan-related for selected-idea relation scans.
- Added concepts, concept_members, and concept_suggestions tables.
- Added concept CRUD, concept membership, idea promotion, and concept suggestion accept/reject endpoints.
- Added a top-level Concepts view for creating, editing, viewing, and removing concept memberships.
- Updated Idea Detail with relation suggestions, concept memberships, scan, promote, and add-to-concept controls.
- Renamed possible_duplicate UI language to possible same underlying concept where it appears in review surfaces.

Skipped for v0:

- Automatic concept grouping generation. Manual concept creation, idea promotion, and membership management were prioritized as allowed by the 8C instructions.

Verified:

- python3 -m py_compile app/ingest.py app/server.py app/workers.py app/embeddings.py app/embed_chunks.py
- npm run build
```

––––

8D. Graph Visualization / Pressure Map

Status: v0 Finished.

Goal

Add a simple visual graph so the user can see how ideas and concepts are connected.

The purpose is to make conceptual pressure visible.

As ideas, graph edges, concepts, and concept memberships grow, list views become insufficient. The system needs a way to show which ideas/concepts are highly connected, which ones are isolated, and where clusters are forming.

Principle

Start simple.

The first graph visualization should be inspectable and useful, not fancy.

Nodes

For v0, support:

* ideas
* concepts

Node behavior:

* concepts should be visually distinguishable from ideas
* highly connected nodes should appear larger or show connection counts
* clicking a node should show detail
* clicking an idea should open Idea Detail
* clicking a concept should open Concept Detail

Edges

Visualize:

* graph_edges between ideas
* concept_members relationships between concepts and ideas

Edge behavior:

* show edge type if possible
* allow filtering by edge type
* allow hiding/showing concept membership edges
* allow hiding/showing idea graph edges

Graph View

Upgrade the existing Graph view with a visual graph panel.

Minimum features:

* visual node-link graph
* node labels
* zoom/pan if simple
* click node for details
* filter by node type
* filter by edge type
* limit graph size for performance
* show top connected nodes
* show isolated nodes count if simple

Useful modes:

* All graph
* Concepts only
* Selected concept neighborhood
* Selected idea neighborhood
* High-pressure nodes

High-pressure means nodes with many connections.

Pressure metric v0:

connection_count = incoming_edges + outgoing_edges + concept_memberships

No complex math yet.

Backend

Add endpoint:

GET /graph/visual

Optional query params:

* node_type
* edge_type
* focus_type
* focus_id
* depth
* limit

Return:

{
“nodes”: [
{
“id”: “idea:1”,
“type”: “idea”,
“raw_id”: 1,
“label”: “”,
“title”: “”,
“connection_count”: 0,
“metadata”: {}
}
],
“edges”: [
{
“id”: “edge:1”,
“source”: “idea:1”,
“target”: “idea:2”,
“type”: “supports”,
“label”: “supports”,
“metadata”: {}
}
]
}

Include both:

* graph_edges
* concept_members

For concept_members, use:

source = concept
target = idea
type = relationship_type

Frontend

Use a simple React graph library if available and lightweight.

Acceptable options:

* react-force-graph-2d
* cytoscape.js
* vis-network

If adding a dependency is annoying, use a simple SVG force layout or a basic list-based “network view” first.

Do not overbuild.

Success

I can open the Graph view and visually see:

* which ideas are connected
* which concepts gather many ideas
* which nodes have high conceptual pressure
* which clusters are forming
* where the archive is still sparse

Constraints

* Do not implement automatic layout perfection.
* Do not build a polished graph editor yet.
* Do not replace the existing manual graph tables.
* Do not implement RAG.
* Do not generate essays.
* Keep graph data inspectable through JSON and the database.


Codex:
```
Read roadmap.md through Step 8D and implement Graph Visualization / Pressure Map.

Use the existing Flask backend, React frontend, SQLite database, graph_edges table, ideas table, concepts table, concept_members table, Ideas view, Concepts view, and Graph view.

Goal:

Add a simple visual graph so the user can see idea/concept connections and conceptual pressure.

This should be a useful v0 visualization, not a polished final graph system.

Requirements:

1. Add backend endpoint:

GET /graph/visual

Optional query params:

* node_type
* edge_type
* focus_type
* focus_id
* depth
* limit

2. The endpoint should return JSON:

{
“nodes”: [
{
“id”: “idea:1”,
“type”: “idea”,
“raw_id”: 1,
“label”: “”,
“title”: “”,
“connection_count”: 0,
“metadata”: {}
}
],
“edges”: [
{
“id”: “edge:1”,
“source”: “idea:1”,
“target”: “idea:2”,
“type”: “supports”,
“label”: “supports”,
“metadata”: {}
}
]
}

3. Include idea-to-idea graph_edges.
4. Include concept-to-idea concept_members.

For concept membership edges:

* source should be “concept:”
* target should be “idea:”
* type should be the concept member relationship_type
* label should be the relationship_type

5. Add a pressure metric.

For v0:

connection_count = incoming graph edges + outgoing graph edges + concept memberships

Return connection_count on each node.

6. Update the Graph view.

Add a visual graph panel.

Minimum UI:

* visual node-link graph
* node labels
* distinguish ideas from concepts
* node size or label should reflect connection_count if simple
* click node to show details
* filters for edge type and node type if simple
* option to focus on selected idea/concept neighborhood if simple
* show top connected nodes list

7. Use a lightweight graph visualization dependency if practical.

Good options:

* react-force-graph-2d
* cytoscape
* vis-network

Choose the simplest reliable option.

If dependency setup is too annoying, implement a basic SVG graph first.

8. Preserve existing Graph view functionality:

* browse edges
* create edges
* edit edges
* delete edges
* relation suggestions if currently shown there

9. Preserve:

* Sources view
* Document detail
* Ideas view
* Concepts view
* Workers view
* idea extraction
* concept membership
* relation suggestions
* manual graph edges
* keyword search
* semantic search

10. Do not implement RAG.
11. Do not generate essays.
12. Do not build automatic graph layout intelligence.
13. Do not remove list-based graph controls.
14. Keep the implementation local, inspectable, and simple.

After implementation:

* update roadmap.md to mark Step 8D as v0 Finished
* run Python compile checks
* run frontend build
* briefly report changed files and verification results
```

Codex Result:
```text
Completed Step 8D and marked it Status: v0 Finished.

Implemented:

- Added GET /graph/visual for combined idea/concept graph data.
- Included idea-to-idea graph_edges and concept-to-idea concept_members edges.
- Added v0 pressure metric: connection_count from graph edges and concept memberships.
- Added visual graph filters for node type, edge type, focus node, depth, and limit.
- Added a simple SVG node-link pressure map to the Graph view.
- Distinguished concepts from ideas visually and sized nodes by connection pressure.
- Added clickable visual nodes that open Idea Detail or Concept Detail.
- Added high-pressure node list and isolated node count.
- Preserved existing graph edge editing and relation suggestion review surfaces.

Verified:

- python3 -m py_compile app/ingest.py app/server.py app/workers.py app/embeddings.py app/embed_chunks.py
- npm run build
- Flask temp-db smoke check for /graph/visual
```


––––
8E. Graph/Search Scale Cleanup

Status: v0 Finished.

Goal

Improve usability as ideas, concepts, edges, and suggestions grow.

Core improvements:

1. Graph physics tuning

Improve the visual graph layout so nodes spread out more naturally.

Requirements:

* increase node repulsion / charge strength
* reduce visual overlap
* keep labels readable
* preserve zoom/pan/click behavior
* expose simple layout constants in one place if practical

2. Idea search

Add search to the Ideas view.

Search should cover:

* title
* short description
* source excerpt
* idea type
* related terms if available

3. Idea embeddings

Add embeddings for ideas so relation discovery and idea search can become faster and more meaningful.

Create table:

idea_embeddings

Fields:

* id
* idea_id
* model_name
* model_path
* dimensions
* embedding
* created_at

Add a rerunnable script:

app/embed_ideas.py

Use existing embedding model configuration:

* EMBEDDING_MODEL_PATH
* EMBEDDING_MODEL_NAME

Embed idea text composed from:

* title
* idea_type
* short_description
* why_it_matters
* possible_related_terms

Use idea embeddings for:

* selected idea related scan candidate selection
* semantic idea search if simple
* future concept suggestion workflows

4. Pagination

Add pagination or limits to long views.

Targets:

* Ideas view
* Concepts view
* Graph edges list
* relation suggestions
* concept members if needed
* worker runs if needed

Backend endpoints should support:

* limit
* offset

Return total count where practical.

5. Preserve current behavior

Do not remove existing keyword search, graph visualization, concept promotion, relation suggestions, or manual graph editing.

Success

The graph is easier to read.

Ideas can be searched directly.

Related-idea scanning becomes faster and better targeted.

Long views stop becoming unwieldy.


Codex:
```
Read roadmap.md through Step 8E and implement Graph/Search Scale Cleanup.

Use the existing Flask backend, React frontend, SQLite database, graph visualization, ideas table, concepts table, graph_edges table, relation suggestions, concept_members table, and existing chunk embedding setup.

Goal:

Improve usability and scale now that the archive has many ideas, concepts, edges, and suggestions.

Requirements:

1. Graph physics tuning

If the visual graph uses a force-directed library, tune the layout so nodes spread out more clearly.

Requirements:

* increase node repulsion / charge strength
* reduce node overlap
* keep labels readable
* preserve zoom/pan/click behavior
* keep layout constants easy to adjust

If using react-force-graph-2d, tune d3Force settings such as charge strength and link distance.

2. Add idea search

Add search to the Ideas view.

Search should cover:

* ideas.title
* ideas.short_description
* ideas.source_text_excerpt
* ideas.idea_type
* ideas.why_it_matters
* ideas.possible_related_terms_json

Backend:

Update GET /ideas or add query param:

GET /ideas?q=&limit=&offset=&document_id=

Important:

* document_id filtering must happen in SQL before pagination
* q filtering must happen in SQL before pagination
* return total count where practical

Frontend:

* add search input to Ideas view
* preserve existing type/status filters
* paginate results

3. Add idea embeddings

Create table if missing:

idea_embeddings

Fields:

* id
* idea_id
* model_name
* model_path
* dimensions
* embedding
* created_at

Create:

app/embed_ideas.py

Responsibilities:

* load EMBEDDING_MODEL_PATH and EMBEDDING_MODEL_NAME
* find ideas missing embeddings for the configured model
* embed idea text
* store embeddings
* safely rerunnable
* print useful progress

Idea text should include:

* title
* idea_type
* short_description
* why_it_matters
* possible_related_terms

4. Use idea embeddings for related scans if available

Update POST /ideas/<idea_id>/scan-related.

Before calling the generation model, use idea embeddings to choose likely candidate ideas if embeddings are available.

Fallback to existing behavior if embeddings are missing.

Avoid comparing every idea pair when embeddings exist.

5. Optional semantic idea search

If straightforward, add endpoint:

GET /ideas/semantic-search?q=&limit=20

It should:

* embed the query
* compare with idea_embeddings
* return matching ideas with similarity scores

Add UI support only if simple.

6. Pagination

Add limit/offset support where views are getting long.

Prioritize:

* GET /ideas
* GET /concepts
* GET /graph/edges
* GET /ideas/relation-suggestions
* GET /concept-suggestions if implemented

Return total counts where practical.

Frontend:

* add simple Previous / Next controls
* avoid rendering huge lists by default
* default limit can be 50

7. Preserve existing functionality:

* Sources view
* Document detail
* Ideas view
* Concepts view
* Graph view
* Workers view
* idea extraction
* relation suggestions
* manual graph edges
* concept promotion
* graph visualization
* keyword search
* semantic chunk search

8. Do not implement RAG.
9. Do not generate essays.
10. Do not remove existing manual controls.
11. Keep the implementation local, inspectable, and simple.

After implementation:

* update roadmap.md to mark Step 8E as v0 Finished
* run Python compile checks
* run frontend build
* briefly report changed files and verification results
```

Codex Result:
```text
Completed Step 8E and marked it Status: v0 Finished.

Implemented:

- Tuned the SVG pressure map layout constants for wider node spread and less overlap.
- Added backend idea search on GET /ideas?q=&limit=&offset=&document_id=.
- Added total/limit/offset pagination payloads for ideas, concepts, graph edges, relation suggestions, and concept suggestions.
- Added Ideas view search plus Previous/Next pagination.
- Added Concepts, Graph Edges, and Relation Suggestions pagination controls.
- Added idea_embeddings table.
- Added rerunnable app/embed_ideas.py backfill script.
- Added POST /ideas/embeddings/backfill for manual idea embedding generation.
- Added GET /ideas/semantic-search?q=&limit=20.
- Updated focused related-idea scan to use idea embeddings for candidate selection when available, with lexical fallback.
- Surfaced idea embedding counts and backfill controls in the Sources embedding panel.

Verified:

- python3 -m py_compile app/ingest.py app/server.py app/workers.py app/embeddings.py app/embed_chunks.py app/embed_ideas.py
- npm run build
- Flask temp-db smoke checks for idea search pagination, idea semantic search route shape, concept pagination, graph edge pagination, relation suggestion pagination, and idea embedding schema/backfill query setup
```

––––
8F. First-Class Summaries / Runtime Prompt / UI Cleanup

Status: v0 Finished.

Goal

Clean up the archive now that summaries, ideas, concepts, and graph features are becoming core system behavior.

Principle

Some operations are not generic workers anymore.

Summaries, idea extraction, concepts, and graph structure are first-class archive features.

Workers can remain as a flexible experimental layer, but document summaries should become a core document artifact.

Core changes

1. First-class document summaries

Move document summaries out of the generic worker-only path.

Create a first-class document_summaries table if needed.

Fields:

* id
* document_id
* model_name
* model_path
* summary_text
* key_ideas_json
* notable_terms_json
* open_questions_json
* possible_related_concepts_json
* prompt_system
* prompt_user
* created_at
* updated_at

Document Detail should show the current/latest summary near the top.

The user should be able to:

* generate summary
* regenerate summary
* view previous summaries if simple

Do not remove the worker system.

2. System Runtime

Add support for a markdown file beside roadmap.md:

system_runtime.md

This file defines the shared runtime / constraint space for local model operations.

Use system_runtime.md as the system message for first-class AI operations where appropriate, including:

* document summaries
* idea extraction
* relation suggestion
* concept suggestion
* future synthesis operations

Task-specific instructions should live in the user prompt.

The system prompt should define the runtime.

3. Graph view subviews

Split Graph view into subviews:

* Visual graph
* Edges
* Suggestions

This reduces clutter while preserving existing functionality.

4. Source status indicators

In Sources view, show visual indicators for each source/document:

* has summary
* ideas extracted
* idea count
* graph connections if simple
* concept memberships if simple

This lets the user see processing state without opening every document.

Success

Sources show what has been processed.

Documents have first-class summaries.

The graph UI is less cluttered.

The system runtime becomes the common constraint space for model behavior.

Workers remain available but are no longer the only place summaries live.

Codex:
```
Read roadmap.md through Step 8F and implement First-Class Summaries / Runtime Prompt / UI Cleanup.

Use the existing Flask backend, React frontend, SQLite database, current worker system, document detail view, sources view, graph view, ideas, concepts, and graph features.

Goal:

Make document summaries first-class archive artifacts, add shared system runtime support, declutter the Graph view, and add processing indicators to Sources.

Part 1: First-class document summaries

1. Add a table if it does not already exist:

document_summaries

Fields:

* id
* document_id
* model_name
* model_path
* summary_text
* key_ideas_json
* notable_terms_json
* open_questions_json
* possible_related_concepts_json
* prompt_system
* prompt_user
* created_at
* updated_at

2. Add backend endpoints:

GET /documents//summary
GET /documents//summaries
POST /documents//summarize

3. POST /documents//summarize should:

* load the document
* use GENERATION_MODEL_PATH and GENERATION_MODEL_NAME
* load the shared system runtime from system_runtime.md if present
* fall back to a conservative local archival system prompt if system_runtime.md is missing
* run the summary prompt
* save the result in document_summaries
* return the saved summary

4. Document Detail should show the latest summary near the top.
5. Add a Generate Summary / Regenerate Summary button.
6. Preserve the worker system. Do not delete worker runs or worker definitions.

Part 2: Shared system runtime

1. Add helper logic to load system_runtime.md from the archive root beside roadmap.md.
2. Use this runtime as the system message for first-class model operations where practical:

* document summarization
* idea extraction
* relation suggestion
* focused related idea scan
* concept suggestion if implemented

3. Task-specific instructions should remain in the user prompt.
4. Do not hardcode the old document summarizer system message as the primary path if system_runtime.md exists.

Part 3: Graph view subviews

1. Split the Graph view into simple subviews/tabs:

* Visual graph
* Edges
* Suggestions

2. Keep all existing graph functionality.
3. The visual graph should not be crowded by edge editing and suggestion review controls at the same time.

Part 4: Sources processing indicators

1. Update Sources view rows/cards to show processing status.

For each source/document, show if available:

* summary exists
* idea extraction has run / idea count
* graph edge count if simple
* concept membership count if simple

2. Add backend support if needed so Sources can receive these counts efficiently.
3. Keep indicators simple, such as badges or short labels.

Preserve existing functionality:

* ingestion
* document detail
* first-class ideas
* idea extraction
* relation suggestions
* concepts
* graph visualization
* graph edges
* workers
* keyword search
* semantic search
* idea embeddings
* pagination

Do not implement RAG.
Do not generate essays.
Do not remove workers.
Do not auto-run summaries on upload.

After implementation:

* update roadmap.md to mark Step 8F as v0 Finished
* run Python compile checks
* run frontend build
* briefly report changed files and verification results
```

Codex Result:
```text
Completed Step 8F and marked it Status: v0 Finished.

Implemented:

- Added first-class document_summaries table.
- Added document summary endpoints:
    - GET /documents/<id>/summary
    - GET /documents/<id>/summaries
    - POST /documents/<id>/summarize
- Document detail now shows latest first-class summary near the top, with Generate/Regenerate Summary and recent summary history.
- Added system_runtime.md loading with conservative fallback.
- First-class summarization, idea extraction, and relation suggestion generation now use the shared runtime as system prompt.
- Split Graph view into subviews: Visual graph, Edges, Suggestions.
- Added Sources processing indicators for summary state, idea count, graph connections, and concept memberships.
- Preserved generic worker definitions and worker runs.

Verified:

- python3 -m py_compile app/ingest.py app/server.py app/workers.py app/embeddings.py app/embed_chunks.py app/embed_ideas.py
- npm run build
- Flask temp-db smoke checks for summary endpoints and source processing indicators
```


⸻

9. Project Pages

Create living pages for major projects.

Examples: Cognitive Geometry, Mark Report, Responsibility, Substack, AI System, React Tools, Theology Notes.

Status: not started.

⸻

10. Conversation Capture

After important conversations, extract durable material instead of saving only the transcript.

Question: “What did we discover here?”

Status: not started.

⸻

11. Interface

Build the simplest usable UI.

First version can be ugly: search box, result list, document viewer, idea page, link browser.

Status: not started.

⸻

12. Research Loop

Create the recurring workflow.

Observe → capture → extract → link → retrieve → revise → publish/build.

Status: not started.

⸻

13. Skill / Prompt Library

Write reusable AI instructions for recurring roles.

Examples: essay editor, theology sparring partner, React engineer, archive librarian, Cognitive Geometry analyst.

Status: not started.

⸻

14. Local Model Integration

Connect local models only after the storage/search foundation works.

Use local LLMs for narrow worker tasks first.

Status: not started.

⸻

15. Maintenance Ritual

Create a weekly review.

Questions:

What did I add?

What new ideas appeared?

What should be linked?

What is becoming publishable?

What project moved forward?

Status: not started.

⸻
