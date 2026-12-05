import { useEffect, useState } from "react";
import { getConditions, getVegetation } from "../services/api.js";
import { formatHa } from "../utils/format.js";
import { areaHa } from "../utils/geometry.js";
import MapPanel from "./MapPanel.jsx";

const METRICS = {
  rainfall: { label: "Lluvia acumulada", icon: "Lluvia" },
  temperature: { label: "Temperatura media", icon: "Temperatura" },
  soilMoisture: { label: "Humedad media del suelo (0–5 cm)", icon: "Humedad", displayUnit: "%" },
  slope: { label: "Pendiente media estimada", icon: "Pendiente" },
  vegetation: { label: "Vegetación media (NDVI, de 0 a 1)", icon: "Vegetación", displayUnit: "NDVI" },
};
const MONTHS = ["E", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"];
const TEXTURE = { light: "arenoso", medium: "franco", heavy: "arcilloso", organic: "orgánico" };
// Superficie aproximada de una celda de cada fuente, en hectáreas
const CELL_HA = { climate: 55 * 58 * 100, soil: 6.25, slope: 0.81 };
const number = new Intl.NumberFormat("es-UY", { maximumFractionDigits: 2 });

/** Lluvia por mes (barras), temperatura (línea) y vegetación (línea punteada, si hay). */
function MonthlyChart({ monthly, ndvi }) {
  if (!monthly.length) return null;
  const width = 260, height = 120, top = 8, bottom = 104, step = width / monthly.length;
  const maxRain = Math.max(50, ...monthly.map((m) => m.rainfall ?? 0));
  const temps = monthly.map((m) => m.temperature).filter((v) => v != null);
  const [tMin, tMax] = [Math.min(...temps) - 2, Math.max(...temps) + 2];
  const y = (value, min, max) => bottom - ((value - min) / (max - min)) * (bottom - top);
  const line = (points) => points.filter(([, v]) => v != null).map(([i, v], k) => `${k ? "L" : "M"}${i * step + step / 2},${v}`).join(" ");
  const ndviByMonth = Object.fromEntries((ndvi ?? []).map((m) => [m.month, m.ndvi]));
  const ndviPath = line(monthly.map((m, i) => [i, ndviByMonth[m.month] != null ? y(ndviByMonth[m.month], 0, 1) : null]));
  return (
    <figure className="monthly-chart">
      <svg viewBox={`0 0 ${width} ${height}`} role="img"
        aria-label={`Por mes: lluvia de ${Math.round(Math.min(...monthly.map((m) => m.rainfall ?? 0)))} a ${Math.round(maxRain)} mm, temperatura de ${Math.round(tMin + 2)} a ${Math.round(tMax - 2)} °C`}>
        {monthly.map((m, i) => m.rainfall != null && (
          <rect key={m.month} className="bar" x={i * step + 3} width={step - 6}
            y={y(m.rainfall, 0, maxRain)} height={bottom - y(m.rainfall, 0, maxRain)}>
            <title>{`${m.month}: ${m.rainfall} mm`}</title>
          </rect>
        ))}
        <path className="temp" d={line(monthly.map((m, i) => [i, m.temperature != null ? y(m.temperature, tMin, tMax) : null]))} />
        {ndviPath && <path className="ndvi" d={ndviPath} />}
        {monthly.map((m, i) => (
          <text key={m.month} x={i * step + step / 2} y={height - 2} textAnchor="middle">{MONTHS[Number(m.month.slice(5)) - 1]}</text>
        ))}
      </svg>
      <figcaption>
        <span className="key bar" /> Lluvia (hasta {Math.round(maxRain)} mm/mes)
        <span className="key temp" /> Temperatura ({Math.round(tMin + 2)}–{Math.round(tMax - 2)} °C)
        {ndviPath && <><span className="key ndvi" /> Vegetación (NDVI)</>}
      </figcaption>
    </figure>
  );
}

/** Avisos cuando el dato es de una celda más grande que la parcela. */
function resolutionNotes(hectares) {
  const notes = ["Clima: dato de una celda de unos 50 km, igual para todo el campo y la zona."];
  if (hectares < CELL_HA.soil) {
    notes.push(`Suelo: celda de 250 m (6 ha), más grande que la parcela (${formatHa(hectares)}); puede mezclar suelos vecinos.`);
  }
  if (hectares < CELL_HA.slope) {
    notes.push("Pendiente: celda de 90 m, más grande que la parcela; puede no reflejar desniveles chicos.");
  }
  return notes;
}

export default function ConditionsPanel({ field, plot, bare = false }) {
  const [year] = useState(() => new Date().getFullYear() - 1);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [vegetation, setVegetation] = useState(null);

  async function consult() {
    const body = {
      field,
      plots: plot ? [{ id: plot.id, geometry: plot.geometry }] : [],
      referencePeriod: { from: `${year}-01-01`, to: `${year}-12-31` },
    };
    setLoading(true);
    setResult(null);
    setError("");
    setVegetation({ loading: true });
    // La vegetación (MODIS) tarda más: se pide aparte y aparece cuando llega
    getVegetation(body)
      .then((answer) => setVegetation(answer.plots[0]))
      .catch((failure) => setVegetation({ reason: failure.message }));
    try {
      setResult(await getConditions(body));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setLoading(false);
    }
  }

  // Se consulta solo al elegir una parcela (o el campo): no hace falta apretar nada
  useEffect(() => {
    if (field) consult();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const indicators = [...(result?.indicators ?? []), ...(result && vegetation?.indicator ? [vegetation.indicator] : [])];
  const sources = new Map(indicators.map(({ source, resolution }) => [source, resolution]));
  const site = result?.soils[0];
  const hectares = plot ? areaHa(plot.geometry) : field ? areaHa(field) : 0;
  return (
    <Shell bare={bare} title="Clima y suelo" id="paneConditions">
      {!field ? (
        <p className="panel-help">Dibujá un campo para consultar sus condiciones.</p>
      ) : (
        <>
          <p className="panel-help">
            {plot ? `${plot.name || "Parcela"} · ${formatHa(hectares)}` : "Todo el campo"} · Clima del año {year}
          </p>
          <button className="tool" onClick={consult} disabled={loading}>
            {loading ? "Consultando…" : "↻ Actualizar"}
          </button>
          <div aria-live="polite">
            {error && <p className="message">{error}</p>}
            {indicators.length > 0 && (
              <div className="conditions-metrics">
                {indicators.map(({ variable, value, unit, coverage }) => {
                  const { label, icon, displayUnit } = METRICS[variable] ?? { label: variable, icon: "📊" };
                  const formatted = number.format(value);
                  const detail = coverage < 1 ? ` · ${number.format(coverage * 100)} % de días con datos` : "";
                  return (
                    <div className="conditions-metric" key={variable} tabIndex={0} role="group"
                      aria-label={`${label}: ${formatted} ${unit}${detail}`}>
                      <span className="metric-name" aria-hidden="true">{icon}</span>
                      <strong aria-hidden="true">{formatted} {displayUnit ?? unit}</strong>
                      {detail && <small aria-hidden="true">{number.format(coverage * 100)} % de días</small>}
                      <span className="metric-tooltip" aria-hidden="true">
                        {label}{displayUnit && ` · ${unit}`}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
            {result && vegetation?.loading && <p className="message">Cargando vegetación (MODIS puede tardar hasta un minuto)…</p>}
            {result && vegetation?.reason && <p className="message">Vegetación: {vegetation.reason}</p>}
            {result && <MonthlyChart monthly={result.monthly} ndvi={vegetation?.monthly} />}
            {(site?.soil || site?.coneat) && (
              <ul className="site-chips conditions-soil" aria-label="Suelo de la parcela">
                {site.soil && <li>Suelo {TEXTURE[site.soil.texture]} · {site.soil.clay.toFixed(0)} % arcilla</li>}
                {site.soil && <li>pH {site.soil.ph}</li>}
                {site.soil?.organicCarbon != null && <li>Carbono {site.soil.organicCarbon} g/kg</li>}
                {site.coneat?.index != null && <li>CONEAT {site.coneat.index}{site.coneat.group ? ` · grupo ${site.coneat.group}` : ""}</li>}
              </ul>
            )}
            {result && plot && !site?.soil && <p className="message">Suelo: no se pudieron obtener los datos de SoilGrids.</p>}
            {result?.missing.filter(({ variable }) => variable in METRICS && variable !== "vegetation").map(({ variable, reason }) => (
              <p className="message" key={variable}>{METRICS[variable].label}: {reason}</p>
            ))}
            {result && plot && (
              <ul className="resolution-notes">
                {resolutionNotes(hectares).map((note) => <li key={note}>{note}</li>)}
              </ul>
            )}
            {[...sources].map(([source, resolution]) => (
              <p className="note" key={source}>{source} · Resolución {resolution}</p>
            ))}
            {site?.soil && <p className="note">ISRIC SoilGrids 2.0 · Resolución 250 m · estimación, no reemplaza un análisis de suelo</p>}
            {site?.coneat && <p className="note">CONEAT (MGAP) · índice del padrón: productividad ganadera, 100 = media del país</p>}
          </div>
        </>
      )}
    </Shell>
  );
}

// Sin marco cuando va dentro de un panel lateral
function Shell({ bare, children, ...props }) {
  return bare ? <>{children}</> : <MapPanel {...props}>{children}</MapPanel>;
}
