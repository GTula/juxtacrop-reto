// Campo de ejemplo (el mismo de la demo): potreros reales trazados sobre imágenes de Esri en Río Negro.
// Los cultivos y el historial son ficticios.
const DEMO = [{"name": "Potrero norte", "history": ["soybean", "wheat", "soybean", "fallow", "soybean", "wheat"], "ring": [[-57.714186, -32.746136], [-57.709132, -32.745991], [-57.708467, -32.746821], [-57.707984, -32.747832], [-57.707748, -32.748581], [-57.707148, -32.749348], [-57.706536, -32.750205], [-57.706053, -32.751333], [-57.705967, -32.752326], [-57.714261, -32.746298], [-57.714186, -32.746136]]}, {"name": "Potrero oeste", "history": ["soybean", "fallow", "soybean", "fallow", "soybean", "fallow"], "ring": [[-57.714497, -32.746479], [-57.714658, -32.7472], [-57.715366, -32.750025], [-57.715151, -32.750575], [-57.713435, -32.75118], [-57.71086, -32.751063], [-57.709433, -32.750684], [-57.709057, -32.750431], [-57.714497, -32.746479]]}, {"name": "Potrero este", "history": ["corn", "oats", "soybean", "wheat", "sunflower", "fallow"], "ring": [[-57.707577, -32.746172], [-57.707169, -32.745937], [-57.705678, -32.745847], [-57.704283, -32.746145], [-57.702566, -32.74684], [-57.702105, -32.748085], [-57.702105, -32.750386], [-57.702427, -32.751378], [-57.703103, -32.75293], [-57.704873, -32.753192], [-57.705356, -32.75219], [-57.705731, -32.751423], [-57.706214, -32.750521], [-57.707019, -32.749303], [-57.707641, -32.748536], [-57.707684, -32.747092], [-57.707577, -32.746172]]}];

export const SAMPLE_PLACE = { name: "Campo de ejemplo · Río Negro (ficticio)", latitude: -32.7495, longitude: -57.7087 };

const seasonIndex = (id) => Number(id.slice(0, 4)) * 2 + Number(id.endsWith("-summer"));
const seasonId = (i) => `${Math.floor(i / 2)}-${i % 2 ? "summer" : "winter"}`;

/** Campo y parcelas de ejemplo, con el historial alineado a las 6 temporadas anteriores a `firstSeason`. */
export function sampleFarm(firstSeason, knownCrops) {
  const past = Array.from({ length: 6 }, (_, k) => seasonId(seasonIndex(firstSeason) - 6 + k));
  const plots = DEMO.map((plot, i) => {
    // En la demo se alternan verano (posiciones pares) e invierno (impares)
    const byKind = { summer: plot.history.filter((_, k) => k % 2 === 0), winter: plot.history.filter((_, k) => k % 2 === 1) };
    const used = { summer: 0, winter: 0 };
    const entries = past.map((season) => {
      const kind = season.endsWith("summer") ? "summer" : "winter";
      return { season, crop: byKind[kind][used[kind]++] };
    }).filter((e) => knownCrops.has(e.crop));
    const id = `demo-${i + 1}`;
    return {
      id, name: plot.name,
      geometry: { type: "Polygon", coordinates: [plot.ring] },
      history: { plotId: id, status: entries.length ? "known" : "unknown", entries },
    };
  });
  const all = plots.flatMap((p) => p.geometry.coordinates[0]);
  const lons = all.map((c) => c[0]), lats = all.map((c) => c[1]);
  const pad = 0.0004;
  const [w, e, s, n] = [Math.min(...lons) - pad, Math.max(...lons) + pad, Math.min(...lats) - pad, Math.max(...lats) + pad];
  const field = { type: "Polygon", coordinates: [[[w, s], [e, s], [e, n], [w, n], [w, s]]] };
  return { field, plots };
}
