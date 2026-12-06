import { useCallback, useEffect, useRef, useState } from "react";
import L from "leaflet";
import { booleanPointInPolygon } from "@turf/turf";
import "leaflet/dist/leaflet.css";
import "./styles/demo.css";
import "./styles/tour.css";
import "./app.css";
import logoMark from "./assets/logo-mark.svg";
import { CROP_DRAG_TYPE, CropDock, PlanBar, PlanPanel, SeasonPanel, planningSeasons, usePlanning } from "./components/RotationPlanner.jsx";
import Tour from "./components/Tour.jsx";
import Preferences, { DEFAULT_PREFS } from "./components/Preferences.jsx";
import { SAMPLE_PLACE, sampleFarm } from "./utils/sampleFarm.js";
import DrawBar from "./components/DrawBar.jsx";
import FieldPanel from "./components/FieldPanel.jsx";
import ConditionsPanel from "./components/ConditionsPanel.jsx";
import HistoryDialog from "./components/HistoryDialog.jsx";
import SearchCard from "./components/SearchCard.jsx";
import { useDrawing } from "./hooks/useDrawing.js";
import { useFieldLayers } from "./hooks/useFieldLayers.js";
import { exportReport, getCrops, saveField } from "./services/api.js";
import { formatHa } from "./utils/format.js";
import { addPlot, areaHa, splitField } from "./utils/geometry.js";

const START = [-33.1, -56.0];
const DRAFT_KEY = "juxtacrop.draft";
const PREFS_KEY = "juxtacrop.prefs";

function loadPrefs() {
  try {
    return { ...DEFAULT_PREFS, ...JSON.parse(sessionStorage.getItem(PREFS_KEY) ?? "{}") };
  } catch {
    return DEFAULT_PREFS;
  }
}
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
  const [prefs, setPrefs] = useState(loadPrefs);
  const [prefsOpen, setPrefsOpen] = useState(false);
  const [year, setYear] = useState("normal"); // escenario de lluvia que se muestra
  const [playing, setPlaying] = useState(false);
  const [tourOpen, setTourOpen] = useState(false);
  const [sheet, setSheet] = useState(null); // "season" | "climate" | "field" | null
  const [dragging, setDragging] = useState(false);
  const [seasons] = useState(planningSeasons);
  const [season, setSeason] = useState(seasons[0].id);
  const [catalog, setCatalog] = useState([]);
  const [searchOpen, setSearchOpen] = useState(false);
  const [place, setPlace] = useState(null);
  const [savedId, setSavedId] = useState("");
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState(null);
  const [exporting, setExporting] = useState("");

  const notify = useCallback((text) => setToast({ text }), []);
  const catalogRef = useRef(catalog);
  catalogRef.current = catalog;
  const cropName = (id) => catalogRef.current.find((c) => c.id === id)?.name ?? id;

  // Si el plan se cargó antes que el catálogo, completa los nombres de los cultivos
  useEffect(() => {
    if (!catalog.length) return;
    setDraft((current) => ({
      ...current,
      plots: current.plots.map((plot) => !plot.plan ? plot : {
        ...plot,
        plan: Object.fromEntries(Object.entries(plot.plan).map(([id, crop]) => [id, { ...crop, name: catalog.find((c) => c.id === crop.id)?.name ?? crop.name }])),
      }),
    }));
  }, [catalog]);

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
  useFieldLayers(map, field, plots, selectedId, select, season);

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

  const showPlanner = Boolean(historyPlot) && !drawing.mode;
  const currentSeason = seasons.find((s) => s.id === season) ?? seasons[0];
  const { suggestions, checks } = usePlanning({ field, plots, seasons, prefs, onApply: applyAlternative, notify });

  useEffect(() => {
    try { sessionStorage.setItem(PREFS_KEY, JSON.stringify(prefs)); } catch { /* solo en memoria */ }
  }, [prefs]);
  // Con las parcelas listas, antes de la primera recomendación se piden las preferencias
  useEffect(() => {
    if (plots.length && !prefs.confirmed && !drawing.mode && catalog.length && !tourOpen) setPrefsOpen(true);
  }, [plots.length, prefs.confirmed, drawing.mode, catalog.length, tourOpen]);

  useEffect(() => { loadCatalog(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // ▶ Simular: recorre las 6 temporadas en el mapa
  useEffect(() => {
    if (!playing) return undefined;
    const timer = setInterval(() => {
      setSeason((current) => {
        const i = seasons.findIndex((s) => s.id === current);
        if (i >= seasons.length - 1) { setPlaying(false); return current; }
        return seasons[i + 1].id;
      });
    }, 1300);
    return () => clearInterval(timer);
  }, [playing, seasons]);

  function loadSample() {
    const sample = sampleFarm(seasons[0].id, new Set(catalogRef.current.map((c) => c.id).concat(["soybean", "wheat", "corn", "oats", "sunflower"])));
    setLocated(true);
    setSearchOpen(false);
    setPlace(SAMPLE_PLACE);
    change(sample);
    setSelectedId(sample.plots[0].id);
    setSavedId("");
    if (map) fit(map, sample.field);
    notify("Campo de ejemplo en Río Negro: potreros reales, cultivos ficticios.");
  }

  function applyAll() {
    plots.forEach((p) => { const alt = suggestions?.byPlot?.[p.id]?.[0]; if (alt) applyAlternative(p.id, alt); });
    notify("Rotación recomendada en todas las parcelas.");
  }

  function varyAll() {
    plots.forEach((p, i) => { const alts = suggestions?.byPlot?.[p.id] ?? []; if (alts.length) applyAlternative(p.id, alts[i % alts.length]); });
    notify("Cada parcela con una rotación distinta: si a un cultivo le va mal, no afecta a todo el campo.");
  }

  async function loadCatalog() {
    try {
      setCatalog((await getCrops()).crops);
    } catch (error) {
      notify(`No se pudo cargar el catálogo de cultivos. ${error.message}`);
    }
  }

  function applyAlternative(plotId, alternative) {
    setDraft((current) => ({
      ...current,
      plots: current.plots.map((plot) => plot.id !== plotId ? plot : {
        ...plot,
        planSource: alternative.id,
        plan: Object.fromEntries(alternative.assignments.map(({ season: id, crop }) => [id, { id: crop, name: cropName(crop) }])),
      }),
    }));
  }

  function assignCrop(plotId, crop, seasonId = season) {
    setDraft((current) => ({
      ...current,
      plots: current.plots.map((plot) => {
        if (plot.id !== plotId) return plot;
        const plan = { ...plot.plan };
        if (crop) plan[seasonId] = { id: crop.id, name: cropName(crop.id) };
        else delete plan[seasonId];
        return { ...plot, plan, planSource: "custom" };
      }),
    }));
    setSelectedId(plotId);
  }

  function dropCrop(event) {
    if (!map || !event.dataTransfer.types.includes(CROP_DRAG_TYPE)) return;
    event.preventDefault();
    const id = event.dataTransfer.getData(CROP_DRAG_TYPE);
    const crop = catalog.find((entry) => entry.id === id);
    if (!crop) return;
    const { lng, lat } = map.mouseEventToLatLng(event.nativeEvent);
    const target = plots.find(({ geometry }) => booleanPointInPolygon([lng, lat], geometry));
    setDragging(false);
    if (target) {
      assignCrop(target.id, crop);
      notify(`${crop.name} en ${target.name} · ${seasons.find((s) => s.id === season)?.name}`);
    } else notify("Soltá el cultivo dentro de una parcela.");
  }

  const tourSteps = [
    { title: "Encontrá tu campo", text: "Buscá una localidad o coordenadas, usá tu ubicación, o probá el campo de ejemplo de Río Negro.", target: ".search-card",
      enter: () => { if (!field) setSearchOpen(true); }, ready: () => Boolean(place || field), waiting: "Elegí una localidad o el campo de ejemplo." },
    { title: "Dibujá el campo y sus parcelas", text: "En «Campo» dibujás el borde marcando las esquinas en el mapa, y después lo dividís en parcelas.", target: ".side-sheet.left, .top-right",
      enter: () => setSheet("field"), ready: () => plots.length > 0, waiting: "Creá al menos una parcela." },
    { title: "Contanos cómo trabajás", text: "Antes de recomendar, elegís qué cultivos estás dispuesto a sembrar y si tenés riego. Lo cambiás cuando quieras en «···».", target: ".prefs-card, .plan-bar",
      enter: () => setSheet(null) },
    { title: "Elegí la parcela y la rotación", text: "Abajo elegís la parcela y una de las rotaciones recomendadas, con su puntaje de 0 a 100.", target: ".plan-bar", enter: () => setSheet(null) },
    { title: "¿Y si el año viene seco?", text: "En «Año» ves cómo cambian los puntajes en un año seco, normal o húmedo: cada uno es un año típico de un tercio de los años 2001–2025. Sirve para elegir una rotación que aguante una seca.", target: "#rbYear" },
    { title: "¿Por qué esta rotación?", text: "Este botón explica la rotación elegida: el motivo, la evidencia con su fuente, los beneficios, los riesgos y lo que todavía no sabemos.", target: "#rbWhy" },
    { title: "Mirá cada temporada", text: "Tocá una temporada de abajo: a la derecha ves por qué conviene ese cultivo, con el clima, el suelo y la rotación.", target: "#rbCircles" },
    { title: "Armá tu propio plan", text: "A la izquierda están los cultivos que mejor encajan en esa temporada. Arrastralos a una parcela del mapa o a una temporada de abajo, o tocalos para elegirlos.", target: ".crop-dock" },
    { title: "Simulá los 3 años", text: "Con el botón de play el mapa muestra cómo cambia cada parcela temporada a temporada.", target: "#simBtn" },
    { title: "Listo", text: "En «Clima y suelo» tenés los datos de la parcela. En «Exportar» descargás el informe en PDF o Excel. En «···» cambiás tus preferencias, cargás el historial o aplicás la rotación a todas las parcelas. Revisá las decisiones con un agrónomo.", target: ".top-right" },
  ];


  async function exportPlans(format) {
    setExporting(format);
    try {
      const blob = await exportReport({
        field, place: place?.name ?? null, startSeason: seasons[0].id,
        plots: plots.map((p) => ({
          id: p.id, name: p.name, geometry: p.geometry,
          plan: seasons.map((s) => ({ season: s.id, crop: p.plan?.[s.id]?.id ?? null })),
        })),
        history: plots.map((p) => p.history ?? { plotId: p.id, status: "unknown", entries: [] }),
        constraints: { irrigation: prefs.irrigation, excludedCrops: prefs.excludedCrops },
      }, format);
      const url = URL.createObjectURL(blob);
      const link = Object.assign(document.createElement("a"), {
        href: url, download: `juxtacrop-plan-${new Date().toISOString().slice(0, 10)}.${format}`,
      });
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      notify(format === "pdf" ? "Informe PDF descargado." : "Planilla Excel descargada.");
    } catch (error) {
      notify(`No se pudo exportar. ${error.message}`);
    } finally {
      setExporting("");
    }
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
    <main className={`app-shell ${dragging ? "dragging" : ""}`}>
      <div
        className="map"
        ref={mapNode}
        aria-label="Mapa satelital"
        onDragOver={(event) => {
          if (!event.dataTransfer.types.includes(CROP_DRAG_TYPE)) return;
          event.preventDefault();
          event.dataTransfer.dropEffect = "copy";
          if (!dragging) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={dropCrop}
      />
      <div className="top-left">
        <span className="brand-pill"><img className="brand-mark" src={logoMark} alt="" /><span className="brand-name">juxtacrop</span></span>
      </div>
      <nav className="top-right" aria-label="Herramientas">
        <button type="button" className={`top-btn ${sheet === "field" || !historyPlot ? "on" : ""}`} onClick={() => setSheet(sheet === "field" ? null : "field")}>Campo</button>
        <button type="button" className={`top-btn ${sheet === "climate" ? "on" : ""}`} disabled={!field} onClick={() => setSheet(sheet === "climate" ? null : "climate")}>Clima y suelo</button>
        <details className="export-menu">
          <summary className={`top-btn ${!plots.length || !prefs.confirmed ? "off" : ""}`}>{exporting ? "Exportando…" : "Exportar"}</summary>
          <div className="export-pop">
            <p>Todos los planes, alternativas y comparaciones, con escenarios seco, normal y húmedo.</p>
            <button type="button" disabled={Boolean(exporting) || !plots.length || !prefs.confirmed} onClick={(e) => { e.currentTarget.closest("details").open = false; exportPlans("pdf"); }}>
              <strong>PDF</strong><span>Informe para leer o imprimir</span></button>
            <button type="button" disabled={Boolean(exporting) || !plots.length || !prefs.confirmed} onClick={(e) => { e.currentTarget.closest("details").open = false; exportPlans("xlsx"); }}>
              <strong>Excel</strong><span>Todas las tablas para analizar</span></button>
          </div>
        </details>
        <button type="button" className="tour-help" onClick={() => setTourOpen(true)}>Tutorial</button>
      </nav>
      {showSearch && (
        <SearchCard
          onChoose={(place) => { setLocated(true); choose(place); }}
          onClose={() => { setLocated(true); setSearchOpen(false); }}
          onSample={loadSample}
        />
      )}

      {(sheet === "field" || (!historyPlot && !showSearch)) && (
        <aside className="side-sheet left" aria-label="Campo y parcelas">
          <header className="sheet-head">
            <div><h2>Campo</h2><p>{place?.name ?? "Sin ubicación"} · <button type="button" className="link" onClick={() => setSearchOpen(true)}>{place ? "cambiar" : "buscar"}</button></p></div>
            {historyPlot && <button type="button" className="sheet-close" onClick={() => setSheet(null)} aria-label="Cerrar">×</button>}
          </header>
          <div className="sheet-body">
            <FieldPanel field={field} plots={plots} selectedId={selectedId} mode={drawing.mode} saving={saving} saved={saved}
              onDraw={draw} onSplit={split} onClear={clearAll} onSelect={select}
              onRename={(id, name) => change({ plots: plots.map((p) => (p.id === id ? { ...p, name } : p)) })}
              onDelete={(id) => change({ plots: plots.filter((p) => p.id !== id) })} onSave={save} bare />
          </div>
        </aside>
      )}

      {sheet === "climate" && field && (
        <aside className="side-sheet" aria-label="Clima y suelo">
          <header className="sheet-head">
            <div><h2>Clima y suelo</h2><p>{historyPlot?.name ?? "Todo el campo"}</p></div>
            <button type="button" className="sheet-close" onClick={() => setSheet(null)} aria-label="Cerrar">×</button>
          </header>
          <div className="sheet-body"><ConditionsPanel key={`${JSON.stringify(field)}-${historyPlot?.id ?? "campo"}`} field={field} plot={historyPlot} bare /></div>
        </aside>
      )}

      {showPlanner && sheet !== "field" && (
        <CropDock plot={historyPlot} season={currentSeason} check={checks[historyPlot.id]} catalog={catalog} excluded={prefs.excludedCrops} year={year}
          onAssign={(id) => assignCrop(historyPlot.id, { id })} />
      )}

      {sheet === "plan" && historyPlot && (
        <PlanPanel plot={historyPlot} alts={suggestions?.byPlot?.[historyPlot.id]} check={checks[historyPlot.id]}
          catalog={catalog} year={year} onClose={() => setSheet(null)} />
      )}

      {sheet === "season" && historyPlot && (
        <SeasonPanel plot={historyPlot} season={currentSeason} check={checks[historyPlot.id]} catalog={catalog} year={year}
          onAssign={(id) => assignCrop(historyPlot.id, { id })} onClose={() => setSheet(null)} />
      )}

      {showPlanner && (
        <PlanBar
          plot={historyPlot} plots={plots} seasons={seasons} season={season}
          check={checks[historyPlot.id]} checks={checks} suggestions={suggestions} catalog={catalog}
          playing={playing}
          waiting={!prefs.confirmed} year={year} onYear={setYear}
          onPlay={() => { if (!playing) setSeason(seasons[0].id); setPlaying(!playing); }}
          onSeason={(id) => { setPlaying(false); setSeason(id); setSheet("season"); }}
          onSelectPlot={setSelectedId}
          onApply={applyAlternative} onApplyAll={applyAll} onVary={varyAll}
          onAssign={(id, seasonId) => { setSeason(seasonId); assignCrop(historyPlot.id, { id }, seasonId); }}
          onHistory={() => setHistoryOpen(true)} onPrefs={() => setPrefsOpen(true)}
          onExplain={() => setSheet(sheet === "plan" ? null : "plan")} explaining={sheet === "plan"}
        />
      )}
      {prefsOpen && catalog.length > 0 && (
        <Preferences prefs={prefs} catalog={catalog} onClose={() => setPrefsOpen(false)}
          onSave={(next) => { setPrefs(next); setPrefsOpen(false); }} />
      )}
      {tourOpen && <Tour steps={tourSteps} onClose={() => setTourOpen(false)} />}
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
