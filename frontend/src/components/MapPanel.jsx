import { useEffect, useId, useState } from "react";

/** Panel plegable con el estilo de la demo (pane). */
export default function MapPanel({ title, children, expanded: controlledExpanded, onToggle, autoCollapse = false, grow = false, id }) {
  const [open, setOpen] = useState(!autoCollapse);
  // Se pliega solo cuando ya cumplió su función (por ejemplo, campo y parcelas listos)
  useEffect(() => { if (autoCollapse) setOpen(false); }, [autoCollapse]);
  const expanded = controlledExpanded ?? open;
  const contentId = useId();

  return (
    <section className={`pane ${grow && expanded ? "grow" : ""} ${expanded ? "" : "min"}`} id={id}>
      <header className="pane-head">
        <h3>{title}</h3>
        <button className="pane-min" aria-expanded={expanded} aria-controls={contentId}
          title={expanded ? "Minimizar" : "Expandir"} onClick={() => (onToggle ?? setOpen)(!expanded)}>
          {expanded ? "–" : "+"}
        </button>
      </header>
      <div className="pane-body" id={contentId}>{children}</div>
    </section>
  );
}
