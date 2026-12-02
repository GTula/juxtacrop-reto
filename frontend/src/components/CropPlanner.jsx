import { useEffect, useMemo, useState } from "react";
import { getSuitability } from "../services/api.js";

export const CROP_DRAG_TYPE = "application/x-juxtacrop-crop";

export function planningSeasons(today = new Date()) {
  const month = today.getMonth();
  const first = today.getFullYear() * 2 + Number(month >= 4) + Number(month >= 10);
  return Array.from({ length: 6 }, (_, offset) => {
    const index = first + offset;
    const year = Math.floor(index / 2);
    return index % 2
      ? { id: `${year}-summer`, name: `Verano ${year}/${year + 1}` }
      : { id: `${year}-winter`, name: `Invierno ${year}` };
  });
}

const seasonOrder = (season) => Number(season.slice(0, 4)) * 2 + Number(season.endsWith("-summer"));

export default function CropPlanner({
  field, plot, plots, seasons, season, catalog, catalogError, onRetryCatalog,
  onSeason, onSelect, onAssign, onSuggestions,
}) {
  const [irrigation, setIrrigation] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [response, setResponse] = useState(null);
  const history = JSON.stringify(plot.history?.entries ?? []);
  const earlierAssignments = JSON.stringify(Object.entries(plot.plan ?? {})
    .filter(([id]) => seasonOrder(id) < seasonOrder(season)));
  const request = useMemo(() => {
    const previous = new Map(JSON.parse(history).map(({ season, crop }) => [season, crop]));
    for (const [id, { id: crop }] of JSON.parse(earlierAssignments)) previous.set(id, crop);
    const entries = [...previous]
      .filter(([id]) => seasonOrder(id) < seasonOrder(season))
      .sort(([a], [b]) => seasonOrder(a) - seasonOrder(b))
      .slice(-6)
      .map(([season, crop]) => ({ season, crop }));

    return {
      field,
      plots: [{ id: plot.id, geometry: plot.geometry }],
      season,
      history: [{ plotId: plot.id, status: entries.length ? "known" : "unknown", entries }],
      constraints: { irrigation },
    };
  }, [field, plot.id, plot.geometry, season, history, earlierAssignments, irrigation]);

  useEffect(() => {
    let active = true;
    getSuitability(request).then(
      (result) => { if (active) setResponse({ request, attempt, ranked: result.plots[0].crops }); },
      (error) => { if (active) setResponse({ request, attempt, error: error.message }); },
    );
    return () => { active = false; };
  }, [request, attempt]);

  const current = response?.request === request && response.attempt === attempt ? response : null;
  const ranked = new Map(current?.ranked?.map((row) => [row.crop, row]));
  const names = new Map(catalog.map((crop) => [crop.id, crop.name]));
  const ordered = [...ranked.keys()].map((id) => ({ id, name: names.get(id) ?? id }))
    .concat(catalog.filter(({ id }) => !ranked.has(id)));
  const selected = plot.plan?.[season];
  const assessment = ranked.get(selected?.id);

  return (
    <div className="crop-planner">
      <label>Temporada
        <select value={season} onChange={(event) => onSeason(event.target.value)}>
          {seasons.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
        </select>
      </label>
      <label>Parcela
        <select value={plot.id} onChange={(event) => onSelect(event.target.value)}>
          {plots.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
        </select>
      </label>
      <label className="planner-irrigation">
        <input type="checkbox" checked={irrigation} onChange={(event) => setIrrigation(event.target.checked)} />
        Hay riego disponible
      </label>
      <button className="tool plans-button" onClick={onSuggestions}>Ver rotaciones sugeridas</button>
      <p>Arrastrá un cultivo al mapa o elegilo para la parcela seleccionada.</p>
      {selected && (
        <div className="planner-assignment">
          <strong>Asignado: {selected.name}</strong>
          <button className="tool" onClick={() => onAssign(plot.id, null)}>Quitar</button>
          {assessment && <p>{[...assessment.reasons, ...assessment.gaps].join(" ")}</p>}
        </div>
      )}
      {!current && <p role="status">Calculando aptitud…</p>}
      {current?.error && (
        <div role="alert">
          <p>No se pudo calcular la aptitud. {current.error}</p>
          <button className="tool" onClick={() => setAttempt(attempt + 1)}>Reintentar cálculo</button>
        </div>
      )}
      {catalogError && (
        <div role="alert">
          <p>No se pudo cargar el catálogo. {catalogError}</p>
          <button className="tool" onClick={onRetryCatalog}>Reintentar catálogo</button>
        </div>
      )}
      <ul className="planner-crops" aria-label="Cultivos por aptitud">
        {ordered.map((crop) => {
          const row = ranked.get(crop.id);
          const rating = row ? (row.fits ? `${row.score}/100` : "No encaja") : "Sin puntaje";
          return (
            <li key={crop.id}>
              <button
                type="button"
                draggable
                className={row?.light ?? ""}
                onDragStart={(event) => {
                  event.dataTransfer.setData(CROP_DRAG_TYPE, crop.id);
                  event.dataTransfer.effectAllowed = "copy";
                }}
                onClick={() => onAssign(plot.id, crop)}
                aria-pressed={selected?.id === crop.id}
              >
                <strong>{crop.name}</strong><span>{rating}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
