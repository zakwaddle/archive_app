import { useState } from "react";

const EDGE_TYPES = [
  "supports",
  "contradicts",
  "develops",
  "echoes",
  "applies_to",
  "emerged_from",
  "refines",
  "reframes",
  "depends_on",
  "example_of",
  "related_to"
];

const SUGGESTED_EDGE_TYPES = [...EDGE_TYPES, "possible_duplicate"];
const CONCEPT_EDGE_TYPES = [
  "rendering_of",
  "example_of",
  "supports",
  "develops",
  "application_of",
  "tension_with",
  "related_to"
];
const VISUAL_EDGE_TYPES = Array.from(new Set([...EDGE_TYPES, ...CONCEPT_EDGE_TYPES]));
const MAP_LAYOUT = {
  width: 1100,
  height: 620,
  minRadius: 120,
  radiusRange: 230,
  ringJitter: 42,
  labelMaxLength: 34
};

function suggestionLabel(edgeType) {
  return edgeType === "possible_duplicate" ? "possible same underlying concept" : edgeType;
}

export default function GraphView({
  ideas,
  concepts,
  edges,
  edgesMeta,
  suggestions,
  suggestionsMeta,
  visualGraph,
  visualFilters,
  visualLoading,
  edgeTypeFilter,
  suggestionStatusFilter,
  graphForm,
  graphSaveResult,
  suggestionResult,
  suggestionLoading,
  onFilterChange,
  onVisualFilterChange,
  onRefreshVisual,
  onSuggestionStatusFilterChange,
  onPageEdges,
  onPageSuggestions,
  onFormChange,
  onSubmit,
  onEdit,
  onDelete,
  onOpenIdea,
  onOpenConcept,
  onSuggestRelations,
  onUpdateSuggestion,
  onAcceptSuggestion,
  onRejectSuggestion
}) {
  const [activeSubview, setActiveSubview] = useState("visual");
  const filteredEdges = edgeTypeFilter ? edges.filter((edge) => edge.edge_type === edgeTypeFilter) : edges;
  const filteredSuggestions = suggestionStatusFilter
    ? suggestions.filter((suggestion) => suggestion.status === suggestionStatusFilter)
    : suggestions;
  const edgeStart = edgesMeta.total ? edgesMeta.offset + 1 : 0;
  const edgeEnd = Math.min(edgesMeta.total, edgesMeta.offset + filteredEdges.length);
  const suggestionStart = suggestionsMeta.total ? suggestionsMeta.offset + 1 : 0;
  const suggestionEnd = Math.min(suggestionsMeta.total, suggestionsMeta.offset + filteredSuggestions.length);

  return (
    <section className="graphView">
      <div className="graphSubnav widePanel">
        {[
          ["visual", "Visual graph"],
          ["edges", "Edges"],
          ["suggestions", "Suggestions"]
        ].map(([view, label]) => (
          <button
            type="button"
            className={activeSubview === view ? "activeTab" : "secondary"}
            onClick={() => setActiveSubview(view)}
            key={view}
          >
            {label}
          </button>
        ))}
      </div>

      {activeSubview === "visual" ? (
      <div className="panel widePanel">
        <div className="panelHeader">
          <div>
            <h2>Pressure Map</h2>
            <span className="resultCount">
              {visualGraph.nodes.length} nodes · {visualGraph.edges.length} links
            </span>
          </div>
          <button type="button" className="secondary" onClick={onRefreshVisual} disabled={visualLoading}>
            {visualLoading ? "Loading..." : "Refresh Map"}
          </button>
        </div>
        <div className="visualControls">
          <label>
            <span>Node Type</span>
            <select value={visualFilters.node_type} onChange={(event) => onVisualFilterChange("node_type", event.target.value)}>
              <option value="">All nodes</option>
              <option value="idea">Ideas</option>
              <option value="concept">Concepts</option>
            </select>
          </label>
          <label>
            <span>Edge Type</span>
            <select value={visualFilters.edge_type} onChange={(event) => onVisualFilterChange("edge_type", event.target.value)}>
              <option value="">All links</option>
              {VISUAL_EDGE_TYPES.map((edgeType) => (
                <option value={edgeType} key={edgeType}>
                  {edgeType}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Focus</span>
            <select
              value={visualFilters.focus_type && visualFilters.focus_id ? `${visualFilters.focus_type}:${visualFilters.focus_id}` : ""}
              onChange={(event) => {
                const value = event.target.value;
                if (!value) {
                  onVisualFilterChange("focus", "");
                  return;
                }
                const [focusType, focusId] = value.split(":");
                onVisualFilterChange("focus", { focus_type: focusType, focus_id: focusId });
              }}
            >
              <option value="">No focus</option>
              <optgroup label="Ideas">
                {ideas.map((idea) => (
                  <option value={`idea:${idea.id}`} key={`idea:${idea.id}`}>
                    {idea.title}
                  </option>
                ))}
              </optgroup>
              <optgroup label="Concepts">
                {concepts.map((concept) => (
                  <option value={`concept:${concept.id}`} key={`concept:${concept.id}`}>
                    {concept.title}
                  </option>
                ))}
              </optgroup>
            </select>
          </label>
          <label>
            <span>Depth</span>
            <select value={visualFilters.depth} onChange={(event) => onVisualFilterChange("depth", event.target.value)}>
              <option value="0">0</option>
              <option value="1">1</option>
              <option value="2">2</option>
            </select>
          </label>
          <label>
            <span>Limit</span>
            <input
              type="number"
              min="10"
              max="500"
              step="10"
              value={visualFilters.limit}
              onChange={(event) => onVisualFilterChange("limit", event.target.value)}
            />
          </label>
        </div>
        <PressureMap graph={visualGraph} onOpenIdea={onOpenIdea} onOpenConcept={onOpenConcept} />
      </div>
      ) : null}

      {activeSubview === "edges" ? (
      <>
      <div className="panel">
        <div className="panelHeader">
          <h2>Graph</h2>
          <span className="resultCount">{filteredEdges.length} edges</span>
        </div>

        <form className="graphForm" onSubmit={onSubmit}>
          <label>
            <span>Source Idea</span>
            <select value={graphForm.source_id} onChange={(event) => onFormChange("source_id", event.target.value)}>
              <option value="">Select source</option>
              {ideas.map((idea) => (
                <option value={idea.id} key={idea.id}>
                  {idea.title}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Target Idea</span>
            <select value={graphForm.target_id} onChange={(event) => onFormChange("target_id", event.target.value)}>
              <option value="">Select target</option>
              {ideas.map((idea) => (
                <option value={idea.id} key={idea.id}>
                  {idea.title}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Relationship</span>
            <select value={graphForm.edge_type} onChange={(event) => onFormChange("edge_type", event.target.value)}>
              {EDGE_TYPES.map((edgeType) => (
                <option value={edgeType} key={edgeType}>
                  {edgeType}
                </option>
              ))}
            </select>
          </label>
          <label>
            <span>Confidence</span>
            <input
              type="number"
              min="0"
              max="1"
              step="0.05"
              value={graphForm.confidence}
              onChange={(event) => onFormChange("confidence", event.target.value)}
            />
          </label>
          <label className="wideField">
            <span>Note</span>
            <textarea value={graphForm.note} onChange={(event) => onFormChange("note", event.target.value)} />
          </label>
          <div className="recordActions">
            <button type="submit">{graphForm.id ? "Update Edge" : "Create Edge"}</button>
            {graphForm.id ? (
              <button type="button" className="secondary" onClick={() => onFormChange("reset", "")}>
                New Edge
              </button>
            ) : null}
            {graphSaveResult ? <span className="saveResult">{graphSaveResult}</span> : null}
          </div>
        </form>
      </div>

      <div className="panel">
        <div className="panelHeader">
          <h2>Edges</h2>
          <div className="recordActions">
            <span className="resultCount">{edgeStart}-{edgeEnd} of {edgesMeta.total}</span>
            <select value={edgeTypeFilter} onChange={(event) => onFilterChange(event.target.value)} aria-label="Filter graph edges">
              <option value="">All edge types</option>
              {EDGE_TYPES.map((edgeType) => (
                <option value={edgeType} key={edgeType}>
                  {edgeType}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div className="graphEdgeList">
          {filteredEdges.map((edge) => (
            <div className="graphEdge" key={edge.id}>
              <div className="graphEdgeTopline">
                <button type="button" className="linkButton" onClick={() => onOpenIdea({ id: edge.source_id })}>
                  {edge.source_title || `Idea ${edge.source_id}`}
                </button>
                <span>{edge.edge_type}</span>
                <button type="button" className="linkButton" onClick={() => onOpenIdea({ id: edge.target_id })}>
                  {edge.target_title || `Idea ${edge.target_id}`}
                </button>
              </div>
              {edge.note ? <p>{edge.note}</p> : null}
              <small>confidence {Number(edge.confidence).toFixed(2)}</small>
              <div className="recordActions">
                <button type="button" className="secondary" onClick={() => onEdit(edge)}>
                  Edit
                </button>
                <button type="button" className="danger" onClick={() => onDelete(edge.id)}>
                  Delete
                </button>
              </div>
            </div>
          ))}
          {!filteredEdges.length ? <p className="empty">No graph edges yet.</p> : null}
        </div>
        <div className="paginationControls">
          <button type="button" className="secondary" disabled={edgesMeta.offset <= 0} onClick={() => onPageEdges(-1)}>
            Previous
          </button>
          <button
            type="button"
            className="secondary"
            disabled={edgesMeta.offset + edgesMeta.limit >= edgesMeta.total}
            onClick={() => onPageEdges(1)}
          >
            Next
          </button>
        </div>
      </div>
      </>
      ) : null}

      {activeSubview === "suggestions" ? (
      <div className="panel widePanel">
        <div className="panelHeader">
          <div>
            <h2>Relation Suggestions</h2>
            <span className="resultCount">{suggestionStart}-{suggestionEnd} of {suggestionsMeta.total}</span>
          </div>
          <div className="recordActions">
            <button type="button" onClick={() => onSuggestRelations("all")} disabled={suggestionLoading}>
              {suggestionLoading ? "Suggesting..." : "Suggest All"}
            </button>
            <select
              value={suggestionStatusFilter}
              onChange={(event) => onSuggestionStatusFilterChange(event.target.value)}
              aria-label="Filter relation suggestions by status"
            >
              <option value="">All statuses</option>
              <option value="candidate">candidate</option>
              <option value="accepted">accepted</option>
              <option value="rejected">rejected</option>
              <option value="ignored">ignored</option>
            </select>
          </div>
        </div>
        {suggestionResult ? <p className="notice">{suggestionResult}</p> : null}
        <div className="suggestionList">
          {filteredSuggestions.map((suggestion) => (
            <div className="relationSuggestion" key={suggestion.id}>
              <div className="graphEdgeTopline">
                <button type="button" className="linkButton" onClick={() => onOpenIdea({ id: suggestion.source_idea_id })}>
                  {suggestion.source_title || `Idea ${suggestion.source_idea_id}`}
                </button>
                <select
                  value={suggestion.suggested_edge_type}
                  onChange={(event) => onUpdateSuggestion(suggestion.id, { suggested_edge_type: event.target.value })}
                  aria-label="Suggested edge type"
                >
                  {SUGGESTED_EDGE_TYPES.map((edgeType) => (
                    <option value={edgeType} key={edgeType}>
                      {suggestionLabel(edgeType)}
                    </option>
                  ))}
                </select>
                <button type="button" className="linkButton" onClick={() => onOpenIdea({ id: suggestion.target_idea_id })}>
                  {suggestion.target_title || `Idea ${suggestion.target_idea_id}`}
                </button>
              </div>
              <div className="suggestionDescriptions">
                <p>{suggestion.source_short_description}</p>
                <p>{suggestion.target_short_description}</p>
              </div>
              <label className="wideField">
                <span>Rationale</span>
                <textarea
                  defaultValue={suggestion.rationale}
                  onBlur={(event) => onUpdateSuggestion(suggestion.id, { rationale: event.target.value })}
                />
              </label>
              <div className="recordActions">
                <label className="compactField">
                  <span>Confidence</span>
                  <input
                    type="number"
                    min="0"
                    max="1"
                    step="0.05"
                    defaultValue={suggestion.confidence}
                    onBlur={(event) => onUpdateSuggestion(suggestion.id, { confidence: Number(event.target.value) })}
                  />
                </label>
                <span className={`statusPill ${suggestion.status}`}>{suggestion.status}</span>
                <button
                  type="button"
                  onClick={() => onAcceptSuggestion(suggestion, suggestion.suggested_edge_type)}
                  disabled={suggestion.status === "accepted"}
                >
                  Accept
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => onUpdateSuggestion(suggestion.id, { status: "ignored" })}
                  disabled={suggestion.status === "ignored"}
                >
                  Ignore
                </button>
                <button
                  type="button"
                  className="danger"
                  onClick={() => onRejectSuggestion(suggestion)}
                  disabled={suggestion.status === "rejected"}
                >
                  Reject
                </button>
              </div>
            </div>
          ))}
          {!filteredSuggestions.length ? <p className="empty">No relation suggestions for this filter.</p> : null}
        </div>
        <div className="paginationControls">
          <button type="button" className="secondary" disabled={suggestionsMeta.offset <= 0} onClick={() => onPageSuggestions(-1)}>
            Previous
          </button>
          <button
            type="button"
            className="secondary"
            disabled={suggestionsMeta.offset + suggestionsMeta.limit >= suggestionsMeta.total}
            onClick={() => onPageSuggestions(1)}
          >
            Next
          </button>
        </div>
      </div>
      ) : null}
    </section>
  );
}

function PressureMap({ graph, onOpenIdea, onOpenConcept }) {
  const width = MAP_LAYOUT.width;
  const height = MAP_LAYOUT.height;
  const centerX = width / 2;
  const centerY = height / 2;
  const nodes = graph.nodes || [];
  const edges = graph.edges || [];
  const maxConnections = Math.max(1, ...nodes.map((node) => node.connection_count || 0));
  const positions = new Map();

  nodes.forEach((node, index) => {
    const pressureRank = (node.connection_count || 0) / maxConnections;
    const radius = MAP_LAYOUT.minRadius + (1 - pressureRank) * MAP_LAYOUT.radiusRange + (index % 4) * MAP_LAYOUT.ringJitter;
    const angle = (index / Math.max(1, nodes.length)) * Math.PI * 2 - Math.PI / 2;
    positions.set(node.id, {
      x: centerX + Math.cos(angle) * radius,
      y: centerY + Math.sin(angle) * radius,
      r: 10 + pressureRank * 16 + (node.type === "concept" ? 4 : 0)
    });
  });

  const topConnected = graph.metadata?.top_connected || [];
  const isolated = graph.metadata?.isolated_nodes || 0;

  return (
    <div className="pressureMapLayout">
      <div className="pressureMapCanvas">
        <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Idea and concept graph visualization">
          <rect className="mapBackground" x="0" y="0" width={width} height={height} />
          {edges.map((edge) => {
            const source = positions.get(edge.source);
            const target = positions.get(edge.target);
            if (!source || !target) {
              return null;
            }
            const midX = (source.x + target.x) / 2;
            const midY = (source.y + target.y) / 2;
            return (
              <g key={edge.id} className={edge.id.startsWith("concept_member") ? "conceptMapEdge" : "ideaMapEdge"}>
                <line x1={source.x} y1={source.y} x2={target.x} y2={target.y} />
                <text x={midX} y={midY}>{edge.label}</text>
              </g>
            );
          })}
          {nodes.map((node) => {
            const position = positions.get(node.id);
            if (!position) {
              return null;
            }
            const label = node.label.length > MAP_LAYOUT.labelMaxLength ? `${node.label.slice(0, MAP_LAYOUT.labelMaxLength - 3)}...` : node.label;
            return (
              <g
                key={node.id}
                className={node.type === "concept" ? "conceptMapNode" : "ideaMapNode"}
                onClick={() => {
                  if (node.type === "concept") {
                    onOpenConcept({ id: node.raw_id });
                  } else {
                    onOpenIdea({ id: node.raw_id });
                  }
                }}
                role="button"
                tabIndex="0"
              >
                <circle cx={position.x} cy={position.y} r={position.r} />
                <text x={position.x} y={position.y + position.r + 15}>{label}</text>
                <text className="pressureCount" x={position.x} y={position.y + 4}>{node.connection_count || 0}</text>
              </g>
            );
          })}
        </svg>
        {!nodes.length ? <p className="empty">No visual graph data for this filter.</p> : null}
      </div>
      <aside className="pressureSidebar">
        <h3>High Pressure</h3>
        <div className="pressureList">
          {topConnected.map((node) => (
            <button
              type="button"
              className="pressureItem"
              key={node.id}
              onClick={() => (node.type === "concept" ? onOpenConcept({ id: node.raw_id }) : onOpenIdea({ id: node.raw_id }))}
            >
              <span>{node.type}</span>
              <strong>{node.title}</strong>
              <small>{node.connection_count} connections</small>
            </button>
          ))}
          {!topConnected.length ? <p className="empty">No connected nodes yet.</p> : null}
        </div>
        <div className="pressureSummary">
          <span>Isolated nodes</span>
          <strong>{isolated}</strong>
        </div>
      </aside>
    </div>
  );
}

export { EDGE_TYPES, SUGGESTED_EDGE_TYPES, VISUAL_EDGE_TYPES };
