import React, { useEffect, useMemo, useState } from "react";
import "./styles.css";
import GraphView from "./components/GraphView.jsx";
import IdeaList from "./components/IdeaList.jsx";
import IdeasView from "./components/IdeasView.jsx";
import Nav from "./components/Nav.jsx";
import SearchControls from "./components/SearchControls.jsx";
import WorkerRunsPanel from "./components/WorkerRunsPanel.jsx";

const emptyStats = {
  raw_files: 0,
  documents: 0,
  chunks: 0,
  processing_runs: 0,
  failed_runs: 0,
  duplicates_skipped: 0,
  chunk_embeddings: 0,
  missing_embeddings: null,
  embedding_model_configured: false,
  embedding_model_name: null,
  ideas: 0,
  idea_extraction_runs: 0,
  graph_edges: 0,
  relation_suggestions: 0
};

const emptyGraphForm = {
  id: null,
  source_id: "",
  target_id: "",
  edge_type: "related_to",
  note: "",
  confidence: "1"
};

export default function App() {
  const [activeView, setActiveView] = useState("sources");
  const [stats, setStats] = useState(emptyStats);
  const [files, setFiles] = useState([]);
  const [workerDefinitions, setWorkerDefinitions] = useState([]);
  const [selectedWorkerDefinitionId, setSelectedWorkerDefinitionId] = useState("");
  const [workerForm, setWorkerForm] = useState(null);
  const [workerSaveResult, setWorkerSaveResult] = useState("");
  const [folderPath, setFolderPath] = useState("");
  const [ingestResult, setIngestResult] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [selectedDocument, setSelectedDocument] = useState(null);
  const [searchMode, setSearchMode] = useState("keyword");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [searchRan, setSearchRan] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [picker, setPicker] = useState({ current_path: "", parent_path: null, entries: [] });
  const [pickerLoading, setPickerLoading] = useState(false);
  const [loading, setLoading] = useState(false);
  const [embeddingLoading, setEmbeddingLoading] = useState(false);
  const [embeddingResult, setEmbeddingResult] = useState(null);
  const [ideaRuns, setIdeaRuns] = useState([]);
  const [ideas, setIdeas] = useState([]);
  const [selectedIdea, setSelectedIdea] = useState(null);
  const [selectedIdeaGraph, setSelectedIdeaGraph] = useState(null);
  const [graphEdges, setGraphEdges] = useState([]);
  const [relationSuggestions, setRelationSuggestions] = useState([]);
  const [graphEdgeTypeFilter, setGraphEdgeTypeFilter] = useState("");
  const [suggestionStatusFilter, setSuggestionStatusFilter] = useState("candidate");
  const [graphForm, setGraphForm] = useState(emptyGraphForm);
  const [graphSaveResult, setGraphSaveResult] = useState("");
  const [suggestionResult, setSuggestionResult] = useState("");
  const [suggestionLoading, setSuggestionLoading] = useState(false);
  const [ideaTypeFilter, setIdeaTypeFilter] = useState("");
  const [ideaStatusFilter, setIdeaStatusFilter] = useState("");
  const [ideaLoading, setIdeaLoading] = useState(false);
  const [ideaError, setIdeaError] = useState("");
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryError, setSummaryError] = useState("");
  const [error, setError] = useState("");

  async function loadDashboard() {
    const [statsResponse, filesResponse, workerDefinitionsResponse, ideaRunsResponse, ideasResponse, graphEdgesResponse, suggestionsResponse] = await Promise.all([
      fetch("/stats"),
      fetch("/files"),
      fetch("/workers/definitions"),
      fetch("/ideas/extraction-runs"),
      fetch("/ideas"),
      fetch("/graph/edges"),
      fetch("/ideas/relation-suggestions")
    ]);

    if (!statsResponse.ok) {
      throw new Error("Failed to load stats");
    }
    if (!filesResponse.ok) {
      throw new Error("Failed to load files");
    }
    if (!workerDefinitionsResponse.ok) {
      throw new Error("Failed to load worker definitions");
    }
    if (!ideaRunsResponse.ok) {
      throw new Error("Failed to load idea extraction runs");
    }
    if (!ideasResponse.ok) {
      throw new Error("Failed to load ideas");
    }
    if (!graphEdgesResponse.ok) {
      throw new Error("Failed to load graph edges");
    }
    if (!suggestionsResponse.ok) {
      throw new Error("Failed to load relation suggestions");
    }

    setStats(await statsResponse.json());
    const loadedFiles = await filesResponse.json();
    const loadedWorkerDefinitions = await workerDefinitionsResponse.json();
    setIdeaRuns(await ideaRunsResponse.json());
    setIdeas(await ideasResponse.json());
    setGraphEdges(await graphEdgesResponse.json());
    setRelationSuggestions(await suggestionsResponse.json());
    setFiles(loadedFiles);
    setWorkerDefinitions(loadedWorkerDefinitions);
    setSelectedWorkerDefinitionId((current) => {
      if (current && loadedWorkerDefinitions.some((worker) => String(worker.id) === String(current))) {
        return current;
      }
      const firstDocumentWorker = loadedWorkerDefinitions.find((worker) => worker.enabled && worker.input_type === "document");
      return firstDocumentWorker ? String(firstDocumentWorker.id) : "";
    });
    setWorkerForm((current) => {
      if (!current) {
        return loadedWorkerDefinitions[0] || null;
      }
      return loadedWorkerDefinitions.find((worker) => worker.id === current.id) || current;
    });
    setSelectedFile((current) => {
      if (!current) {
        return null;
      }
      return loadedFiles.find((file) => file.raw_file_id === current.raw_file_id) || null;
    });
  }

  useEffect(() => {
    loadDashboard().catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!ideaRuns.some((run) => run.status === "running")) {
      return undefined;
    }
    const intervalId = window.setInterval(() => {
      refreshIdeas().catch((err) => setIdeaError(err.message));
    }, 3000);
    return () => window.clearInterval(intervalId);
  }, [ideaRuns]);

  async function runIngest(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setIngestResult(null);

    try {
      const response = await fetch("/ingest", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ folder_path: folderPath })
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        throw new Error(payload.error || "Ingest failed");
      }
      setIngestResult(payload.result);
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function openDocument(documentId) {
    if (!documentId) {
      setSelectedDocument(null);
      return;
    }

    setError("");
    setSelectedDocument(null);
    try {
      const response = await fetch(`/documents/${documentId}`);
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.error || "Document failed to load");
      }
      setSelectedDocument(payload);
    } catch (err) {
      setError(err.message);
    }
  }

  async function selectFile(file) {
    setSelectedFile(file);
    if (file.document_id) {
      await openDocument(file.document_id);
    } else {
      setSelectedDocument(null);
    }
  }

  async function selectSearchResult(result) {
    const matchingFile = files.find((file) => file.raw_file_id === result.raw_file_id || file.document_id === result.document_id);
    if (matchingFile) {
      await selectFile(matchingFile);
      return;
    }

    setSelectedFile({
      raw_file_id: result.raw_file_id,
      document_id: result.document_id,
      title: result.title,
      filename: result.filename || result.title,
      original_path: result.source_path,
      extension: "",
      status: "search result",
      chunk_count: "",
      source_type: null
    });
    await openDocument(result.document_id);
  }

  async function runSearch(event) {
    event.preventDefault();
    const query = searchQuery.trim();
    setSearchRan(Boolean(query));
    setSearchResults([]);

    if (!query) {
      return;
    }

    setError("");
    try {
      const endpoint = searchMode === "semantic" ? "/semantic-search" : "/search";
      const limit = searchMode === "semantic" ? "&limit=20" : "";
      const response = await fetch(`${endpoint}?q=${encodeURIComponent(query)}${limit}`);
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.error || "Search failed");
      }
      setSearchResults(payload.results || []);
    } catch (err) {
      setError(err.message);
    }
  }

  function clearSearch() {
    setSearchQuery("");
    setSearchResults([]);
    setSearchRan(false);
  }

  async function generateEmbeddings() {
    setEmbeddingLoading(true);
    setEmbeddingResult(null);
    setError("");

    try {
      const response = await fetch("/embeddings/backfill", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({})
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        throw new Error(payload.error || "Embedding backfill failed");
      }
      setEmbeddingResult(payload.result);
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    } finally {
      setEmbeddingLoading(false);
    }
  }

  async function refreshIdeas() {
    const [runsResponse, ideasResponse, graphEdgesResponse, suggestionsResponse] = await Promise.all([
      fetch("/ideas/extraction-runs"),
      fetch("/ideas"),
      fetch("/graph/edges"),
      fetch("/ideas/relation-suggestions")
    ]);
    if (!runsResponse.ok) {
      throw new Error("Failed to load idea extraction runs");
    }
    if (!ideasResponse.ok) {
      throw new Error("Failed to load ideas");
    }
    if (!graphEdgesResponse.ok) {
      throw new Error("Failed to load graph edges");
    }
    if (!suggestionsResponse.ok) {
      throw new Error("Failed to load relation suggestions");
    }
    setIdeaRuns(await runsResponse.json());
    setIdeas(await ideasResponse.json());
    setGraphEdges(await graphEdgesResponse.json());
    setRelationSuggestions(await suggestionsResponse.json());
  }

  async function extractIdeas(scopeType) {
    const body = { scope_type: scopeType };
    if (scopeType === "document") {
      if (!selectedFile?.document_id) {
        return;
      }
      body.scope_id = selectedFile.document_id;
    }

    setIdeaLoading(true);
    setIdeaError("");
    setError("");

    try {
      const response = await fetch("/ideas/extract", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        throw new Error(payload.error || "Idea extraction failed");
      }
      await refreshIdeas();
    } catch (err) {
      setIdeaError(err.message);
    } finally {
      setIdeaLoading(false);
    }
  }

  async function cancelIdeaRun(runId) {
    setIdeaError("");
    try {
      const response = await fetch(`/ideas/extraction-runs/${runId}/cancel`, { method: "POST" });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        throw new Error(payload.error || "Cancel failed");
      }
      await refreshIdeas();
    } catch (err) {
      setIdeaError(err.message);
    }
  }

  async function openIdea(idea) {
    setIdeaError("");
    try {
      const [ideaResponse, graphResponse] = await Promise.all([
        fetch(`/ideas/${idea.id}`),
        fetch(`/graph/ideas/${idea.id}`)
      ]);
      const payload = await ideaResponse.json();
      const graphPayload = await graphResponse.json();
      if (!ideaResponse.ok) {
        throw new Error(payload.error || "Idea failed to load");
      }
      if (!graphResponse.ok) {
        throw new Error(graphPayload.error || "Idea graph failed to load");
      }
      setSelectedIdea(payload);
      setSelectedIdeaGraph(graphPayload);
    } catch (err) {
      setIdeaError(err.message);
    }
  }

  function updateGraphForm(field, value) {
    if (field === "reset") {
      setGraphForm(emptyGraphForm);
      setGraphSaveResult("");
      return;
    }
    setGraphForm((current) => ({ ...current, [field]: value }));
  }

  function editGraphEdge(edge) {
    setGraphForm({
      id: edge.id,
      source_id: String(edge.source_id),
      target_id: String(edge.target_id),
      edge_type: edge.edge_type,
      note: edge.note || "",
      confidence: String(edge.confidence ?? 1)
    });
    setGraphSaveResult("");
  }

  async function saveGraphEdge(event) {
    event.preventDefault();
    setGraphSaveResult("");
    setError("");
    const isExisting = Boolean(graphForm.id);
    const response = await fetch(isExisting ? `/graph/edges/${graphForm.id}` : "/graph/edges", {
      method: isExisting ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        source_type: "idea",
        source_id: Number(graphForm.source_id),
        target_type: "idea",
        target_id: Number(graphForm.target_id),
        edge_type: graphForm.edge_type,
        note: graphForm.note,
        confidence: Number(graphForm.confidence)
      })
    });
    const payload = await response.json();
    if (!response.ok || !payload.ok) {
      setError(payload.error || "Failed to save graph edge");
      return;
    }
    setGraphSaveResult(isExisting ? "Edge updated." : "Edge created.");
    setGraphForm(emptyGraphForm);
    const edgesResponse = await fetch("/graph/edges");
    if (edgesResponse.ok) {
      setGraphEdges(await edgesResponse.json());
    }
    if (selectedIdea?.id) {
      await openIdea(selectedIdea);
    }
  }

  async function deleteGraphEdge(edgeId) {
    const confirmed = window.confirm("Delete this graph edge?");
    if (!confirmed) {
      return;
    }
    setError("");
    const response = await fetch(`/graph/edges/${edgeId}`, { method: "DELETE" });
    const payload = await response.json();
    if (!response.ok || !payload.ok) {
      setError(payload.error || "Failed to delete graph edge");
      return;
    }
    const edgesResponse = await fetch("/graph/edges");
    if (edgesResponse.ok) {
      setGraphEdges(await edgesResponse.json());
    }
    if (selectedIdea?.id) {
      await openIdea(selectedIdea);
    }
  }

  async function suggestRelations(scope = "all") {
    setSuggestionLoading(true);
    setSuggestionResult("");
    setError("");

    const body = { scope, limit: 20 };
    if (scope === "idea") {
      if (!selectedIdea?.id) {
        setSuggestionResult("Select an idea first.");
        setSuggestionLoading(false);
        return;
      }
      body.idea_id = selectedIdea.id;
    }

    try {
      const response = await fetch("/ideas/suggest-relations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        throw new Error(payload.error || "Relation suggestion failed");
      }
      setSuggestionResult(`Created ${payload.created_count || 0}; skipped ${payload.skipped_count || 0}.`);
      const suggestionsResponse = await fetch("/ideas/relation-suggestions");
      if (suggestionsResponse.ok) {
        setRelationSuggestions(await suggestionsResponse.json());
      }
      const statsResponse = await fetch("/stats");
      if (statsResponse.ok) {
        setStats(await statsResponse.json());
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setSuggestionLoading(false);
    }
  }

  async function updateRelationSuggestion(suggestionId, updates) {
    setError("");
    const response = await fetch(`/ideas/relation-suggestions/${suggestionId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(updates)
    });
    const payload = await response.json();
    if (!response.ok || !payload.ok) {
      setError(payload.error || "Failed to update suggestion");
      return;
    }
    const suggestionsResponse = await fetch("/ideas/relation-suggestions");
    if (suggestionsResponse.ok) {
      setRelationSuggestions(await suggestionsResponse.json());
    }
  }

  async function acceptRelationSuggestion(suggestion, edgeType) {
    setError("");
    const response = await fetch(`/ideas/relation-suggestions/${suggestion.id}/accept`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(edgeType ? { edge_type: edgeType } : {})
    });
    const payload = await response.json();
    if (!response.ok || !payload.ok) {
      setError(payload.error || "Failed to accept suggestion");
      return;
    }
    await loadDashboard();
    if (selectedIdea?.id) {
      await openIdea(selectedIdea);
    }
  }

  async function rejectRelationSuggestion(suggestion) {
    setError("");
    const response = await fetch(`/ideas/relation-suggestions/${suggestion.id}/reject`, { method: "POST" });
    const payload = await response.json();
    if (!response.ok || !payload.ok) {
      setError(payload.error || "Failed to reject suggestion");
      return;
    }
    const suggestionsResponse = await fetch("/ideas/relation-suggestions");
    if (suggestionsResponse.ok) {
      setRelationSuggestions(await suggestionsResponse.json());
    }
  }

  async function runSelectedWorker() {
    if (!selectedFile?.document_id) {
      return;
    }
    if (!selectedWorkerDefinitionId) {
      setSummaryError("Select an enabled document worker first.");
      return;
    }

    setSummaryLoading(true);
    setSummaryError("");
    setError("");

    try {
      const response = await fetch("/workers/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          worker_definition_id: Number(selectedWorkerDefinitionId),
          input_type: "document",
          input_id: selectedFile.document_id
        })
      });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        throw new Error(payload.error || "Summary worker failed");
      }
      await openDocument(selectedFile.document_id);
    } catch (err) {
      setSummaryError(err.message);
    } finally {
      setSummaryLoading(false);
    }
  }

  async function saveWorkerDefinition(event) {
    event.preventDefault();
    if (!workerForm) {
      return;
    }

    setWorkerSaveResult("");
    setError("");
    const isExisting = Boolean(workerForm.id);
    const response = await fetch(isExisting ? `/workers/definitions/${workerForm.id}` : "/workers/definitions", {
      method: isExisting ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(workerForm)
    });
    const payload = await response.json();
    if (!response.ok || !payload.ok) {
      setError(payload.error || "Failed to save worker definition");
      return;
    }
    setWorkerSaveResult("Worker definition saved.");
    await loadDashboard();
    setWorkerForm(payload.worker_definition);
  }

  function updateWorkerForm(field, value) {
    setWorkerForm((current) => ({ ...(current || {}), [field]: value }));
  }

  function newWorkerDefinition() {
    setWorkerForm({
      name: "",
      description: "",
      input_type: "document",
      system_prompt: "",
      user_prompt_template: "",
      model_name: "",
      model_path: "",
      enabled: true
    });
    setWorkerSaveResult("");
  }

  async function openPicker(path = folderPath) {
    setPickerOpen(true);
    setPickerLoading(true);
    setError("");

    try {
      const query = path ? `?path=${encodeURIComponent(path)}` : "";
      const response = await fetch(`/browse${query}`);
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.error || "Browse failed");
      }
      setPicker(payload);
    } catch (err) {
      setError(err.message);
    } finally {
      setPickerLoading(false);
    }
  }

  function selectPickerPath(path) {
    setFolderPath(path);
    setPickerOpen(false);
  }

  async function deleteFile(file) {
    const confirmed = window.confirm(`Delete archive record for "${file.filename}"?`);
    if (!confirmed) {
      return;
    }

    setError("");
    try {
      const response = await fetch(`/files/${file.raw_file_id}`, { method: "DELETE" });
      const payload = await response.json();
      if (!response.ok || !payload.ok) {
        throw new Error(payload.error || "Delete failed");
      }
      if (selectedDocument?.raw_file_id === file.raw_file_id) {
        setSelectedDocument(null);
      }
      if (selectedFile?.raw_file_id === file.raw_file_id) {
        setSelectedFile(null);
      }
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  }

  const statCards = useMemo(
    () => [
      ["Raw files", stats.raw_files],
      ["Documents", stats.documents],
      ["Chunks", stats.chunks],
      ["Runs", stats.processing_runs],
      ["Failed", stats.failed_runs],
      ["Duplicates", stats.duplicates_skipped],
      ["Embeddings", stats.chunk_embeddings],
      ["Missing Embeds", stats.missing_embeddings ?? "n/a"],
      ["Ideas", stats.ideas],
      ["Idea Runs", stats.idea_extraction_runs],
      ["Graph Edges", stats.graph_edges],
      ["Suggestions", stats.relation_suggestions]
    ],
    [stats]
  );
  const enabledDocumentWorkers = workerDefinitions.filter((worker) => worker.enabled && worker.input_type === "document");
  const activeIdeaRun = ideaRuns.find((run) => run.status === "running");
  const ideaTypes = Array.from(new Set(ideas.map((idea) => idea.idea_type).filter(Boolean))).sort();
  const selectedDocumentIdeas = selectedFile?.document_id
    ? ideas.filter((idea) => idea.document_id === selectedFile.document_id)
    : [];

  async function openFileInDocuments(file) {
    setActiveView("documents");
    await selectFile(file);
  }

  async function openIdeaInIdeas(idea) {
    setActiveView("ideas");
    await openIdea(idea);
  }

  return (
    <main className="page">
      <header className="topbar">
        <div>
          <h1>Archive Ingest</h1>
          <p>Local SQLite ingest visibility.</p>
        </div>
        <button type="button" onClick={() => loadDashboard().catch((err) => setError(err.message))}>
          Refresh
        </button>
      </header>

      {error ? <div className="alert">{error}</div> : null}

      <Nav activeView={activeView} onChange={setActiveView} />

      {activeView === "sources" ? (
        <>
      <section className="stats">
        {statCards.map(([label, value]) => (
          <div className="stat" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </section>

      <section className="panel">
        <h2>Import</h2>
        <form className="ingestForm" onSubmit={runIngest}>
          <input
            value={folderPath}
            onChange={(event) => setFolderPath(event.target.value)}
            placeholder="/path/to/file-or-folder"
            aria-label="File or folder path"
          />
          <button type="button" className="secondary" onClick={() => openPicker()}>
            Browse
          </button>
          <button type="submit" disabled={loading}>
            {loading ? "Running..." : "Run Ingest"}
          </button>
        </form>
        {ingestResult ? (
          <div className="result">
            <strong>{ingestResult.files_seen}</strong> files seen.{" "}
            <strong>{ingestResult.totals.success}</strong> imported,{" "}
            <strong>{ingestResult.totals.skipped_duplicate}</strong> skipped,{" "}
            <strong>{ingestResult.totals.failure}</strong> failed.
          </div>
        ) : null}
      </section>

      <section className="panel embeddingsPanel">
        <div>
          <h2>Embeddings</h2>
          <p>
            {stats.embedding_model_configured
              ? `${stats.embedding_model_name}: ${stats.chunk_embeddings} ready, ${stats.missing_embeddings} missing`
              : "Embedding model is not configured on the Flask server."}
          </p>
        </div>
        <button
          type="button"
          disabled={embeddingLoading || !stats.embedding_model_configured || stats.missing_embeddings === 0}
          onClick={generateEmbeddings}
        >
          {embeddingLoading ? "Generating..." : "Generate Embeddings"}
        </button>
        {embeddingResult ? (
          <div className="result">
            Embedded {embeddingResult.embedded} chunks for {embeddingResult.model_name}.
          </div>
        ) : null}
      </section>

      <section className="panel sourcesTablePanel">
        <h2>Raw Files</h2>
        <div className="tableWrap">
          <table>
            <thead>
              <tr>
                <th>Filename</th>
                <th>Ext</th>
                <th>Status</th>
                <th>Imported</th>
                <th>Chunks</th>
              </tr>
            </thead>
            <tbody>
              {files.map((file) => (
                <tr
                  key={file.raw_file_id}
                  tabIndex="0"
                  onClick={async () => {
                    setActiveView("documents");
                    await selectFile(file);
                  }}
                  onKeyDown={async (event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      setActiveView("documents");
                      await selectFile(file);
                    }
                  }}
                >
                  <td title={file.original_path}>{file.filename}</td>
                  <td>{file.extension}</td>
                  <td>{file.status || "unknown"}</td>
                  <td>{file.imported_at}</td>
                  <td>{file.chunk_count}</td>
                </tr>
              ))}
              {!files.length ? (
                <tr>
                  <td colSpan="5" className="empty">
                    No files imported yet.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </section>
        </>
      ) : null}

      {activeView === "documents" ? (
      <section className="documentsWorkspace">
        <aside className="panel documentNav">
          <h2>Find Documents</h2>
          <SearchControls
            searchMode={searchMode}
            searchQuery={searchQuery}
            onModeChange={setSearchMode}
            onQueryChange={setSearchQuery}
            onSubmit={runSearch}
            onClear={clearSearch}
          />

          {searchRan ? (
            <div className="searchResults">
              <div className="resultCount">{searchResults.length} results</div>
              {searchResults.map((result, index) => (
                <button
                  type="button"
                  className="searchResult"
                  key={`${result.result_type}-${result.raw_file_id}-${result.document_id}-${result.chunk_id}-${index}`}
                  disabled={!result.document_id}
                  onClick={() => selectSearchResult(result)}
                >
                  <div className="resultTopline">
                    <span>{searchMode === "semantic" ? "semantic" : result.result_type}</span>
                    <strong>{result.title || result.filename}</strong>
                    {typeof result.similarity === "number" ? (
                      <em>{result.similarity.toFixed(3)}</em>
                    ) : null}
                  </div>
                  <p>{result.snippet}</p>
                  <small>{result.source_path}</small>
                </button>
              ))}
              {!searchResults.length ? <p className="empty">No search results.</p> : null}
            </div>
          ) : null}

          <div className="documentList">
            <div className="resultCount">All documents</div>
            {files.map((file) => (
              <button
                type="button"
                key={file.raw_file_id}
                className={selectedFile?.raw_file_id === file.raw_file_id ? "documentNavItem selectedDocumentNavItem" : "documentNavItem"}
                onClick={() => selectFile(file)}
              >
                <strong>{file.title || file.filename}</strong>
                <span>{file.extension || file.source_type} · {file.chunk_count} chunks</span>
              </button>
            ))}
            {!files.length ? <p className="empty">No files imported yet.</p> : null}
          </div>
        </aside>

        <section className="panel documentWorkspace">
          {selectedFile ? (
            <>
              <div className="documentHeader">
                <div>
                  <h2>{selectedFile.title || selectedFile.filename}</h2>
                  <p>{selectedFile.original_path}</p>
                </div>
                <button type="button" className="danger" onClick={() => deleteFile(selectedFile)}>
                  Delete Record
                </button>
              </div>

              <div className="recordDetails">
                <div>
                  <span>Filename</span>
                  <strong>{selectedFile.filename}</strong>
                </div>
                <div>
                  <span>Type</span>
                  <strong>{selectedFile.source_type || selectedFile.extension}</strong>
                </div>
                <div>
                  <span>Status</span>
                  <strong>{selectedFile.status || "unknown"}</strong>
                </div>
                <div>
                  <span>Imported</span>
                  <strong>{selectedFile.imported_at}</strong>
                </div>
                <div>
                  <span>Chunks</span>
                  <strong>{selectedFile.chunk_count}</strong>
                </div>
                {selectedFile.source_type === "pdf" ? (
                  <>
                    <div>
                      <span>Pages</span>
                      <strong>{selectedFile.pdf_page_count || 0}</strong>
                    </div>
                    <div>
                      <span>Extracted chars</span>
                      <strong>{selectedFile.pdf_extracted_char_count ?? "n/a"}</strong>
                    </div>
                  </>
                ) : null}
              </div>

              <div className="recordActions">
                <select
                  value={selectedWorkerDefinitionId}
                  onChange={(event) => setSelectedWorkerDefinitionId(event.target.value)}
                  disabled={!enabledDocumentWorkers.length}
                  aria-label="Document worker"
                >
                  {enabledDocumentWorkers.map((worker) => (
                    <option value={worker.id} key={worker.id}>
                      {worker.name}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  disabled={!selectedFile.document_id || summaryLoading || !selectedWorkerDefinitionId}
                  onClick={runSelectedWorker}
                >
                  {summaryLoading ? "Running..." : "Run Worker"}
                </button>
                <button
                  type="button"
                  disabled={!selectedFile.document_id || ideaLoading || Boolean(activeIdeaRun)}
                  onClick={() => extractIdeas("document")}
                >
                  {ideaLoading ? "Starting..." : "Extract Ideas"}
                </button>
                <button
                  type="button"
                  className="secondary"
                  disabled={ideaLoading || Boolean(activeIdeaRun)}
                  onClick={() => extractIdeas("all_unprocessed")}
                >
                  Extract All Unprocessed
                </button>
              </div>

              {summaryError ? <div className="alert">{summaryError}</div> : null}
              {ideaError ? <div className="alert">{ideaError}</div> : null}
              {selectedDocument?.pdf_warning ? <div className="notice">{selectedDocument.pdf_warning}</div> : null}
              {selectedDocument ? <WorkerRunsPanel runs={selectedDocument.worker_runs || []} /> : null}

              <section className="ideaPanel">
                <div className="panelHeader">
                  <h3>Idea Extraction</h3>
                  <button type="button" className="secondary" onClick={() => refreshIdeas().catch((err) => setIdeaError(err.message))}>
                    Refresh
                  </button>
                </div>

                {activeIdeaRun ? (
                  <div className="ideaRunStatus">
                    <div>
                      <strong>Run #{activeIdeaRun.id}</strong>
                      <span>
                        {activeIdeaRun.processed_chunks} / {activeIdeaRun.total_chunks} chunks · {activeIdeaRun.scope_type}
                      </span>
                    </div>
                    <button type="button" className="danger" onClick={() => cancelIdeaRun(activeIdeaRun.id)}>
                      Cancel
                    </button>
                  </div>
                ) : ideaRuns[0] ? (
                  <div className="ideaRunStatus">
                    <div>
                      <strong>Latest run #{ideaRuns[0].id}</strong>
                      <span>
                        {ideaRuns[0].status} · {ideaRuns[0].processed_chunks} / {ideaRuns[0].total_chunks} chunks
                      </span>
                    </div>
                  </div>
                ) : (
                  <p className="empty">No idea extraction runs yet.</p>
                )}

                <div className="documentIdeas">
                  <div className="panelHeader">
                    <h3>Ideas In This Document</h3>
                    <button type="button" className="secondary" onClick={() => setActiveView("ideas")}>
                      Browse All Ideas
                    </button>
                  </div>
                  <IdeaList ideas={selectedDocumentIdeas} selectedIdea={selectedIdea} onSelect={openIdea} />
                </div>
              </section>

              {selectedDocument ? (
                <>
                  {Object.keys(selectedDocument.metadata || {}).length ? (
                    <>
                      <h3>Metadata</h3>
                      <pre className="metadataText">{JSON.stringify(selectedDocument.metadata, null, 2)}</pre>
                    </>
                  ) : null}

                  <h3>Text</h3>
                  <pre className="documentText">{selectedDocument.normalized_text}</pre>

                  <details className="chunkDetails">
                    <summary>Chunks ({selectedDocument.chunks.length})</summary>
                    {selectedDocument.chunks.map((chunk) => (
                      <div className="chunk" key={chunk.id}>
                        <strong>#{chunk.chunk_index}</strong>
                        <p>{chunk.text}</p>
                      </div>
                    ))}
                  </details>
                </>
              ) : (
                <p className="empty">No document text is available for this record.</p>
              )}
            </>
          ) : (
            <p className="empty">Select a document to open the reading workspace.</p>
          )}
        </section>
      </section>
      ) : null}

      {activeView === "ideas" ? (
        <IdeasView
          ideas={ideas}
          ideaTypes={ideaTypes}
          ideaTypeFilter={ideaTypeFilter}
          ideaStatusFilter={ideaStatusFilter}
          selectedIdea={selectedIdea}
          selectedIdeaGraph={selectedIdeaGraph}
          files={files}
          onTypeFilterChange={setIdeaTypeFilter}
          onStatusFilterChange={setIdeaStatusFilter}
          onSelectIdea={openIdea}
          onOpenDocument={openFileInDocuments}
        />
      ) : null}

      {activeView === "graph" ? (
        <GraphView
          ideas={ideas}
          edges={graphEdges}
          suggestions={relationSuggestions}
          edgeTypeFilter={graphEdgeTypeFilter}
          suggestionStatusFilter={suggestionStatusFilter}
          graphForm={graphForm}
          graphSaveResult={graphSaveResult}
          suggestionResult={suggestionResult}
          suggestionLoading={suggestionLoading}
          onFilterChange={setGraphEdgeTypeFilter}
          onSuggestionStatusFilterChange={setSuggestionStatusFilter}
          onFormChange={updateGraphForm}
          onSubmit={saveGraphEdge}
          onEdit={editGraphEdge}
          onDelete={deleteGraphEdge}
          onOpenIdea={openIdeaInIdeas}
          onSuggestRelations={suggestRelations}
          onUpdateSuggestion={updateRelationSuggestion}
          onAcceptSuggestion={acceptRelationSuggestion}
          onRejectSuggestion={rejectRelationSuggestion}
        />
      ) : null}

      {activeView === "workers" ? (
        <section className="workersLayout">
          <div className="panel">
            <div className="panelHeader">
              <h2>Workers</h2>
              <button type="button" className="secondary" onClick={newWorkerDefinition}>
                New
              </button>
            </div>
            <div className="workerList">
              {workerDefinitions.map((worker) => (
                <button
                  type="button"
                  key={worker.id}
                  className={workerForm?.id === worker.id ? "workerListItem selectedWorker" : "workerListItem"}
                  onClick={() => {
                    setWorkerForm(worker);
                    setWorkerSaveResult("");
                  }}
                >
                  <strong>{worker.name}</strong>
                  <span>{worker.input_type} · {worker.enabled ? "enabled" : "disabled"}</span>
                </button>
              ))}
              {!workerDefinitions.length ? <p className="empty">No worker definitions yet.</p> : null}
            </div>
          </div>

          <div className="panel">
            <h2>Worker Definition</h2>
            {workerForm ? (
              <form className="workerForm" onSubmit={saveWorkerDefinition}>
                <label>
                  <span>Name</span>
                  <input value={workerForm.name || ""} onChange={(event) => updateWorkerForm("name", event.target.value)} />
                </label>
                <label>
                  <span>Description</span>
                  <input value={workerForm.description || ""} onChange={(event) => updateWorkerForm("description", event.target.value)} />
                </label>
                <label>
                  <span>Input Type</span>
                  <input value={workerForm.input_type || ""} onChange={(event) => updateWorkerForm("input_type", event.target.value)} />
                </label>
                <label>
                  <span>Model Name</span>
                  <input value={workerForm.model_name || ""} onChange={(event) => updateWorkerForm("model_name", event.target.value)} />
                </label>
                <label>
                  <span>Model Path</span>
                  <input value={workerForm.model_path || ""} onChange={(event) => updateWorkerForm("model_path", event.target.value)} />
                </label>
                <label className="checkboxLabel">
                  <input
                    type="checkbox"
                    checked={Boolean(workerForm.enabled)}
                    onChange={(event) => updateWorkerForm("enabled", event.target.checked)}
                  />
                  <span>Enabled</span>
                </label>
                <label className="wideField">
                  <span>System Prompt</span>
                  <textarea value={workerForm.system_prompt || ""} onChange={(event) => updateWorkerForm("system_prompt", event.target.value)} />
                </label>
                <label className="wideField">
                  <span>User Prompt Template</span>
                  <textarea value={workerForm.user_prompt_template || ""} onChange={(event) => updateWorkerForm("user_prompt_template", event.target.value)} />
                </label>
                <div className="recordActions">
                  <button type="submit">Save Worker</button>
                  {workerSaveResult ? <span className="saveResult">{workerSaveResult}</span> : null}
                </div>
              </form>
            ) : (
              <p className="empty">Select or create a worker definition.</p>
            )}
          </div>
        </section>
      ) : null}

      {pickerOpen ? (
        <div className="modalBackdrop" role="presentation">
          <div className="modal" role="dialog" aria-modal="true" aria-labelledby="pickerTitle">
            <div className="modalHeader">
              <div>
                <h2 id="pickerTitle">Select Target</h2>
                <p>{picker.current_path || "Loading..."}</p>
              </div>
              <button type="button" className="secondary" onClick={() => setPickerOpen(false)}>
                Close
              </button>
            </div>

            <div className="pickerToolbar">
              <button
                type="button"
                className="secondary"
                disabled={!picker.parent_path || pickerLoading}
                onClick={() => openPicker(picker.parent_path)}
              >
                Up
              </button>
              <button
                type="button"
                disabled={!picker.current_path}
                onClick={() => selectPickerPath(picker.current_path)}
              >
                Select Current Folder
              </button>
            </div>

            <div className="pickerList">
              {pickerLoading ? <p className="empty">Loading...</p> : null}
              {!pickerLoading && !picker.entries.length ? (
                <p className="empty">No supported files or folders here.</p>
              ) : null}
              {picker.entries.map((entry) => (
                <div className="pickerRow" key={entry.path}>
                  <button
                    type="button"
                    className="linkButton"
                    onClick={() => (entry.type === "directory" ? openPicker(entry.path) : selectPickerPath(entry.path))}
                  >
                    <span>{entry.type === "directory" ? "Dir" : "File"}</span>
                    {entry.name}
                  </button>
                  <button type="button" className="secondary" onClick={() => selectPickerPath(entry.path)}>
                    Select
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </main>
  );
}
