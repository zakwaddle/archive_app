import GraphLinksPanel from "./GraphLinksPanel.jsx";

export default function IdeaDetail({ idea, files, graph, onOpenDocument, onOpenIdea }) {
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
      <GraphLinksPanel graph={graph} onOpenIdea={onOpenIdea} />
    </div>
  );
}
