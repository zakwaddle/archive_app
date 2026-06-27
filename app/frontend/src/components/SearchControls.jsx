export default function SearchControls({
  searchMode,
  searchQuery,
  onModeChange,
  onQueryChange,
  onSubmit,
  onClear
}) {
  return (
    <form className="searchForm" onSubmit={onSubmit}>
      <select value={searchMode} onChange={(event) => onModeChange(event.target.value)} aria-label="Search mode">
        <option value="keyword">Keyword</option>
        <option value="semantic">Semantic</option>
      </select>
      <input
        value={searchQuery}
        onChange={(event) => onQueryChange(event.target.value)}
        placeholder="Search archive"
        aria-label="Search archive"
      />
      <button type="submit">Search</button>
      <button type="button" className="secondary" onClick={onClear}>
        Clear
      </button>
    </form>
  );
}
