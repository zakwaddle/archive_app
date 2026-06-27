export default function IdeaList({ ideas, selectedIdea, onSelect }) {
  return (
    <div className="ideaList">
      {ideas.map((idea) => (
        <button
          type="button"
          className={selectedIdea?.id === idea.id ? "ideaItem selectedIdeaItem" : "ideaItem"}
          key={idea.id}
          onClick={() => onSelect(idea)}
        >
          <div>
            <span>{idea.idea_type}</span>
            <em>{idea.status}</em>
            {typeof idea.confidence === "number" ? <em>{idea.confidence.toFixed(2)}</em> : null}
          </div>
          <strong>{idea.title}</strong>
          <p>{idea.short_description}</p>
          {idea.source_text_excerpt ? <small>{idea.source_text_excerpt}</small> : null}
          {idea.document_title || idea.source_path ? (
            <small>{idea.document_title || idea.source_path}</small>
          ) : null}
        </button>
      ))}
      {!ideas.length ? <p className="empty">No ideas match these filters.</p> : null}
    </div>
  );
}
