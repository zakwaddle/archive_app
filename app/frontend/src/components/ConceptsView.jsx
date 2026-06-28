const RELATIONSHIP_TYPES = [
  "rendering_of",
  "example_of",
  "supports",
  "develops",
  "application_of",
  "tension_with",
  "related_to"
];

export default function ConceptsView({
  concepts,
  conceptsMeta,
  selectedConcept,
  conceptForm,
  conceptSaveResult,
  onSelectConcept,
  onFormChange,
  onNewConcept,
  onSaveConcept,
  onDeleteConcept,
  onRemoveMember,
  onOpenIdea,
  onPageConcepts
}) {
  const shownStart = conceptsMeta.total ? conceptsMeta.offset + 1 : 0;
  const shownEnd = Math.min(conceptsMeta.total, conceptsMeta.offset + concepts.length);

  return (
    <section className="conceptsView">
      <div className="panel">
        <div className="panelHeader">
          <h2>Concepts</h2>
          <div className="recordActions">
            <span className="resultCount">{shownStart}-{shownEnd} of {conceptsMeta.total}</span>
            <button type="button" className="secondary" onClick={onNewConcept}>
              New
            </button>
          </div>
        </div>
        <div className="conceptList">
          {concepts.map((concept) => (
            <button
              type="button"
              className={selectedConcept?.id === concept.id ? "conceptItem selectedConceptItem" : "conceptItem"}
              key={concept.id}
              onClick={() => onSelectConcept(concept)}
            >
              <span>{concept.concept_type}</span>
              <strong>{concept.title}</strong>
              <p>{concept.description}</p>
              <small>{concept.member_count || 0} ideas · {concept.status}</small>
            </button>
          ))}
          {!concepts.length ? <p className="empty">No concepts yet.</p> : null}
        </div>
        <div className="paginationControls">
          <button type="button" className="secondary" disabled={conceptsMeta.offset <= 0} onClick={() => onPageConcepts(-1)}>
            Previous
          </button>
          <button
            type="button"
            className="secondary"
            disabled={conceptsMeta.offset + conceptsMeta.limit >= conceptsMeta.total}
            onClick={() => onPageConcepts(1)}
          >
            Next
          </button>
        </div>
      </div>

      <div className="panel">
        <h2>Concept Detail</h2>
        {conceptForm ? (
          <form className="conceptForm" onSubmit={onSaveConcept}>
            <label>
              <span>Title</span>
              <input value={conceptForm.title || ""} onChange={(event) => onFormChange("title", event.target.value)} />
            </label>
            <label>
              <span>Type</span>
              <input value={conceptForm.concept_type || ""} onChange={(event) => onFormChange("concept_type", event.target.value)} />
            </label>
            <label>
              <span>Status</span>
              <select value={conceptForm.status || "active"} onChange={(event) => onFormChange("status", event.target.value)}>
                <option value="active">active</option>
                <option value="archived">archived</option>
              </select>
            </label>
            <label className="wideField">
              <span>Description</span>
              <textarea value={conceptForm.description || ""} onChange={(event) => onFormChange("description", event.target.value)} />
            </label>
            <div className="recordActions">
              <button type="submit">Save Concept</button>
              {conceptForm.id ? (
                <button type="button" className="danger" onClick={() => onDeleteConcept(conceptForm)}>
                  Delete
                </button>
              ) : null}
              {conceptSaveResult ? <span className="saveResult">{conceptSaveResult}</span> : null}
            </div>
          </form>
        ) : (
          <p className="empty">Select or create a concept.</p>
        )}

        {selectedConcept?.members?.length ? (
          <div className="conceptMembers">
            <h3>Member Ideas</h3>
            {selectedConcept.members.map((member) => (
              <div className="conceptMember" key={member.id}>
                <div>
                  <span>{member.relationship_type}</span>
                  <button type="button" className="linkButton" onClick={() => onOpenIdea({ id: member.idea_id })}>
                    {member.idea_title}
                  </button>
                </div>
                <p>{member.short_description}</p>
                {member.document_title || member.source_path ? <small>{member.document_title || member.source_path}</small> : null}
                <div className="recordActions">
                  <button type="button" className="danger" onClick={() => onRemoveMember(member)}>
                    Remove
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : selectedConcept?.id ? (
          <p className="empty">No member ideas yet.</p>
        ) : null}
      </div>
    </section>
  );
}

export { RELATIONSHIP_TYPES };
