// Dibuja en el mapa el campo, las parcelas y sus etiquetas.
import { useEffect } from "react";
import L from "leaflet";
import { areaHa, labelPoint } from "../utils/geometry.js";
import { formatHa } from "../utils/format.js";

const plotStyle = (selected) => ({
  color: selected ? "#E9F5C9" : "#FFFFFF",
  weight: selected ? 4 : 2,
  opacity: 0.95,
  fillColor: selected ? "#C5E68F" : "#FFFFFF",
  fillOpacity: selected ? 0.3 : 0.12,
});

// Se arma con nodos y textContent: el nombre lo escribe el usuario
function label(plot, selected) {
  const box = document.createElement("div");
  box.className = selected ? "plot-tag active" : "plot-tag";
  const name = document.createElement("b");
  name.textContent = plot.name;
  const size = document.createElement("small");
  size.textContent = formatHa(areaHa(plot.geometry));
  box.append(name, size);
  return L.divIcon({ className: "plot-label", iconSize: null, html: box });
}

export function useFieldLayers(map, field, plots, selectedId, onSelect) {
  useEffect(() => {
    if (!map || !field) return;
    const layer = L.geoJSON(field, {
      style: { color: "#F7F8F4", weight: 3, dashArray: "8 6", fillOpacity: 0.04 },
      interactive: false,
    }).addTo(map);
    return () => layer.remove();
  }, [map, field]);

  useEffect(() => {
    if (!map) return;
    const group = L.layerGroup().addTo(map);
    plots.forEach((plot) => {
      const selected = plot.id === selectedId;
      L.geoJSON(plot.geometry, { style: plotStyle(selected) })
        .on("click", () => onSelect(plot.id))
        .addTo(group);
      const [lng, lat] = labelPoint(plot.geometry);
      L.marker([lat, lng], { icon: label(plot, selected), interactive: false }).addTo(group);
    });
    return () => group.remove();
  }, [map, plots, selectedId, onSelect]);
}
