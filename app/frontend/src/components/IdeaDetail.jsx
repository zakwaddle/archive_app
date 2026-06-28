import GraphLinksPanel from "./GraphLinksPanel.jsx";

export default function IdeaDetail({
  idea,
  files,
  graph,
  concepts,
  selectedConceptId,
  scanLoading,
  scanResult,
  onOpenDocument,
  onOpenIdea,
  onScanRelated,
  onPromoteToConcept,
  onConceptSelectionChange,
  onAddToConcept
}) {
  if (!idea) {
    return (
      <div className="ideaDetail">
        <p className="empty">Select an idea to inspect its source.</p>
      </div>
    );
  }

  return (
    <div className="ideaDetail">
      <div className="ideaDetailHeader">
        <span>{idea.idea_type}</span>
        <strong>{idea.title}</strong>
      </div>
      <p>{idea.short_description}</p>
      {idea.why_it_matters ? (
        <div className="summaryBlock">
          <span>Why it matters</span>
          <p>{idea.why_it_matters}</p>
        </div>
      ) : null}
      <div className="summaryBlock">
        <span>Source excerpt</span>
        <p>{idea.source_text_excerpt}</p>
      </div>
      {idea.open_questions?.length ? (
        <div className="workerSection">
          <h4>Open Questions</h4>
          <ul>
            {idea.open_questions.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {idea.possible_related_terms?.length ? (
        <div className="workerSection">
          <h4>Related Terms</h4>
          <ul className="termList">
            {idea.possible_related_terms.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {idea.sources?.length ? (
        <div className="workerSection">
          <h4>Source</h4>
          {idea.sources.map((source) => (
            <button
              type="button"
              className="sourceLink"
              key={source.id}
              onClick={() => {
                const matchingFile = files.find((file) => file.document_id === source.document_id);
                if (matchingFile) {
                  onOpenDocument(matchingFile);
                }
              }}
            >
              {source.document_title} · chunk {source.chunk_index}
            </button>
          ))}
        </div>
      ) : null}

      <div className="workerSection">
        <h4>Concept Actions</h4>
        <div className="recordActions">
          <button type="button" onClick={() => onScanRelated(idea)} disabled={scanLoading}>
            {scanLoading ? "Scanning..." : "Scan for related ideas"}
          </button>
          <button type="button" className="secondary" onClick={() => onPromoteToConcept(idea)}>
            Promote to Concept
          </button>
        </div>
        {scanResult ? <p className="notice">{scanResult}</p> : null}
        <div className="addToConcept">
          <select
            value={selectedConceptId}
            onChange={(event) => onConceptSelectionChange(event.target.value)}
            aria-label="Existing concept"
          >
            <option value="">Select concept</option>
            {concepts.map((concept) => (
              <option value={concept.id} key={concept.id}>
                {concept.title}
              </option>
            ))}
          </select>
          <button type="button" className="secondary" onClick={() => onAddToConcept(idea)} disabled={!selectedConceptId}>
            Add to Concept
          </button>
        </div>
      </div>

      {idea.concept_memberships?.length ? (
        <div className="workerSection">
          <h4>Concept Memberships</h4>
          <div className="conceptMembershipList">
            {idea.concept_memberships.map((membership) => (
              <div className="conceptMembership" key={membership.id}>
                <span>{membership.relationship_type}</span>
                <strong>{membership.concept_title}</strong>
                {membership.note ? <p>{membership.note}</p> : null}
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {idea.relation_suggestions?.length ? (
        <div className="workerSection">
          <h4>Relation Suggestions</h4>
          <div className="graphLinkList">
            {idea.relation_suggestions.map((suggestion) => {
              const linkedId = suggestion.source_idea_id === idea.id ? suggestion.target_idea_id : suggestion.source_idea_id;
              const linkedTitle = suggestion.source_idea_id === idea.id ? suggestion.target_title : suggestion.source_title;
              const label =
                suggestion.suggested_edge_type === "possible_duplicate"
                  ? "possible same underlying concept"
                  : suggestion.suggested_edge_type;
              return (
                <button type="button" className="graphLinkItem" key={suggestion.id} onClick={() => onOpenIdea({ id: linkedId })}>
                  <span>{label}</span>
                  <strong>{linkedTitle}</strong>
                  {suggestion.rationale ? <p>{suggestion.rationale}</p> : null}
                  <small>{suggestion.status} · {Number(suggestion.confidence || 0).toFixed(2)}</small>
                </button>
              );
            })}
          </div>
        </div>
      ) : null}
      <GraphLinksPanel graph={graph} onOpenIdea={onOpenIdea} />
    </div>
  );
}
