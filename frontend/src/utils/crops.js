// Color de cada cultivo, para el mapa, la barra y la lista de cultivos.
export const CROP_STYLE = {
  soybean: { color: "#8DB255" },
  corn: { color: "#E8B93C" },
  sorghum: { color: "#C2703D" },
  sunflower: { color: "#F2C230" },
  rice: { color: "#7FC4C9" },
  wheat: { color: "#D9A75B" },
  barley: { color: "#C9B26B" },
  oats: { color: "#A9C27A" },
  canola: { color: "#E6D43A" },
  pea: { color: "#6FAE5C" },
  ryegrass: { color: "#5E9E62" },
  vetch: { color: "#7E79B8" },
  redclover: { color: "#C46A8A" },
  alfalfa: { color: "#8E6FB5" },
  pasturemix: { color: "#4F8A5B" },
};

export const cropStyle = (id) => CROP_STYLE[id] ?? { color: "#9AA89A" };
