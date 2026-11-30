import { useState } from "react";
import { getConditions } from "../services/api.js";
import MapPanel from "./MapPanel.jsx";

const LABELS = {
  rainfall: "Lluvia acumulada",
  temperature: "Temperatura media",
  soilMoisture: "Humedad media del suelo (0–5 cm)",
  slope: "Pendiente media estimada",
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
            {result?.indicators.map(({ variable, value, unit, coverage }) => (
              <p className="summary" key={variable}>
                {LABELS[variable]}: <b>{number.format(value)} {unit}</b>
                {coverage < 1 && ` · ${number.format(coverage * 100)} % de días con datos`}
              </p>
            ))}
            {result?.missing.filter(({ variable }) => variable in LABELS).map(({ variable, reason }) => (
              <p className="message" key={variable}>{LABELS[variable]}: {reason}</p>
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
