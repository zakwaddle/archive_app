export default function Nav({ activeView, onChange }) {
  const views = [
    ["sources", "Sources"],
    ["documents", "Documents"],
    ["ideas", "Ideas"],
    ["graph", "Graph"],
    ["workers", "Workers"]
  ];

  return (
    <nav className="tabs" aria-label="Main views">
      {views.map(([view, label]) => (
        <button
          type="button"
          className={activeView === view ? "activeTab" : "secondary"}
          onClick={() => onChange(view)}
          key={view}
        >
          {label}
        </button>
      ))}
    </nav>
  );
}
