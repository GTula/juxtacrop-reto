// Herramienta de dibujo: clic para marcar vértices; se cierra tocando el primero, con doble clic,
// Enter o "Terminar". Backspace / Ctrl+Z deshace y Esc cancela.
import { useCallback, useEffect, useRef, useState } from "react";
import L from "leaflet";
import { hasCrossedEdges, outline } from "../utils/geometry.js";

const CLOSE_PX = 14; // distancia al primer vértice para cerrar
const REPEAT_PX = 6; // clics más cercanos que esto se ignoran
const COLORS = { field: "#F7F8F4", plot: "#C5E68F" };

export function useDrawing(map, { onFinish, onError }) {
  const [mode, setMode] = useState(null); // null | "field" | "plot"
  const [count, setCount] = useState(0);
  const session = useRef(null);
  // Los eventos del mapa viven más que un render: se leen siempre las funciones actuales
  const callbacks = useRef({});
  callbacks.current = { onFinish, onError };

  const orderedRing = useCallback((points) => outline(points, (p) => map.latLngToContainerPoint(p)), [map]);

  const cancel = useCallback(() => {
    const current = session.current;
    if (!current) return;
    map.off(current.events);
    current.layers.remove();
    map.doubleClickZoom.enable();
    map.getContainer().classList.remove("drawing");
    session.current = null;
    setMode(null);
    setCount(0);
  }, [map]);

  const finish = useCallback(() => {
    const current = session.current;
    if (!current) return;
    if (current.points.length < 3) return callbacks.current.onError("Marcá al menos 3 puntos para cerrar la forma.");
    const ring = orderedRing(current.points).map((p) => [p.lng, p.lat]);
    ring.push(ring[0]);
    const polygon = { type: "Polygon", coordinates: [ring] };
    if (hasCrossedEdges(polygon)) return callbacks.current.onError("Los lados se cruzan. Deshacé un punto y volvé a intentar.");
    const finished = current.mode;
    cancel();
    callbacks.current.onFinish(finished, polygon);
  }, [cancel, orderedRing]);

  // Muestra dónde quedaría el próximo vértice: vecino anterior → cursor → vecino siguiente
  const updateGuide = useCallback(
    (cursor) => {
      const { points, guide } = session.current;
      if (!points.length || !cursor) return guide.setLatLngs([]);
      if (points.length === 1) return guide.setLatLngs([points[0], cursor]);
      const ring = orderedRing([...points, cursor]);
      const k = ring.indexOf(cursor);
      guide.setLatLngs([ring[(k - 1 + ring.length) % ring.length], cursor, ring[(k + 1) % ring.length]]);
    },
    [orderedRing],
  );

  const redraw = useCallback(
    (cursor) => {
      const { points, shape, vertices } = session.current;
      shape.setLatLngs(orderedRing(points));
      vertices.clearLayers();
      points.forEach((point, i) => {
        L.circleMarker(point, {
          radius: i === 0 ? 7 : 4,
          color: "#fff",
          weight: 2,
          interactive: false,
          fillColor: i === 0 && points.length >= 3 ? "#7BA568" : "#2E4A2B",
          fillOpacity: 1,
        }).addTo(vertices);
      });
      updateGuide(cursor);
      setCount(points.length);
    },
    [orderedRing, updateGuide],
  );

  const undo = useCallback(() => {
    if (!session.current?.points.length) return;
    session.current.points.pop();
    redraw(null);
  }, [redraw]);

  const start = useCallback(
    (nextMode) => {
      const wasActive = session.current?.mode;
      cancel();
      if (wasActive === nextMode) return; // el mismo botón apaga la herramienta

      const color = COLORS[nextMode];
      const shape = L.polygon([], {
        color, weight: 3, dashArray: nextMode === "field" ? "8 6" : null,
        fillColor: color, fillOpacity: 0.15, interactive: false,
      });
      const guide = L.polyline([], { color, weight: 2, dashArray: "4 6", opacity: 0.9, interactive: false });
      const vertices = L.layerGroup();
      const events = {
        click: (event) => {
          const { points } = session.current;
          const pixel = map.latLngToContainerPoint(event.latlng);
          const near = (p, limit) => pixel.distanceTo(map.latLngToContainerPoint(p)) < limit;
          if (points.length >= 3 && near(points[0], CLOSE_PX)) return finish();
          if (points.some((p) => near(p, REPEAT_PX))) return;
          points.push(event.latlng);
          redraw(event.latlng);
        },
        mousemove: (event) => updateGuide(event.latlng),
        dblclick: (event) => {
          L.DomEvent.stop(event);
          finish();
        },
      };

      session.current = { mode: nextMode, points: [], shape, guide, vertices, events, layers: L.layerGroup([shape, guide, vertices]).addTo(map) };
      map.doubleClickZoom.disable();
      map.getContainer().classList.add("drawing");
      map.on(events);
      setMode(nextMode);
    },
    [map, cancel, finish, redraw, updateGuide],
  );

  useEffect(() => {
    if (!mode) return;
    const onKey = (event) => {
      if (/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement?.tagName)) return;
      const isUndo = event.key === "Backspace" || (event.key === "z" && (event.ctrlKey || event.metaKey));
      const action = event.key === "Escape" ? cancel : event.key === "Enter" ? finish : isUndo ? undo : null;
      if (!action) return;
      event.preventDefault();
      action();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [mode, cancel, finish, undo]);

  return { mode, count, start, cancel, finish, undo };
}
