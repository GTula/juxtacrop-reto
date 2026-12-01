import { useEffect, useState } from "react";
import { checkRotation } from "../services/api.js";

const ICONS = { alert: "⛔", warning: "⚠️", info: "ℹ️", positive: "✅" };

/** Avisos de rotación (reglas 4.3) para el historial de una parcela. */
export default function RotationFindings({ plotId, entries }) {
  const [findings, setFindings] = useState(null);
  const [error, setError] = useState("");
  const key = JSON.stringify(entries);

  useEffect(() => {
    let active = true;
    const history = [{ plotId, status: entries.length ? "known" : "unknown", entries }];
    // Espera a que el usuario termine de elegir antes de consultar
    const timer = setTimeout(() => {
      checkRotation({ history })
        .then((result) => { if (active) { setFindings(result.plots[0].findings); setError(""); } })
        .catch((failure) => { if (active) setError(failure.message); });
    }, 250);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [plotId, key]);

  if (error) return <p className="rotation-error" role="alert">No se pudo revisar la rotación. {error}</p>;
  if (!findings) return null;

  const insufficient = findings.some((f) => f.rule === "insufficientHistory");
  const clean = !insufficient && findings.every((f) => f.severity === "positive");
  return (
    <div className="rotation-findings" aria-live="polite">
      {clean && (
        <p className="rotation-ok">Sin problemas de rotación detectados.</p>
      )}
      <ul>
        {findings.map((finding) => (
          <li key={`${finding.rule}-${finding.seasons.join()}`} className={`finding ${finding.severity}`}>
            {finding.message ? (
              <details>
                <summary>
                  <span aria-hidden="true">{ICONS[finding.severity]}</span>
                  <strong>{finding.title}</strong>
                  <span className="finding-why">¿Por qué?</span>
                </summary>
                <div className="finding-detail">
                  <p>{finding.message}</p>
                  {finding.sources.length > 0 && (
                    <small>
                      Fuente:{" "}
                      {finding.sources.map((source, i) => (
                        <span key={source.name}>
                          {i > 0 && " · "}
                          {source.url
                            ? <a href={source.url} target="_blank" rel="noopener noreferrer">{source.name}</a>
                            : source.name}
                          {!source.local && " (referencia no uruguaya o sin verificar)"}
                        </span>
                      ))}
                    </small>
                  )}
                </div>
              </details>
            ) : (
              <p className="finding-plain">
                <span aria-hidden="true">{ICONS[finding.severity]}</span> {finding.title}
              </p>
            )}
          </li>
        ))}
      </ul>
      <p className="rotation-note">Orientación general basada en la bibliografía; no reemplaza el consejo de un agrónomo.</p>
    </div>
  );
}
