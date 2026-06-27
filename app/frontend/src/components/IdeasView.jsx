import IdeaDetail from "./IdeaDetail.jsx";
import IdeaList from "./IdeaList.jsx";

export default function IdeasView({
  ideas,
  ideaTypes,
  ideaTypeFilter,
  ideaStatusFilter,
  selectedIdea,
  selectedIdeaGraph,
  files,
  onTypeFilterChange,
  onStatusFilterChange,
  onSelectIdea,
  onOpenDocument
}) {
  const filteredIdeas = ideas.filter((idea) => {
    if (ideaTypeFilter && idea.idea_type !== ideaTypeFilter) {
      return false;
    }
    if (ideaStatusFilter && idea.status !== ideaStatusFilter) {
      return false;
    }
    return true;
  });

  return (
    <section className="ideasView">
      <div className="panel">
        <div className="panelHeader">
          <h2>Ideas</h2>
          <span className="resultCount">{filteredIdeas.length} shown</span>
        </div>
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
        <IdeaList ideas={filteredIdeas} selectedIdea={selectedIdea} onSelect={onSelectIdea} />
      </div>

      <div className="panel">
        <h2>Idea Detail</h2>
        <IdeaDetail
          idea={selectedIdea}
          files={files}
          graph={selectedIdeaGraph}
          onOpenDocument={onOpenDocument}
          onOpenIdea={onSelectIdea}
        />
      </div>
    </section>
  );
}
