import { useEffect, useRef, useState } from "react";
import { getCrops, suggestRotations } from "../services/api.js";

const PLANTING = {
  winter: "invierno",
  first: "de primera",
  second: "de segunda",
  cover: "cobertura",
  pasture: "pastura",
};
const TEXTURE = { light: "arenoso", medium: "franco", heavy: "arcilloso", organic: "orgánico" };
const LIGHT = { green: "Buena", yellow: "Regular", red: "Baja" };

function seasonLabel(season) {
  const [year, kind] = season.split("-");
  return kind === "summer" ? `Ver ${year.slice(-2)}/${String(Number(year) + 1).slice(-2)}` : `Inv ${year.slice(-2)}`;
}

function longSeasonLabel(season) {
  const [year, kind] = season.split("-");
  return kind === "summer" ? `verano ${year}/${String(Number(year) + 1).slice(-2)}` : `invierno ${year}`;
}

/** Rotaciones sugeridas para una parcela: hasta 3 planes de 3 años. */
export default function RotationPlansDialog({ field, plot, onClose }) {
  const dialog = useRef(null);
  const [result, setResult] = useState(null);
  const [names, setNames] = useState({});
  const [error, setError] = useState("");

  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    let active = true;
    const history = plot.history ?? { plotId: plot.id, status: "unknown", entries: [] };
    Promise.all([
      suggestRotations({ field, plots: [{ id: plot.id, geometry: plot.geometry }], history: [history] }),
      getCrops(),
    ])
      .then(([suggestions, catalog]) => {
        if (!active) return;
        setNames(Object.fromEntries(catalog.crops.map((crop) => [crop.id, crop.name.replace(/ \(.*\)/, "")])));
        setResult(suggestions);
      })
      .catch((failure) => { if (active) setError(failure.message); });
    return () => {
      active = false;
      element.close();
    };
  }, [field, plot]);

  const plotResult = result?.plots[0];
  const site = plotResult?.site;

  return (
    <dialog ref={dialog} className="history-dialog plans-dialog" aria-labelledby="plans-title" onCancel={onClose}>
      <header className="history-header">
        <div>
          <h2 id="plans-title">Rotaciones sugeridas para {plot.name || "esta parcela"}</h2>
          <p>
            {result
              ? `Próximos 3 años, desde el ${longSeasonLabel(result.startSeason)}.`
              : "Próximos 3 años, según el clima, el suelo y lo que sembraste antes."}
            {!plot.history && " Sin historial cargado: las recomendaciones son menos precisas."}
          </p>
        </div>
        <button className="tool" type="button" aria-label="Cerrar" onClick={onClose}>×</button>
      </header>

      <div className="plans-body">
        {error && <p className="message" role="alert">No se pudieron calcular las rotaciones. {error}</p>}
        {!result && !error && (
          <p className="plans-loading" role="status">Analizando el clima, el suelo y la pendiente de la parcela…</p>
        )}

        {site && (
          <ul className="site-chips" aria-label="Datos de la parcela">
            {site.soil && <li>Suelo {TEXTURE[site.soil.texture]} · {site.soil.clay.toFixed(0)} % arcilla</li>}
            {site.soil && <li>pH {site.soil.ph}</li>}
            {site.slope != null && <li>Pendiente {site.slope} %</li>}
            {site.coneat?.index != null && <li>CONEAT {site.coneat.index}{site.coneat.group ? ` · grupo ${site.coneat.group}` : ""}</li>}
          </ul>
        )}

        {plotResult?.alternatives.length === 0 && (
          <p className="message">No se encontró ninguna rotación posible para esta parcela.</p>
        )}

        {plotResult?.alternatives.map((alt, index) => (
          <article key={alt.id} className={`plan-card ${alt.light}`}>
            <header className="plan-head">
              <div>
                <span className="plan-rank">{index === 0 ? "⭐ Mejor opción" : `Opción ${index + 1}`}</span>
                <h3>{alt.assignments.map((a) => names[a.crop] ?? a.crop)
                  .filter((name, i, all) => all.indexOf(name) === i).join(" → ")}</h3>
              </div>
              <div className={`plan-score ${alt.light}`} title={`Aptitud ${LIGHT[alt.light].toLowerCase()}`}>
                <strong>{alt.score}</strong><small>/100</small>
              </div>
            </header>

            <ol className="plan-timeline">
              {alt.assignments.map((a) => (
                <li key={a.season} className={`${a.season.endsWith("summer") ? "summer" : "winter"} ${a.planting}`}>
                  <small>{seasonLabel(a.season)}</small>
                  <strong>{names[a.crop] ?? a.crop}</strong>
                  <span>{PLANTING[a.planting]}</span>
                </li>
              ))}
            </ol>

            <p className="plan-reason">{alt.reason}</p>
            {(alt.benefits.length > 0 || alt.risks.length > 0) && (
              <ul className="plan-notes">
                {alt.benefits.map((text) => <li key={text} className="positive">✅ {text}</li>)}
                {alt.risks.map((text) => <li key={text} className="warning">⚠️ {text}</li>)}
              </ul>
            )}

            <details className="plan-why">
              <summary>¿Por qué este puntaje?</summary>
              <ul>
                {alt.evidence.map((e) => (
                  <li key={e.statement}><span>{e.statement}</span><strong>{e.value}</strong></li>
                ))}
              </ul>
              <small>Cada temporada se puntúa con el clima (lluvia de NASA POWER, temperatura de ERA5), el suelo (SoilGrids) y los rangos de cada
                cultivo (FAO EcoCrop), más las reglas de rotación.</small>
              {alt.gaps.length > 0 && (
                <>
                  <h4>Lo que no sabemos</h4>
                  <ul className="plan-gaps">{alt.gaps.map((gap) => <li key={gap}>{gap}</li>)}</ul>
                </>
              )}
            </details>
          </article>
        ))}

        {site?.notes.length > 0 && (
          <ul className="plan-gaps site-notes">{site.notes.map((note) => <li key={note}>{note}</li>)}</ul>
        )}
      </div>

      <footer className="history-footer">
        <p className="rotation-note">Orientación general basada en datos públicos y bibliografía; no reemplaza el consejo de un agrónomo.</p>
        <button className="save-field" type="button" onClick={onClose}>Cerrar</button>
      </footer>
    </dialog>
  );
}
