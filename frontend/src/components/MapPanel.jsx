import { useId, useState } from "react";

export default function MapPanel({ title, children }) {
  const [expanded, setExpanded] = useState(true);
  const contentId = useId();

  return (
    <section className="map-panel">
      <h2>
        <button
          className="panel-toggle"
          aria-expanded={expanded}
          aria-controls={contentId}
          onClick={() => setExpanded(!expanded)}
        >
          {title}
          <span aria-hidden="true">{expanded ? "−" : "+"}</span>
        </button>
      </h2>
      <div className="panel-content" id={contentId} hidden={!expanded}>
        {children}
      </div>
    </section>
  );
}
