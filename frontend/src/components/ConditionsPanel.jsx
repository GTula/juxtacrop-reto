import { useState } from "react";
import { getConditions } from "../services/api.js";
import MapPanel from "./MapPanel.jsx";

const METRICS = {
  rainfall: { label: "Lluvia acumulada", icon: "🌧️" },
  temperature: { label: "Temperatura media", icon: "🌡️" },
  soilMoisture: { label: "Humedad media del suelo (0–5 cm)", icon: "💧", displayUnit: "%" },
  slope: { label: "Pendiente media estimada", icon: "⛰️" },
};
const number = new Intl.NumberFormat("es-UY", { maximumFractionDigits: 2 });

export default function ConditionsPanel({ field }) {
  const [year] = useState(() => new Date().getFullYear() - 1);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function consult() {
    setLoading(true);
    setResult(null);
    setError("");
    try {
      setResult(await getConditions({
        field,
        plots: [],
        referencePeriod: { from: `${year}-01-01`, to: `${year}-12-31` },
      }));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setLoading(false);
    }
  }

  const sources = new Map(result?.indicators.map(({ source, resolution }) => [source, resolution]));
  return (
    <MapPanel title="Condiciones ambientales">
      {!field ? (
        <p className="panel-help">Dibujá un campo para consultar sus condiciones.</p>
      ) : (
        <>
          <p className="panel-help">Clima y humedad del entorno · Año {year}</p>
          <button className="tool" onClick={consult} disabled={loading}>
            {loading ? "Consultando…" : "Consultar condiciones"}
          </button>
          <div aria-live="polite">
            {error && <p className="message">{error}</p>}
            {result?.indicators.length > 0 && (
              <div className="conditions-metrics">
                {result.indicators.map(({ variable, value, unit, coverage }) => {
                  const { label, icon, displayUnit } = METRICS[variable] ?? { label: variable, icon: "📊" };
                  const formatted = number.format(value);
                  const detail = coverage < 1 ? ` · ${number.format(coverage * 100)} % de días con datos` : "";
                  return (
                    <div className="conditions-metric" key={variable} tabIndex={0} role="group"
                      aria-label={`${label}: ${formatted} ${unit}${detail}`}>
                      <span aria-hidden="true">{icon}</span>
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
            {result?.missing.filter(({ variable }) => variable in METRICS).map(({ variable, reason }) => (
              <p className="message" key={variable}>{METRICS[variable].label}: {reason}</p>
            ))}
            {[...sources].map(([source, resolution]) => (
              <p className="note" key={source}>{source} · Resolución {resolution}</p>
            ))}
          </div>
        </>
      )}
    </MapPanel>
  );
}
