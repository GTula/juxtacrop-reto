import { useCallback, useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "./app.css";
import DrawBar from "./components/DrawBar.jsx";
import FieldPanel from "./components/FieldPanel.jsx";
import SearchCard from "./components/SearchCard.jsx";
import { useDrawing } from "./hooks/useDrawing.js";
import { useFieldLayers } from "./hooks/useFieldLayers.js";
import { saveField } from "./services/api.js";
import { formatHa } from "./utils/format.js";
import { addPlot, areaHa, splitField } from "./utils/geometry.js";

const START = [-33.1, -56.0];
const DRAFT_KEY = "juxtacrop.draft";
const EMPTY = { field: null, plots: [] };

// El borrador se conserva en la pestaña
function loadDraft() {
  try {
    const draft = JSON.parse(sessionStorage.getItem(DRAFT_KEY));
    return draft?.field ? { field: draft.field, plots: draft.plots ?? [] } : EMPTY;
  } catch {
    return EMPTY;
  }
}

// Encuadra dejando libre el espacio de los paneles
function fit(map, geometry) {
  const padding = map.getSize().x < 900
    ? { padding: [30, 30] }
    : { paddingTopLeft: [60, 110], paddingBottomRight: [390, 100] };
  map.fitBounds(L.geoJSON(geometry).getBounds(), padding);
}

export default function App() {
  const mapNode = useRef(null);
  const markerRef = useRef(null);
  const [map, setMap] = useState(null);
  const [{ field, plots }, setDraft] = useState(loadDraft);
  const [selectedId, setSelectedId] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [savedId, setSavedId] = useState("");
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState(null);

  const notify = useCallback((text) => setToast({ text }), []);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 4500);
    return () => clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    const instance = L.map(mapNode.current, { zoomControl: false }).setView(START, 6);
    L.control.zoom({ position: "bottomright" }).addTo(instance);
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
      attribution: "Tiles © Esri — Sources: Esri, Maxar, Earthstar Geographics", maxZoom: 19,
    }).addTo(instance);
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}", { maxZoom: 19, opacity: 0.85 }).addTo(instance);
    instance.on("zoomend", () => instance.getContainer().classList.toggle("z-low", instance.getZoom() < 14));
    const draft = loadDraft();
    if (draft.field) fit(instance, draft.field);
    setMap(instance);
    return () => instance.remove();
  }, []);

  useEffect(() => {
    try {
      sessionStorage.setItem(DRAFT_KEY, JSON.stringify({ field, plots }));
    } catch {
      // Sin almacenamiento disponible, el borrador vive solo en memoria
    }
  }, [field, plots]);

  function change(next) {
    setDraft((current) => ({ ...current, ...next }));
    setSaved(false);
  }

  function finishShape(mode, polygon) {
    if (mode === "field") {
      markerRef.current?.remove();
      change({ field: polygon, plots: [] });
      setSelectedId("");
      setSavedId("");
      fit(map, polygon);
      notify(`Campo delimitado: ${formatHa(areaHa(polygon))}. Ahora dividilo en parcelas.`);
      return;
    }
    const added = addPlot(field, plots, polygon);
    if (!added) return notify("La parcela tiene que estar dentro del campo.");
    change({ plots: added.plots });
    setSelectedId(added.plot.id);
    if (added.trimmed) {
      notify(`${added.plot.name} agregada. Se recortaron ${added.trimmed} parcela(s) para que no se superpongan.`);
    }
  }

  const drawing = useDrawing(map, { onFinish: finishShape, onError: notify });

  const select = useCallback(
    (id, zoom) => {
      setSelectedId(id);
      const plot = zoom && plots.find((p) => p.id === id);
      if (plot) fit(map, plot.geometry);
    },
    [map, plots],
  );
  useFieldLayers(map, field, plots, selectedId, select);

  function draw(mode) {
    if (!map) return;
    setSearchOpen(false);
    drawing.start(mode);
  }

  function split(count) {
    drawing.cancel();
    const made = splitField(field, count);
    change({ plots: made });
    setSelectedId(made[0]?.id ?? "");
    notify(`Campo dividido en ${made.length} parcelas.`);
  }

  function clearAll() {
    drawing.cancel();
    change(EMPTY);
    setSelectedId("");
    setSavedId("");
    notify("Campo y parcelas borrados.");
  }

  async function save() {
    setSaving(true);
    try {
      const result = await saveField({ ...(savedId ? { id: savedId } : {}), geometry: field, plots });
      setSavedId(result.id);
      setSaved(true);
      notify(`Campo y ${plots.length} parcelas validados.`);
    } catch (error) {
      notify(error.message || "No se pudo guardar el campo.");
    } finally {
      setSaving(false);
    }
  }

  function choose(place) {
    const position = [place.latitude, place.longitude];
    map.flyTo(position, 14, { duration: 1.2 });
    markerRef.current?.remove();
    markerRef.current = L.marker(position).addTo(map).bindPopup(place.name).openPopup();
    setSearchOpen(false);
    notify(`${place.name}. Acercá el mapa a tu campo y presioná Dibujar campo.`);
  }

  // La búsqueda se abre al empezar y se aparta para no tapar el dibujo
  const [located, setLocated] = useState(false);
  const showSearch = !drawing.mode && (searchOpen || (!field && !located));

  return (
    <main className="app-shell">
      <div className="map" ref={mapNode} aria-label="Mapa satelital" />
      <header className="brand">
        <span className="brand-mark">▰</span> juxtacrop <span className="brand-tag">PLANIFICACIÓN AGRÍCOLA</span>
      </header>
      {showSearch && (
        <SearchCard
          onChoose={(place) => {
            setLocated(true);
            choose(place);
          }}
          onClose={() => {
            setLocated(true);
            setSearchOpen(false);
          }}
        />
      )}
      {!showSearch && !drawing.mode && (
        <button className="change-location" onClick={() => setSearchOpen(true)}>⌕ Buscar ubicación</button>
      )}
      <FieldPanel
        field={field}
        plots={plots}
        selectedId={selectedId}
        mode={drawing.mode}
        saving={saving}
        saved={saved}
        onDraw={draw}
        onSplit={split}
        onClear={clearAll}
        onSelect={select}
        onRename={(id, name) => change({ plots: plots.map((p) => (p.id === id ? { ...p, name } : p)) })}
        onDelete={(id) => change({ plots: plots.filter((p) => p.id !== id) })}
        onSave={save}
      />
      {drawing.mode && (
        <DrawBar mode={drawing.mode} count={drawing.count} onUndo={drawing.undo} onCancel={drawing.cancel} onFinish={drawing.finish} />
      )}
      {toast && <div className="toast" role="status">{toast.text}</div>}
    </main>
  );
}
