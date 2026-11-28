import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { searchLocations } from "./services/api.js";
import "./app.css";

const START = [-33.1, -56.0];

export default function App() {
  const mapNode = useRef(null);
  const mapRef = useRef(null);
  const markerRef = useRef(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [locating, setLocating] = useState(false);

  useEffect(() => {
    const map = L.map(mapNode.current, { zoomControl: false }).setView(START, 6);
    mapRef.current = map;
    L.control.zoom({ position: "bottomright" }).addTo(map);
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
      attribution: 'Tiles © Esri — Sources: Esri, Maxar, Earthstar Geographics', maxZoom: 19,
    }).addTo(map);
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}", { maxZoom: 19, opacity: 0.85 }).addTo(map);
    return () => map.remove();
  }, []);

  async function submit(event) {
    event.preventDefault();
    const value = query.trim();
    if (!value) { setMessage("Escribí una localidad para buscar."); return; }
    setLoading(true); setMessage(""); setResults([]);
    try {
      const response = await searchLocations(value);
      setResults(response.results);
      setMessage(response.results.length ? "Elegí una localidad para centrar el mapa." : "No encontramos coincidencias en las ubicaciones disponibles.");
    } catch (error) { setMessage(error.message || "No se pudo completar la búsqueda."); }
    finally { setLoading(false); }
  }

  function useMyLocation() {
    if (!navigator.geolocation) { setMessage("Este navegador no permite obtener la ubicación."); return; }
    setLocating(true); setMessage("");
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      const place = { name: "Mi ubicación", latitude: coords.latitude, longitude: coords.longitude };
      choose(place); setLocating(false);
    }, () => { setMessage("No se pudo obtener la ubicación. Revisá los permisos del navegador."); setLocating(false); }, { timeout: 10000, enableHighAccuracy: true });
  }

  function choose(place) {
    setSelected(place); setQuery(place.name); setResults([]); setMessage("");
    mapRef.current.flyTo([place.latitude, place.longitude], 12, { duration: 1.2 });
    if (markerRef.current) markerRef.current.remove();
    markerRef.current = L.marker([place.latitude, place.longitude]).addTo(mapRef.current).bindPopup(place.name).openPopup();
  }

  return <main className="app-shell">
    <div className="map" ref={mapNode} aria-label="Mapa satelital" />
    <header className="brand"><span className="brand-mark">▰</span> juxtacrop <span className="brand-tag">PLANIFICACIÓN AGRÍCOLA</span></header>
    <section className="search-card">
      <p className="eyebrow">EXPLORÁ TU CAMPO</p><h1>¿Dónde está tu establecimiento?</h1>
      <p className="intro">Buscá una localidad y ubicála en el mapa satelital.</p>
      <form onSubmit={submit} className="search-form">
        <input value={query} onChange={e => setQuery(e.target.value)} placeholder="Ej.: Dolores, Soriano" aria-label="Buscar localidad" />
        <button disabled={loading}>{loading ? "Buscando…" : "Buscar"}</button>
      </form>
      <button className="geo-button" onClick={useMyLocation} disabled={locating}>{locating ? "Buscando ubicación…" : "◎ Usar mi ubicación"}</button>
      {message && <p className="message" role="status">{message}</p>}
      {results.length > 0 && <ul className="results">{results.map(place => <li key={`${place.latitude},${place.longitude}`}><button onClick={() => choose(place)}><strong>{place.name}</strong><span>{place.latitude.toFixed(2)}, {place.longitude.toFixed(2)}</span></button></li>)}</ul>}
      {selected && <div className="selected"><span className="pin">●</span><span><small>UBICACIÓN SELECCIONADA</small><strong>{selected.name}</strong></span><button className="clear" onClick={() => { setSelected(null); markerRef.current?.remove(); }}>×</button></div>}
      <p className="note">Las ubicaciones disponibles son datos de demostración.</p>
    </section>
    <div className="map-caption">IMAGEN SATELITAL <span>·</span> Uruguay</div>
  </main>;
}
