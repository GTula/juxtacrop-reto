import { useCallback, useEffect, useRef, useState } from "react";
import L from "leaflet";
import { booleanPointInPolygon } from "@turf/turf";
import "leaflet/dist/leaflet.css";
import "./app.css";
import logoMark from "./assets/logo-mark.svg";
import CropPlanner, { CROP_DRAG_TYPE, planningSeasons } from "./components/CropPlanner.jsx";
import DrawBar from "./components/DrawBar.jsx";
import FieldPanel from "./components/FieldPanel.jsx";
import ConditionsPanel from "./components/ConditionsPanel.jsx";
import MapPanel from "./components/MapPanel.jsx";
import HistoryDialog from "./components/HistoryDialog.jsx";
import RotationFindings from "./components/RotationFindings.jsx";
import RotationPlansDialog from "./components/RotationPlansDialog.jsx";
import SearchCard from "./components/SearchCard.jsx";
import { useDrawing } from "./hooks/useDrawing.js";
import { useFieldLayers } from "./hooks/useFieldLayers.js";
import { getCrops, saveField } from "./services/api.js";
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
    : { paddingTopLeft: [330, 45], paddingBottomRight: [330, 65] };
  map.fitBounds(L.geoJSON(geometry).getBounds(), padding);
}

export default function App() {
  const mapNode = useRef(null);
  const markerRef = useRef(null);
  const [map, setMap] = useState(null);
  const [{ field, plots }, setDraft] = useState(loadDraft);
  const [selectedId, setSelectedId] = useState("");
  const [historyOpen, setHistoryOpen] = useState(false);
  const [plannerOpen, setPlannerOpen] = useState(false);
  const [seasons] = useState(planningSeasons);
  const [season, setSeason] = useState(seasons[0].id);
  const [catalog, setCatalog] = useState([]);
  const [catalogError, setCatalogError] = useState("");
  const [plansOpen, setPlansOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [place, setPlace] = useState(null);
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
  useFieldLayers(map, field, plots, selectedId, select, plannerOpen ? season : null);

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
      const geometryPlots = plots.map(({ id, name, geometry }) => ({ id, name, geometry }));
      const result = await saveField({ ...(savedId ? { id: savedId } : {}), geometry: field, plots: geometryPlots });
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
    const label = document.createElement("span");
    label.textContent = place.name;
    map.flyTo(position, 14, { duration: 1.2 });
    markerRef.current?.remove();
    markerRef.current = L.marker(position).addTo(map).bindPopup(label).openPopup();
    setPlace(place);
    setSearchOpen(false);
    notify(`${place.name}. Acercá el mapa a tu campo y presioná Dibujar campo.`);
  }

  // La búsqueda se abre al empezar y se aparta para no tapar el dibujo
  const [located, setLocated] = useState(false);
  const showSearch = !drawing.mode && (searchOpen || (!field && !located));
  const historyPlot = plots.find((plot) => plot.id === selectedId) ?? plots[0];

  const showPlanner = plannerOpen && historyPlot && !drawing.mode;

  async function loadCatalog() {
    setCatalogError("");
    try {
      setCatalog((await getCrops()).crops);
    } catch (error) {
      setCatalogError(error.message);
    }
  }

  function assignCrop(plotId, crop) {
    setDraft((current) => ({
      ...current,
      plots: current.plots.map((plot) => {
        if (plot.id !== plotId) return plot;
        const plan = { ...plot.plan };
        if (crop) plan[season] = { id: crop.id, name: crop.name };
        else delete plan[season];
        return { ...plot, plan };
      }),
    }));
    setSelectedId(plotId);
    if (crop) notify(`${crop.name} asignado a ${plots.find(({ id }) => id === plotId)?.name}.`);
  }

  function dropCrop(event) {
    if (!showPlanner || !map || !event.dataTransfer.types.includes(CROP_DRAG_TYPE)) return;
    event.preventDefault();
    const id = event.dataTransfer.getData(CROP_DRAG_TYPE);
    const crop = catalog.find((entry) => entry.id === id);
    if (!crop) return;
    const { lng, lat } = map.mouseEventToLatLng(event.nativeEvent);
    const target = plots.find(({ geometry }) => booleanPointInPolygon([lng, lat], geometry));
    if (target) assignCrop(target.id, crop);
    else notify("Soltá el cultivo dentro de una parcela.");
  }

  function saveHistory(history, allPlots) {
    setDraft((current) => ({
      ...current,
      plots: current.plots.map((plot) => allPlots || plot.id === historyPlot.id
        ? { ...plot, history: { plotId: plot.id, ...history } }
        : plot),
    }));
    setHistoryOpen(false);
    notify(allPlots ? "Historial guardado en todas las parcelas." : "Historial guardado.");
  }

  return (
    <main className="app-shell">
      <div
        className="map"
        ref={mapNode}
        aria-label="Mapa satelital"
        onDragOver={(event) => {
          if (!showPlanner || !event.dataTransfer.types.includes(CROP_DRAG_TYPE)) return;
          event.preventDefault();
          event.dataTransfer.dropEffect = "copy";
        }}
        onDrop={dropCrop}
      />
      <header className="brand">
        <img className="brand-mark" src={logoMark} alt="" />
        <span>juxtacrop</span>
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
      <div className="map-panels">
        <div className="map-panel-column">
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
          {historyPlot && (
            <MapPanel
              title="Planificar cultivos"
              expanded={plannerOpen}
              onToggle={(open) => {
                setPlannerOpen(open);
                if (open && !catalog.length) loadCatalog();
              }}
            >
              {showPlanner && (
                <CropPlanner
                  field={field}
                  plot={historyPlot}
                  plots={plots}
                  seasons={seasons}
                  season={season}
                  catalog={catalog}
                  catalogError={catalogError}
                  onRetryCatalog={loadCatalog}
                  onSeason={setSeason}
                  onSelect={select}
                  onAssign={assignCrop}
                  onSuggestions={() => setPlansOpen(true)}
                />
              )}
            </MapPanel>
          )}
        </div>
        <div className="map-panel-column">
          <MapPanel title="Ubicación e historial">
            <div className="location-row">
              <span aria-hidden="true">📍</span>
              <div className="location-details">
                <strong>{place?.name ?? "Sin localidad seleccionada"}</strong>
                {place && <small>{place.latitude.toFixed(4)}, {place.longitude.toFixed(4)}</small>}
              </div>
              <button className="location-link" disabled={Boolean(drawing.mode)} onClick={() => setSearchOpen(true)}>
                {place ? "Cambiar" : "Buscar"}
              </button>
            </div>
            {historyPlot && (
              <div className="plot-history">
                <strong>{historyPlot.name}</strong>
                <button className="save-field" disabled={Boolean(drawing.mode)} onClick={() => setHistoryOpen(true)}>
                  {historyPlot.history ? "Editar historial de cultivos" : "Cargar historial de cultivos"}
                </button>
                {historyPlot.history && !historyOpen && (
                  <RotationFindings plotId={historyPlot.id} entries={historyPlot.history.entries} />
                )}
              </div>
            )}
          </MapPanel>
          <ConditionsPanel key={`${JSON.stringify(field)}-${historyPlot?.id ?? "campo"}`} field={field} plot={historyPlot} />
        </div>
      </div>
      {plansOpen && historyPlot && (
        <RotationPlansDialog field={field} plot={historyPlot} onClose={() => setPlansOpen(false)} />
      )}
      {historyOpen && historyPlot && (
        <HistoryDialog plot={historyPlot} plotCount={plots.length} onClose={() => setHistoryOpen(false)} onSave={saveHistory} />
      )}
      {drawing.mode && (
        <DrawBar mode={drawing.mode} count={drawing.count} onUndo={drawing.undo} onCancel={drawing.cancel} onFinish={drawing.finish} />
      )}
      {toast && <div className="toast" role="status">{toast.text}</div>}
    </main>
  );
}
