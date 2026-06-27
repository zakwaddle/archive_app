export default function GraphLinksPanel({ graph, onOpenIdea }) {
  if (!graph) {
    return null;
  }

  return (
    <div className="graphLinksPanel">
      <h4>Graph Links</h4>
      <GraphLinkSection title="Outgoing" edges={graph.outgoing || []} linkedIdField="target_id" onOpenIdea={onOpenIdea} />
      <GraphLinkSection title="Incoming" edges={graph.incoming || []} linkedIdField="source_id" onOpenIdea={onOpenIdea} />
    </div>
  );
}

function GraphLinkSection({ title, edges, linkedIdField, onOpenIdea }) {
  return (
    <div className="workerSection">
      <h4>{title}</h4>
      {edges.length ? (
        <div className="graphLinkList">
          {edges.map((edge) => (
            <button type="button" className="graphLinkItem" key={edge.id} onClick={() => onOpenIdea({ id: edge[linkedIdField] })}>
              <span>{edge.edge_type}</span>
              <strong>{edge.linked_title}</strong>
              {edge.note ? <p>{edge.note}</p> : null}
            </button>
          ))}
        </div>
      ) : (
        <p className="empty">No {title.toLowerCase()} links.</p>
      )}
    </div>
  );
}
