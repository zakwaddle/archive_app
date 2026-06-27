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

export default function GraphView({
  ideas,
  edges,
  suggestions,
  edgeTypeFilter,
  suggestionStatusFilter,
  graphForm,
  graphSaveResult,
  suggestionResult,
  suggestionLoading,
  onFilterChange,
  onSuggestionStatusFilterChange,
  onFormChange,
  onSubmit,
  onEdit,
  onDelete,
  onOpenIdea,
  onSuggestRelations,
  onUpdateSuggestion,
  onAcceptSuggestion,
  onRejectSuggestion
}) {
  const filteredEdges = edgeTypeFilter ? edges.filter((edge) => edge.edge_type === edgeTypeFilter) : edges;
  const filteredSuggestions = suggestionStatusFilter
    ? suggestions.filter((suggestion) => suggestion.status === suggestionStatusFilter)
    : suggestions;

  return (
    <section className="graphView">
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
          <select value={edgeTypeFilter} onChange={(event) => onFilterChange(event.target.value)} aria-label="Filter graph edges">
            <option value="">All edge types</option>
            {EDGE_TYPES.map((edgeType) => (
              <option value={edgeType} key={edgeType}>
                {edgeType}
              </option>
            ))}
          </select>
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
      </div>

      <div className="panel widePanel">
        <div className="panelHeader">
          <div>
            <h2>Relation Suggestions</h2>
            <span className="resultCount">{filteredSuggestions.length} shown</span>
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
                      {edgeType}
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
      </div>
    </section>
  );
}

export { EDGE_TYPES, SUGGESTED_EDGE_TYPES };
