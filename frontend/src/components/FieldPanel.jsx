import { useState } from "react";
import { areaHa } from "../utils/geometry.js";
import { formatHa } from "../utils/format.js";
import MapPanel from "./MapPanel.jsx";

export default function FieldPanel({
  field, plots, selectedId, mode, saving, saved,
  onDraw, onSplit, onClear, onSelect, onRename, onDelete, onSave, bare = false,
}) {
  const [count, setCount] = useState(3);
  const tool = (name) => (mode === name ? "tool active" : "tool");

  return (
    <Shell bare={bare} title={field && plots.length ? `Campo · ${plots.length} parcelas` : "Campo y parcelas"} autoCollapse={Boolean(field && plots.length > 0 && !mode)}>
      <div className="tools">
        <button className={tool("field")} onClick={() => onDraw("field")}>Dibujar campo</button>
        <button className={tool("plot")} onClick={() => onDraw("plot")} disabled={!field}>Dibujar parcela</button>
        <div className="tool split">
          <span>Dividir en</span>
          <select aria-label="Cantidad de parcelas" value={count} onChange={(e) => setCount(Number(e.target.value))}>
            {[2, 3, 4, 5, 6].map((n) => <option key={n}>{n}</option>)}
          </select>
          <button onClick={() => onSplit(count)} disabled={!field}>OK</button>
        </div>
        <button className="tool danger" onClick={onClear} disabled={!field && !mode}>Borrar todo</button>
      </div>

      {!field && <p className="panel-help">Presioná <b>Dibujar campo</b> y hacé clic alrededor de tu campo.</p>}
      {field && (
        <p className="summary">
          <b>{formatHa(areaHa(field))}</b> · {plots.length} {plots.length === 1 ? "parcela" : "parcelas"}
        </p>
      )}

      {plots.length > 0 && (
        <ul className="plot-list">
          {plots.map((plot) => (
            <li key={plot.id} className={plot.id === selectedId ? "active" : ""} onClick={() => onSelect(plot.id, true)}>
              <input
                aria-label="Nombre de parcela"
                value={plot.name}
                onChange={(e) => onRename(plot.id, e.target.value)}
                onClick={(e) => e.stopPropagation()}
              />
              <small>{formatHa(areaHa(plot.geometry))}</small>
              <button
                className="clear"
                aria-label={`Borrar ${plot.name}`}
                onClick={(e) => {
                  e.stopPropagation();
                  onDelete(plot.id);
                }}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}

      <button className="save-field" onClick={onSave} disabled={!field || saving || Boolean(mode)}>
        {saving ? "Validando…" : saved ? "Guardado en esta sesión" : "Validar y guardar"}
      </button>
    </Shell>
  );
}

// Sin marco cuando va dentro de un panel lateral
function Shell({ bare, children, ...props }) {
  return bare ? <>{children}</> : <MapPanel {...props}>{children}</MapPanel>;
}
