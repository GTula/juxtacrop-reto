import { useId, useState } from "react";

export default function MapPanel({ title, children, expanded: controlledExpanded, onToggle }) {
  const [open, setOpen] = useState(true);
  const expanded = controlledExpanded ?? open;
  const contentId = useId();

  return (
    <section className="map-panel">
      <h2>
        <button
          className="panel-toggle"
          aria-expanded={expanded}
          aria-controls={contentId}
          onClick={() => (onToggle ?? setOpen)(!expanded)}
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
