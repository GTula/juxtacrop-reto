import { useEffect, useRef, useState } from "react";
import { getCrops } from "../services/api.js";
import RotationFindings from "./RotationFindings.jsx";

function recentSeasons(date = new Date()) {
  const lastWinter = date.getMonth() >= 10 ? date.getFullYear() : date.getFullYear() - 1;
  return [lastWinter, lastWinter - 1, lastWinter - 2].flatMap((year) => [
    { id: `${year}-winter`, label: `Invierno ${year}`, type: "winter" },
    { id: `${year - 1}-summer`, label: `Verano ${year - 1}/${String(year).slice(-2)}`, type: "summer" },
  ]);
}

export default function HistoryDialog({ plot, plotCount, onClose, onSave }) {
  const dialog = useRef(null);
  const [seasons] = useState(recentSeasons);
  const [entries, setEntries] = useState(() =>
    Object.fromEntries((plot.history?.entries ?? []).map(({ season, crop }) => [season, crop])),
  );
  const [crops, setCrops] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    let active = true;
    getCrops()
      .then((catalog) => { if (active) setCrops(catalog.crops); })
      .catch((failure) => { if (active) setError(failure.message); });
    return () => {
      active = false;
      element.close();
    };
  }, []);

  const known = seasons
    .filter(({ id }) => entries[id])
    .map(({ id }) => ({ season: id, crop: entries[id] }));

  function save(allPlots) {
    onSave({ status: known.length ? "known" : "unknown", entries: known }, allPlots);
  }

  function cropName(id) {
    return crops?.find((crop) => crop.id === id)?.name ?? id;
  }

  return (
    <dialog ref={dialog} className="history-dialog" aria-labelledby="history-title" onCancel={onClose}>
      <header className="history-header">
        <div>
          <h2 id="history-title">¿Qué sembraste en {plot.name || "esta parcela"}?</h2>
          <p>Completá las últimas seis temporadas. Si no recordás un cultivo, dejá «No sé».</p>
        </div>
        <button className="tool" type="button" aria-label="Cerrar historial" onClick={onClose}>×</button>
      </header>
      <div className="history-body">
        <div className="history-seasons">
          {error && <p className="message" role="alert">No se pudo cargar el catálogo. {error}</p>}
          {!crops && !error && <p className="message" role="status">Cargando cultivos…</p>}
          {seasons.map(({ id, label, type }) => (
            <label className={`history-season ${type}`} key={id}>
              <span>{label}</span>
              <select value={entries[id] ?? ""} disabled={!crops}
                onChange={(event) => setEntries({ ...entries, [id]: event.target.value })}>
                <option value="">No sé</option>
                {entries[id] && !crops?.some((crop) => crop.id === entries[id]) && (
                  <option value={entries[id]}>{entries[id]}</option>
                )}
                {crops?.map((crop) => <option key={crop.id} value={crop.id}>{crop.name}</option>)}
              </select>
            </label>
          ))}
        </div>
        <aside className="history-preview">
          <h3>Tu rotación</h3>
          <ol>
            {[...seasons].reverse().map(({ id, label }) => (
              <li key={id} className={entries[id] ? "known" : ""} title={label}>
                {entries[id] ? cropName(entries[id]) : <abbr title="No sé">?</abbr>}
              </li>
            ))}
          </ol>
          {crops && <RotationFindings plotId={plot.id} entries={known} />}
        </aside>
      </div>
      <footer className="history-footer">
        {plotCount > 1 && (
          <button className="tool" type="button" disabled={!crops} onClick={() => save(true)}>
            Aplicar a todas las parcelas
          </button>
        )}
        <button className="save-field" type="button" disabled={!crops} onClick={() => save(false)}>Guardar historial</button>
      </footer>
    </dialog>
  );
}
