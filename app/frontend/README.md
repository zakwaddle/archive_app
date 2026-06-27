# Archive App Frontend

React and Vite frontend for browsing local archive imports, searching documents, running workers, extracting ideas, and managing idea graph links.

## Run

From the repository root, start both backend and frontend:

```bash
npm run dev
```

Frontend only:

```bash
cd app/frontend
npm run dev
```

The Vite dev server listens on `http://localhost:5174/`.

## Install

```bash
cd app/frontend
npm install
```

## Scripts

| Command | Description |
| --- | --- |
| `npm run dev` | Starts Vite on `0.0.0.0:5174`. |
| `npm run build` | Builds the static production bundle into `dist/`. |
| `npm run preview` | Serves the production build with Vite preview. |

## Backend Proxy

The frontend calls API routes with relative URLs such as `/stats`, `/files`, and `/ingest`. During development, `vite.config.js` proxies backend routes to:

```text
http://127.0.0.1:5000
```

Start the Flask backend before using the app, or run the root `npm run dev` script to start both.

## Source Layout

| Path | Purpose |
| --- | --- |
| `src/main.jsx` | React entrypoint. |
| `src/App.jsx` | Main application state, data loading, and view orchestration. |
| `src/api.js` | Shared JSON fetch helper. |
| `src/components/Nav.jsx` | Top-level view navigation. |
| `src/components/SearchControls.jsx` | Keyword and semantic search controls. |
| `src/components/WorkerRunsPanel.jsx` | Displays document worker run history. |
| `src/components/IdeasView.jsx` | Ideas workspace shell. |
| `src/components/IdeaList.jsx` | Idea list and selection UI. |
| `src/components/IdeaDetail.jsx` | Idea detail and source display. |
| `src/components/GraphView.jsx` | Idea graph edge display and filtering support. |
| `src/components/GraphLinksPanel.jsx` | Incoming and outgoing graph links for a selected idea. |
| `src/styles.css` | Application styling. |

## Main Views

- `sources`: ingest folders, view archive stats, browse imported files, and delete file records.
- `documents`: inspect selected document text, chunks, metadata, ideas, and worker outputs.
- `search`: run keyword or semantic search and open matching documents.
- `ideas`: extract ideas, inspect extraction runs, filter ideas, and open idea details.
- `graph`: create, edit, delete, and filter idea graph edges.
- `workers`: create and edit local worker definitions.

## API Routes Used

The frontend currently calls these backend routes:

- `GET /stats`
- `GET /files`
- `DELETE /files/:id`
- `GET /documents/:id`
- `GET /browse`
- `POST /ingest`
- `GET /search`
- `GET /semantic-search`
- `POST /embeddings/backfill`
- `GET /workers/definitions`
- `POST /workers/definitions`
- `PUT /workers/definitions/:id`
- `POST /workers/run`
- `GET /ideas`
- `GET /ideas/:id`
- `POST /ideas/extract`
- `GET /ideas/extraction-runs`
- `POST /ideas/extraction-runs/:id/cancel`
- `GET /graph/edges`
- `POST /graph/edges`
- `PUT /graph/edges/:id`
- `DELETE /graph/edges/:id`
- `GET /graph/ideas/:id`

## Build Notes

The production build is static, but the app still expects the backend API to be available at the same relative route paths or behind an equivalent reverse proxy.

