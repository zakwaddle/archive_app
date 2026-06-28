import IdeaDetail from "./IdeaDetail.jsx";
import IdeaList from "./IdeaList.jsx";

export default function IdeasView({
  ideas,
  ideaTypes,
  ideaTypeFilter,
  ideaStatusFilter,
  ideaSearchQuery,
  ideasMeta,
  selectedIdea,
  selectedIdeaGraph,
  files,
  concepts,
  selectedConceptId,
  scanLoading,
  scanResult,
  onSearchQueryChange,
  onSearchSubmit,
  onTypeFilterChange,
  onStatusFilterChange,
  onPageIdeas,
  onSelectIdea,
  onOpenDocument,
  onScanRelated,
  onPromoteToConcept,
  onConceptSelectionChange,
  onAddToConcept
}) {
  const shownStart = ideasMeta.total ? ideasMeta.offset + 1 : 0;
  const shownEnd = Math.min(ideasMeta.total, ideasMeta.offset + ideas.length);

  return (
    <section className="ideasView">
      <div className="panel">
        <div className="panelHeader">
          <h2>Ideas</h2>
          <span className="resultCount">{shownStart}-{shownEnd} of {ideasMeta.total}</span>
        </div>
        <form className="ideaSearchForm" onSubmit={onSearchSubmit}>
          <input
            value={ideaSearchQuery}
            onChange={(event) => onSearchQueryChange(event.target.value)}
            placeholder="Search ideas"
            aria-label="Search ideas"
          />
          <button type="submit">Search</button>
        </form>
        <div className="ideaFilters">
          <select value={ideaTypeFilter} onChange={(event) => onTypeFilterChange(event.target.value)} aria-label="Filter ideas by type">
            <option value="">All types</option>
            {ideaTypes.map((ideaType) => (
              <option value={ideaType} key={ideaType}>
                {ideaType}
              </option>
            ))}
          </select>
          <select value={ideaStatusFilter} onChange={(event) => onStatusFilterChange(event.target.value)} aria-label="Filter ideas by status">
            <option value="">All statuses</option>
            <option value="candidate">candidate</option>
            <option value="accepted">accepted</option>
            <option value="rejected">rejected</option>
            <option value="developed">developed</option>
            <option value="merged">merged</option>
          </select>
        </div>
        <IdeaList ideas={ideas} selectedIdea={selectedIdea} onSelect={onSelectIdea} />
        <div className="paginationControls">
          <button type="button" className="secondary" disabled={ideasMeta.offset <= 0} onClick={() => onPageIdeas(-1)}>
            Previous
          </button>
          <button
            type="button"
            className="secondary"
            disabled={ideasMeta.offset + ideasMeta.limit >= ideasMeta.total}
            onClick={() => onPageIdeas(1)}
          >
            Next
          </button>
        </div>
      </div>

      <div className="panel">
        <h2>Idea Detail</h2>
        <IdeaDetail
          idea={selectedIdea}
          files={files}
          graph={selectedIdeaGraph}
          concepts={concepts}
          selectedConceptId={selectedConceptId}
          scanLoading={scanLoading}
          scanResult={scanResult}
          onOpenDocument={onOpenDocument}
          onOpenIdea={onSelectIdea}
          onScanRelated={onScanRelated}
          onPromoteToConcept={onPromoteToConcept}
          onConceptSelectionChange={onConceptSelectionChange}
          onAddToConcept={onAddToConcept}
        />
      </div>
    </section>
  );
}
