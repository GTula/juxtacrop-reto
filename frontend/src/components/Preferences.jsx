import { useState } from "react";
import CropIcon from "./CropIcon.jsx";

export const DEFAULT_PREFS = { irrigation: false, excludedCrops: [], confirmed: false };

const GROUPS = [["winter", "Invierno"], ["summer", "Verano"], ["perennial", "Pasturas"]];
// La arveja no se recomienda (sin fechas de siembra validadas para Uruguay): no tiene sentido ofrecerla
const HIDDEN = new Set(["pea"]);

/** Antes de recomendar: qué está dispuesto a sembrar el productor y si tiene riego. */
export default function Preferences({ prefs, catalog, onSave, onClose }) {
  const [draft, setDraft] = useState(prefs);
  const excluded = new Set(draft.excludedCrops);
  const crops = catalog.filter((c) => !HIDDEN.has(c.id));
  const allowed = crops.filter((c) => !excluded.has(c.id)).length;
  const set = (patch) => setDraft((d) => ({ ...d, ...patch }));
  const toggle = (id) => setDraft((d) => ({
    ...d, excludedCrops: d.excludedCrops.includes(id) ? d.excludedCrops.filter((x) => x !== id) : [...d.excludedCrops, id],
  }));

  return (
    <div className="prefs-root" role="dialog" aria-modal="true" aria-labelledby="prefsTitle">
      <section className="prefs-card">
        <header className="prefs-head">
          <div>
            <h2 id="prefsTitle">Antes de recomendar</h2>
            <p>Contanos cómo trabajás para que las rotaciones se ajusten a tu campo.</p>
          </div>
          {prefs.confirmed && <button type="button" className="sheet-close" onClick={onClose} aria-label="Cerrar">×</button>}
        </header>

        <div className="prefs-block">
          <h3>¿Qué estás dispuesto a sembrar? <small>{allowed} de {crops.length}</small></h3>
          {GROUPS.map(([season, label]) => (
            <div key={season} className="prefs-group">
              <span>{label}</span>
              <div className="prefs-chips">
                {crops.filter((c) => c.season === season).map((c) => (
                  <button key={c.id} type="button" className={`chip ${excluded.has(c.id) ? "" : "on"}`}
                    aria-pressed={!excluded.has(c.id)} onClick={() => toggle(c.id)}>
                    <CropIcon crop={c.id} size={18} />{c.name.replace(/ \(.*\)/, "")}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>

        <div className="prefs-block">
          <h3>¿Tenés riego?</h3>
          <div className="segmented">
            {[[false, "No"], [true, "Sí"]].map(([value, label]) => (
              <button key={label} type="button" className={draft.irrigation === value ? "on" : ""} onClick={() => set({ irrigation: value })}>{label}</button>
            ))}
          </div>
        </div>

        <footer className="prefs-foot">
          {allowed < 3 && <p className="muted xs">Elegí al menos 3 cultivos para poder rotar.</p>}
          <button type="button" className="btn primary" disabled={allowed < 3} onClick={() => onSave({ ...draft, confirmed: true })}>
            {prefs.confirmed ? "Actualizar rotaciones" : "Generar rotaciones"}
          </button>
        </footer>
      </section>
    </div>
  );
}
