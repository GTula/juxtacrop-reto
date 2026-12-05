import logoMark from "../assets/logo-mark.svg";
import { useEffect, useRef, useState } from "react";
import { searchLocations } from "../services/api.js";

export default function SearchCard({ onChoose, onClose, onSample }) {
  const dialog = useRef(null);
  useEffect(() => {
    const element = dialog.current;
    element.showModal();
    return () => element.close();
  }, []);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [locating, setLocating] = useState(false);
  const [message, setMessage] = useState("");

  async function submit(event) {
    event.preventDefault();
    const value = query.trim();
    if (!value) return setMessage("Escribí una localidad para buscar.");
    setLoading(true);
    setMessage("");
    setResults([]);
    try {
      const response = await searchLocations(value);
      setResults(response.results);
      setMessage(response.results.length ? "Elegí una localidad para centrar el mapa." : "No encontramos coincidencias en las ubicaciones disponibles.");
    } catch (error) {
      setMessage(error.message || "No se pudo completar la búsqueda.");
    } finally {
      setLoading(false);
    }
  }

  function useMyLocation() {
    if (!navigator.geolocation) return setMessage("Este navegador no permite obtener la ubicación.");
    setLocating(true);
    setMessage("");
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocating(false);
        onChoose({ name: "Mi ubicación", latitude: coords.latitude, longitude: coords.longitude });
      },
      () => {
        setLocating(false);
        setMessage("No se pudo obtener la ubicación. Revisá los permisos del navegador.");
      },
      { timeout: 10000, enableHighAccuracy: true },
    );
  }

  return (
    <dialog ref={dialog} className="search-card" aria-labelledby="search-title" onCancel={onClose}>
      {onClose && <button className="clear close-search" onClick={onClose} aria-label="Cerrar búsqueda">×</button>}
      <img className="onboard-mark" src={logoMark} alt="" />
      <h1 id="search-title">Encontrá una mejor rotación<br /><em>para tu campo.</em></h1>
      <p className="intro">Mostranos tu campo y lo que sembraste. Te sugerimos rotaciones que cuidan el suelo, con datos satelitales de la NASA.</p>
      <form onSubmit={submit} className="search-form">
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ej.: Dolores, Soriano" aria-label="Buscar localidad" />
        <button disabled={loading}>{loading ? "Buscando…" : "Buscar"}</button>
      </form>
      <button className="geo-button" onClick={useMyLocation} disabled={locating}>
        {locating ? "Buscando ubicación…" : "Usar mi ubicación"}
      </button>
      {onSample && <button className="btn soft sample-button" type="button" onClick={onSample}>Probar un campo de ejemplo (Río Negro)</button>}
      {message && <p className="message" role="status">{message}</p>}
      {results.length > 0 && (
        <ul className="results">
          {results.map((place) => (
            <li key={`${place.latitude},${place.longitude}`}>
              <button onClick={() => onChoose(place)}>
                <strong>{place.name}</strong>
                <span>{place.latitude.toFixed(2)}, {place.longitude.toFixed(2)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <p className="note">Te ayudamos a explorar opciones. Consultá siempre con tu agrónomo antes de cambiar la rotación. · Localidades: IDE Uruguay.</p>
    </dialog>
  );
}
