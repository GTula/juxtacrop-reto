import { useEffect, useRef, useState } from "react";
import { searchLocations } from "../services/api.js";

export default function SearchCard({ onChoose, onClose }) {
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
      <p className="eyebrow">EXPLORÁ TU CAMPO</p>
      <h1 id="search-title">¿Dónde está tu establecimiento?</h1>
      <p className="intro">Buscá una localidad y ubicala en el mapa satelital.</p>
      <form onSubmit={submit} className="search-form">
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Ej.: Dolores, Soriano" aria-label="Buscar localidad" />
        <button disabled={loading}>{loading ? "Buscando…" : "Buscar"}</button>
      </form>
      <button className="geo-button" onClick={useMyLocation} disabled={locating}>
        {locating ? "Buscando ubicación…" : "◎ Usar mi ubicación"}
      </button>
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
      <p className="note">Fuente de localidades: IDE Uruguay.</p>
    </dialog>
  );
}
