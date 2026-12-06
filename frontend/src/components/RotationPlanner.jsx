import { useEffect, useRef, useState } from "react";
import { checkPlan, suggestRotations } from "../services/api.js";
import { cropStyle } from "../utils/crops.js";
import CropIcon from "./CropIcon.jsx";

export const CROP_DRAG_TYPE = "application/x-juxtacrop-crop";

/** Las 6 temporadas (3 años) que todavía se pueden planificar, desde hoy. */
export function planningSeasons(today = new Date()) {
  const month = today.getMonth();
  const first = today.getFullYear() * 2 + Number(month >= 4) + Number(month >= 10);
  return Array.from({ length: 6 }, (_, offset) => seasonFromIndex(first + offset));
}

export function seasonFromIndex(index) {
  const year = Math.floor(index / 2);
  const yy = (y) => String(y).slice(-2);
  return index % 2
    ? { id: `${year}-summer`, name: `Verano ${year}/${yy(year + 1)}`, short: `Ver ${yy(year)}/${yy(year + 1)}`, kind: "summer" }
    : { id: `${year}-winter`, name: `Invierno ${year}`, short: `Inv ${yy(year)}`, kind: "winter" };
}

export const seasonIndex = (id) => Number(id.slice(0, 4)) * 2 + Number(id.endsWith("-summer"));
const TONE = { alert: "bad", warning: "warn", info: "info", positive: "good" };

// Escenarios de lluvia (7.1). El puntaje principal ya es el del año normal.
export const YEARS = [["dry", "Seco"], ["normal", "Normal"], ["wet", "Húmedo"]];
/** Puntaje de un cultivo (o de un plan) en el escenario elegido. */
export function scoreIn(row, year) {
  if (!row || year === "normal") return row?.score ?? null;
  const value = row.scenarios?.[year];
  return typeof value === "number" ? value : value?.score ?? row.score;
}
const historyOf = (plot) => plot.history ?? { plotId: plot.id, status: "unknown", entries: [] };

export function summary(row) {
  if (!row.fits) return row.reasons[0];
  const parts = [`Clima ${row.climate.score}`];
  if (row.soil) parts.push(`Suelo ${row.soil.score}`);
  const finding = row.rotation?.findings[0];
  if (finding) parts.push(finding.title);
  return parts.join(" · ");
}

export const dragCrop = (id) => (event) => {
  event.dataTransfer.setData(CROP_DRAG_TYPE, id);
  event.dataTransfer.effectAllowed = "copy";
  document.body.classList.add("is-dragging");
};
export const endDrag = () => document.body.classList.remove("is-dragging");

/**
 * Datos del plan de todo el campo: recomendaciones (una consulta para todas las parcelas)
 * y evaluación de cada parcela, que se recalcula con cada cambio.
 */
export function usePlanning({ field, plots, seasons, prefs, onApply, notify }) {
  const { irrigation } = prefs;
  const prefsKey = JSON.stringify([prefs.irrigation, [...prefs.excludedCrops].sort()]);
  const lastPrefs = useRef(null);
  const [suggestions, setSuggestions] = useState(null);
  const [checks, setChecks] = useState({});
  const historiesKey = JSON.stringify(plots.map((p) => [p.id, historyOf(p).entries]));
  const plansKey = JSON.stringify(plots.map((p) => [p.id, seasons.map((s) => p.plan?.[s.id]?.id ?? null)]));

  useEffect(() => {
    if (!field || !plots.length || !prefs.confirmed) return undefined;
    let active = true;
    const prefsChanged = lastPrefs.current !== null && lastPrefs.current !== prefsKey;
    lastPrefs.current = prefsKey;
    setSuggestions(null);
    suggestRotations({
      field, plots: plots.map((p) => ({ id: p.id, geometry: p.geometry })), history: plots.map(historyOf),
      startSeason: seasons[0].id,
      constraints: { irrigation, excludedCrops: prefs.excludedCrops },
    }).then((result) => {
      if (!active) return;
      const byPlot = Object.fromEntries(result.plots.map((p) => [p.plotId, p.alternatives]));
      setSuggestions({ byPlot });
      // Las parcelas vacías o con una rotación recomendada se actualizan; los planes propios no se tocan
      const update = plots.filter((p) => byPlot[p.id]?.[0] && (!Object.keys(p.plan ?? {}).length || p.planSource !== "custom"));
      update.forEach((p) => onApply(p.id, byPlot[p.id].find((a) => a.id === p.planSource) ?? byPlot[p.id][0]));
      if (prefsChanged) notify("Rotaciones actualizadas con tus preferencias.");
      else if (plots.some((p) => !Object.keys(p.plan ?? {}).length)) notify("Cargamos la rotación recomendada en cada parcela.");
    }).catch((error) => { if (active) setSuggestions({ error: error.message }); });
    return () => { active = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [historiesKey, prefsKey, prefs.confirmed, plots.length, Boolean(field)]);

  useEffect(() => {
    if (!field || !plots.length) return undefined;
    let active = true;
    const timer = setTimeout(() => {
      plots.forEach((p) => {
        const key = JSON.stringify([seasons.map((s) => p.plan?.[s.id]?.id ?? null), historyOf(p).entries, irrigation]);
        if (checks[p.id]?.key === key) return;
        checkPlan({
          field, plot: { id: p.id, geometry: p.geometry }, history: historyOf(p),
          plan: seasons.map((s) => ({ season: s.id, crop: p.plan?.[s.id]?.id ?? null })), constraints: { irrigation },
        }).then((r) => { if (active) setChecks((c) => ({ ...c, [p.id]: { key, ...r } })); })
          .catch((e) => { if (active) setChecks((c) => ({ ...c, [p.id]: { key, error: e.message } })); });
      });
    }, 300);
    return () => { active = false; clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [plansKey, historiesKey, irrigation]);

  return { suggestions, checks };
}

function Bar({ label, value }) {
  return <div className="why-bar"><span>{label}</span><i><b style={{ width: `${value}%` }} /></i><strong>{value}</strong></div>;
}

const shortName = (catalog, id) => (catalog.find((c) => c.id === id)?.name ?? id).replace(/ \(.*\)/, "");

/** Panel lateral de una temporada: qué conviene sembrar y por qué. */
export function SeasonPanel({ plot, season, check, catalog, year = "normal", onAssign, onClose }) {
  const detail = check?.seasons?.find((s) => s.season === season.id);
  const options = detail?.options ?? [];
  const chosen = detail?.chosen;
  const name = (id) => shortName(catalog, id);
  const good = options.filter((o) => o.fits && o.score > 0);
  return (
    <aside className="side-sheet" aria-label={`${season.name}, ${plot.name}`}>
      <header className="sheet-head">
        <div><h2>{season.name}</h2><p>{plot.name}</p></div>
        <button type="button" className="sheet-close" onClick={onClose} aria-label="Cerrar">×</button>
      </header>
      <div className="sheet-body">
        {!check && <p className="muted xs">Calculando…</p>}
        {check?.error && <p className="muted xs">No se pudo calcular: {check.error}</p>}
        {chosen && (
          <section className="why">
            <div className="why-title">
              <CropIcon crop={chosen.crop} size={26} />
              <strong>{name(chosen.crop)}</strong>
              {chosen.fits && scoreIn(chosen, year) > 0 ? <span className="score">{scoreIn(chosen, year)}</span> : <span className="score bad">No conviene</span>}
            </div>
            {chosen.fits ? (
              <>
                <div className="why-bars">
                  <Bar label="Clima" value={chosen.climate.score} />
                  {chosen.soil && <Bar label="Suelo" value={chosen.soil.score} />}
                  <Bar label="Rotación" value={chosen.rotation.score} />
                </div>
                {chosen.scenarios && (
                  <div className="years" aria-label="Puntaje según cómo venga el año">
                    <span className="years-title">Según cómo venga el año</span>
                    {YEARS.map(([id, label]) => (
                      <div key={id} className={`year ${year === id ? "on" : ""}`}
                        title={`Año ${label.toLowerCase()}: un año típico del tercio ${id === "dry" ? "más seco" : id === "wet" ? "más lluvioso" : "del medio"} de ${chosen.scenarios.years} años (NASA POWER 2001–2025)`}>
                        <small>{label}</small>
                        <strong>{chosen.scenarios[id].score}</strong>
                        <span>{chosen.scenarios[id].rainfall} mm</span>
                      </div>
                    ))}
                  </div>
                )}
                <ul className="why-list">
                  {chosen.rotation.findings.map((f) => <li key={f.title} className={TONE[f.severity]}>{f.title}</li>)}
                  {chosen.climate.reasons.map((r) => <li key={r}>{r}</li>)}
                  {chosen.soil?.reasons.map((r) => <li key={r}>{r}</li>)}
                </ul>
              </>
            ) : <p className="why-blocked">{chosen.reasons[0]}</p>}
          </section>
        )}
        {!chosen && check && <p className="muted xs">Elegí un cultivo de la lista de la izquierda, o arrastralo a esta temporada.</p>}
      </div>
    </aside>
  );
}

const ENGINE_SOURCE = "Motor de aptitud: EcoCrop (FAO), NASA POWER, SoilGrids y reglas de rotación";
const PLAN_LABELS = ["Recomendada", "Opción 2", "Opción 3"];
const seasonName = (id) => seasonFromIndex(seasonIndex(id)).name;

/** Explicación del plan de la parcela (RF-16): motivo, evidencia, beneficios, riesgos y vacíos. */
export function explainPlan(plot, alts = [], check, catalog = []) {
  const index = alts.findIndex((a) => a.id === plot.planSource);
  if (index >= 0) {
    const a = alts[index];
    return { title: PLAN_LABELS[index], score: a.score, scenarios: a.scenarios, reason: a.reason,
      evidence: a.evidence, benefits: a.benefits, risks: a.risks, gaps: a.gaps };
  }
  if (!check || check.error) return null;
  const chosen = check.seasons.filter((s) => s.chosen);
  const evidence = chosen.map(({ season, chosen: c }) => ({
    statement: `${seasonName(season)}: ${shortName(catalog, c.crop)}`,
    value: c.fits && c.score > 0 ? `${c.score}/100` : "No conviene",
    source: ENGINE_SOURCE,
  }));
  const gaps = [...new Set(chosen.flatMap((s) => s.chosen.gaps ?? []))];
  if (check.empty?.length) gaps.unshift(`Sin cultivo elegido en ${check.empty.map(seasonName).join(", ")}.`);
  const reason = check.score != null
    ? `Plan armado por vos: puntaje medio ${check.score} en ${chosen.length} temporadas.`
    : "Plan armado por vos: elegí cultivos para calcular el puntaje.";
  return { title: "Mi plan", score: check.score, scenarios: check.scenarios, reason, evidence,
    benefits: check.benefits ?? [], risks: check.risks ?? [], gaps };
}

function Block({ title, items, tone, children }) {
  if (!children && !items?.length) return null;
  return (
    <section className="explain-block">
      <h3>{title}</h3>
      {children ?? <ul className="why-list">{items.map((t) => <li key={t} className={tone}>{t}</li>)}</ul>}
    </section>
  );
}

/** Panel lateral «Por qué esta rotación». */
export function PlanPanel({ plot, alts, check, catalog, year = "normal", onClose }) {
  const info = explainPlan(plot, alts, check, catalog);
  return (
    <aside className="side-sheet" aria-label={`Por qué esta rotación, ${plot.name}`}>
      <header className="sheet-head">
        <div><h2>Por qué esta rotación</h2><p>{plot.name}{info ? ` · ${info.title}` : ""}</p></div>
        <button type="button" className="sheet-close" onClick={onClose} aria-label="Cerrar">×</button>
      </header>
      <div className="sheet-body">
        {!info && <p className="muted xs">Calculando…</p>}
        {info && (
          <>
            {info.scenarios && (
              <div className="years" aria-label="Puntaje del plan según cómo venga el año">
                <span className="years-title">Puntaje según cómo venga el año</span>
                {YEARS.map(([id, label]) => (
                  <div key={id} className={`year ${year === id ? "on" : ""}`}>
                    <small>{label}</small><strong>{info.scenarios[id]}</strong>
                  </div>
                ))}
              </div>
            )}
            <Block title="Motivo"><p className="explain-reason">{info.reason}</p></Block>
            <Block title="Evidencia">
              {info.evidence.length ? (
                <>
                  <ul className="evidence">
                    {info.evidence.map((e, i) => <li key={i}><span>{e.statement}</span><strong>{e.value}</strong></li>)}
                  </ul>
                  <p className="evidence-source">Fuente: {[...new Set(info.evidence.map((e) => e.source))].join(" · ")}</p>
                </>
              ) : <p className="muted xs">Todavía no hay temporadas con cultivo.</p>}
            </Block>
            <Block title="Beneficios" items={info.benefits} tone="good" />
            <Block title="Riesgos" items={info.risks} tone="warn" />
            <Block title="Vacíos de información" items={info.gaps} tone="info" />
          </>
        )}
      </div>
    </aside>
  );
}

/** Lista de cultivos para la temporada elegida, ordenada por puntaje: se tocan o se arrastran. */
export function CropDock({ plot, season, check, catalog, excluded = [], year = "normal", onAssign }) {
  const detail = check?.seasons?.find((s) => s.season === season.id);
  const options = (detail?.options ?? [])
    .filter((o) => o.fits && o.score > 0 && !excluded.includes(o.crop))
    .sort((a, b) => scoreIn(b, year) - scoreIn(a, year));
  const chosen = detail?.chosen?.crop;
  return (
    <aside className="crop-dock" aria-label="Cultivos para arrastrar">
      <header className="dock-head">
        <h2>Cultivos</h2>
        <p>{season.name} · {plot.name}{year !== "normal" ? ` · año ${YEARS.find((y) => y[0] === year)[1].toLowerCase()}` : ""}</p>
      </header>
      {!check && <p className="muted xs dock-empty">Calculando…</p>}
      <ul className="dock-list">
        {options.map((o) => (
          <li key={o.crop}>
            <button type="button" draggable onDragStart={dragCrop(o.crop)} onDragEnd={endDrag}
              className={o.crop === chosen ? "on" : ""} onClick={() => onAssign(o.crop)}
              title={`${summary(o)}. Arrastralo a una parcela del mapa o a una temporada de abajo.`}>
              <CropIcon crop={o.crop} size={24} />
              <span className="crop-name">{shortName(catalog, o.crop)}</span>
              <span className="crop-bar"><i style={{ width: `${scoreIn(o, year)}%` }} /></span>
              <span className="score">{scoreIn(o, year)}</span>
            </button>
          </li>
        ))}
      </ul>
      <p className="dock-hint">Arrastrá un cultivo a una parcela o a una temporada</p>
    </aside>
  );
}

/** Barra inferior: parcela, opción de rotación, las 6 temporadas y Simular. */
export function PlanBar({
  plot, plots, seasons, season, check, checks, suggestions, catalog, playing, waiting, year = "normal", onYear,
  onPlay, onSeason, onSelectPlot, onApply, onApplyAll, onVary, onAssign, onHistory, onPrefs, onExplain, explaining = false,
}) {
  const [over, setOver] = useState("");
  const alts = suggestions?.byPlot?.[plot.id] ?? [];
  const LABELS = PLAN_LABELS;
  return (
    <div className="plan-bar" id="rotBar">
      <label className="bar-field">
        <span>Parcela</span>
        <select value={plot.id} onChange={(e) => onSelectPlot(e.target.value)}>
          {plots.map((p) => <option key={p.id} value={p.id}>{p.name}{scoreIn(checks?.[p.id], year) != null ? ` · ${scoreIn(checks[p.id], year)}` : ""}</option>)}
        </select>
      </label>
      <div className="bar-field" id="rbPlans">
        <span>Rotación</span>
        <div className="bar-inline">
        <select aria-label="Rotación" value={plot.planSource ?? ""} onChange={(e) => { const alt = alts.find((a) => a.id === e.target.value); if (alt) onApply(plot.id, alt); }}
          disabled={!alts.length}>
          {!alts.length && <option value="">{waiting ? "Faltan tus preferencias" : suggestions?.error ? "Sin recomendaciones" : "Calculando…"}</option>}
          {alts.map((a, i) => <option key={a.id} value={a.id}>{LABELS[i]} · {scoreIn(a, year)}</option>)}
          {alts.length > 0 && <option value="custom" disabled>Mi plan{plot.planSource === "custom" && scoreIn(check, year) != null ? ` · ${scoreIn(check, year)}` : ""}</option>}
        </select>
        <button type="button" className={`bar-why ${explaining ? "on" : ""}`} id="rbWhy" onClick={onExplain} disabled={!plot.planSource}
          aria-label="Por qué esta rotación" title="Por qué esta rotación: motivo, evidencia, beneficios, riesgos y vacíos">
          <svg viewBox="0 0.5 16 16" width="14" height="14" aria-hidden="true"><path d="M5.75 5.9a2.3 2.3 0 0 1 4.5.6c0 1.5-2.25 1.9-2.25 3.3" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /><circle cx="8" cy="12.6" r="1.05" fill="currentColor" /></svg>
        </button>
        </div>
      </div>
      <label className="bar-field" id="rbYear" title="Cómo cambian los puntajes si el año viene seco, normal o húmedo (tercios de la lluvia 2001–2025)">
        <span>Año</span>
        <select value={year} onChange={(e) => onYear(e.target.value)} className="year-select">
          {YEARS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select>
      </label>
      <div className="bar-seasons" id="rbCircles">
        {seasons.map((s) => {
          const crop = plot.plan?.[s.id]?.id;
          const ev = check?.seasons?.find((x) => x.season === s.id)?.chosen;
          const bad = ev && (!ev.fits || ev.score === 0);
          return (
            <button key={s.id} type="button"
              className={`season ${season === s.id ? "sel" : ""} ${bad ? "bad" : ""} ${over === s.id ? "over" : ""} ${crop ? "" : "empty"}`}
              onClick={() => onSeason(s.id)}
              onDragOver={(e) => { e.preventDefault(); setOver(s.id); }} onDragLeave={() => setOver("")}
              onDrop={(e) => { e.preventDefault(); setOver(""); endDrag(); const id = e.dataTransfer.getData(CROP_DRAG_TYPE); if (id) onAssign(id, s.id); }}
              title={`${s.name}: ${crop ? shortName(catalog, crop) : "sin elegir"}${ev?.fits && ev.score > 0 ? ` · ${scoreIn(ev, year)}` : ""}${bad ? ` · ${ev.reasons[0]}` : ""}`}>
              <span className="season-icon" style={crop ? { "--c": cropStyle(crop).color } : undefined}><CropIcon crop={crop} size={22} /></span>
              <strong>{crop ? shortName(catalog, crop) : "—"}</strong>
              <small>{s.short}</small>
            </button>
          );
        })}
      </div>
      <button className={`bar-play ${playing ? "on" : ""}`} id="simBtn" type="button" onClick={onPlay}
        aria-label={playing ? "Pausar" : "Simular los próximos 3 años"} title={playing ? "Pausar" : "Simular los próximos 3 años"}>
        <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
          {playing ? <path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" fill="currentColor" /> : <path d="M8 5l11 7-11 7z" fill="currentColor" />}
        </svg>
      </button>
      <details className="bar-more">
        <summary aria-label="Más opciones">···</summary>
        <div className="more-menu">
          <button type="button" onClick={onPrefs}>Preferencias (cultivos y riego)</button>
          <button type="button" onClick={onHistory}>Historial de la parcela</button>
          {plots.length > 1 && <button type="button" onClick={onApplyAll} disabled={!suggestions?.byPlot}>Recomendada en todas las parcelas</button>}
          {plots.length > 1 && <button type="button" onClick={onVary} disabled={!suggestions?.byPlot}>Variar entre parcelas</button>}
        </div>
      </details>
    </div>
  );
}
