// Geometría del trazado de campo y parcelas (portada de demo/js/app.js).
import * as turf from "@turf/turf";

export const MIN_PLOT_M2 = 200;

function segmentsCross(a, b, c, d) {
  const side = (p, q, r) => Math.sign((q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x));
  return side(a, b, c) * side(a, b, d) < 0 && side(c, d, a) * side(c, d, b) < 0;
}

function isSimpleRing(ring) {
  const n = ring.length;
  for (let i = 0; i < n; i++) {
    for (let j = i + 2; j < n; j++) {
      if (i === 0 && j === n - 1) continue; // lados contiguos por el cierre
      if (segmentsCross(ring[i], ring[(i + 1) % n], ring[j], ring[(j + 1) % n])) return false;
    }
  }
  return true;
}

const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

/**
 * Ordena los vértices para que el contorno no se cruce: respeta el orden de los clics si ya cierra
 * bien; si no, inserta cada vértice donde agrega el menor desvío. El primero queda primero.
 * @param points vértices en cualquier formato
 * @param project convierte un vértice a píxeles {x, y}
 */
export function outline(points, project) {
  if (points.length < 4) return points.slice();
  const pixels = new Map(points.map((p) => [p, project(p)]));
  const simple = (ring) => isSimpleRing(ring.map((p) => pixels.get(p)));
  if (simple(points)) return points.slice();

  const ring = points.slice(0, 3);
  for (const point of points.slice(3)) {
    const c = pixels.get(point);
    let best = null;
    for (let i = 0; i < ring.length; i++) {
      const candidate = [...ring.slice(0, i + 1), point, ...ring.slice(i + 1)];
      if (!simple(candidate)) continue;
      const a = pixels.get(ring[i]);
      const b = pixels.get(ring[(i + 1) % ring.length]);
      const cost = distance(a, c) + distance(c, b) - distance(a, b);
      if (!best || cost < best.cost) best = { index: i + 1, cost };
    }
    ring.splice(best ? best.index : ring.length, 0, point);
  }
  return ring;
}

export const areaHa = (geometry) => turf.area(geometry) / 10000;

const intersect = (a, b) => turf.intersect(turf.featureCollection([turf.feature(a), turf.feature(b)]))?.geometry;
const difference = (a, b) => turf.difference(turf.featureCollection([turf.feature(a), turf.feature(b)]))?.geometry;

/** Recorta una geometría al campo; null si lo que queda dentro es demasiado chico. */
export function clipToField(field, geometry) {
  const inside = intersect(field, geometry);
  return inside && turf.area(inside) >= MIN_PLOT_M2 ? inside : null;
}

function nextNumber(plots) {
  return 1 + plots.reduce((max, plot) => Math.max(max, Number(plot.id.split("-")[1]) || 0), 0);
}

/**
 * Agrega una parcela recortada al campo. La nueva le quita superficie a las que pisa,
 * así las parcelas nunca se superponen.
 * @returns null si queda fuera del campo; si no, { plots, plot, trimmed }
 */
export function addPlot(field, plots, geometry) {
  const clipped = clipToField(field, geometry);
  if (!clipped) return null;

  let trimmed = 0;
  const kept = plots.flatMap((other) => {
    const overlap = intersect(other.geometry, clipped);
    if (!overlap || turf.area(overlap) < 1) return [other];
    trimmed += 1;
    const rest = difference(other.geometry, clipped);
    return rest && turf.area(rest) >= MIN_PLOT_M2 ? [{ ...other, geometry: rest }] : [];
  });

  const number = nextNumber(plots);
  const plot = { id: `parcela-${number}`, name: `Parcela ${number}`, geometry: clipped };
  return { plots: [...kept, plot], plot, trimmed };
}

/** Divide el campo en franjas a lo largo de su eje más largo. */
export function splitField(field, count) {
  const [west, south, east, north] = turf.bbox(field);
  const vertical = (east - west) * Math.cos((((south + north) / 2) * Math.PI) / 180) >= north - south;
  const pad = 0.001;
  const plots = [];
  for (let i = 0; i < count; i++) {
    const box = vertical
      ? [west + ((east - west) * i) / count, south - pad, west + ((east - west) * (i + 1)) / count, north + pad]
      : [west - pad, south + ((north - south) * i) / count, east + pad, south + ((north - south) * (i + 1)) / count];
    const clipped = clipToField(field, turf.bboxPolygon(box).geometry);
    if (clipped) {
      const number = plots.length + 1;
      plots.push({ id: `parcela-${number}`, name: `Parcela ${number}`, geometry: clipped });
    }
  }
  return plots;
}

/** Punto [lng, lat] para la etiqueta: dentro de la parcela, en su parte más grande. */
export function labelPoint(geometry) {
  let target = geometry;
  if (geometry.type === "MultiPolygon") {
    target = geometry.coordinates
      .map((coordinates) => ({ type: "Polygon", coordinates }))
      .sort((a, b) => turf.area(b) - turf.area(a))[0];
  }
  const centroid = turf.centroid(target);
  const point = turf.booleanPointInPolygon(centroid, target) ? centroid : turf.pointOnFeature(target);
  return point.geometry.coordinates;
}

export const hasCrossedEdges = (polygon) => turf.kinks(polygon).features.length > 0;
