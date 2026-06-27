export default function WorkerRunsPanel({ runs = [] }) {
  return (
    <div className="workerOutputs">
      <h3>Worker Output</h3>
      {runs.length ? (
        runs.map((run) => (
          <div className="workerRun" key={run.id}>
            <div className="workerRunHeader">
              <strong>{run.worker_name}</strong>
              <span>{run.status}</span>
            </div>
            <small>{run.model_name} · {run.finished_at}</small>
            {run.error_message ? <p className="workerError">{run.error_message}</p> : null}
            {run.output_json?.summary ? (
              <div className="summaryBlock">
                <span>Summary</span>
                <p>{run.output_json.summary}</p>
              </div>
            ) : run.output_text ? (
              <pre className="workerText">{run.output_text}</pre>
            ) : null}
            {run.output_json?.key_ideas?.length ? (
              <div className="workerSection">
                <h4>Key Ideas</h4>
                <ul>
                  {run.output_json.key_ideas.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              </div>
            ) : null}
            {run.output_json?.notable_terms?.length ? (
              <div className="workerSection">
                <h4>Notable Terms</h4>
                <ul className="termList">
                  {run.output_json.notable_terms.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              </div>
            ) : null}
            {run.output_json?.open_questions?.length ? (
              <div className="workerSection">
                <h4>Open Questions</h4>
                <ul>
                  {run.output_json.open_questions.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              </div>
            ) : null}
            {run.output_json?.possible_related_concepts?.length ? (
              <div className="workerSection">
                <h4>Related Concepts</h4>
                <ul className="termList">
                  {run.output_json.possible_related_concepts.map((item, index) => (
                    <li key={index}>{item}</li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        ))
      ) : (
        <p className="empty">No worker output saved for this document yet.</p>
      )}
    </div>
  );
}
