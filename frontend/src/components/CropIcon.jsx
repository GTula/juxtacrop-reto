import { cropStyle } from "../utils/crops.js";

// Dibujos simples de cada tipo de cultivo (trazo y relleno con el color del cultivo).
const SHAPES = {
  // Espiga: trigo, cebada, avena, raigrás, sorgo
  grain: (
    <>
      <path d="M12 21V6" />
      <path d="M12 8c-2-1-3-3-3-5 2 0 3 2 3 5zM12 8c2-1 3-3 3-5-2 0-3 2-3 5z" className="fill" />
      <path d="M12 12c-2-1-3-3-3-5 2 0 3 2 3 5zM12 12c2-1 3-3 3-5-2 0-3 2-3 5z" className="fill" />
      <path d="M12 16c-2-1-3-3-3-5 2 0 3 2 3 5zM12 16c2-1 3-3 3-5-2 0-3 2-3 5z" className="fill" />
    </>
  ),
  // Choclo
  corn: (
    <>
      <path d="M12 4c3 0 4 4 4 8s-1 7-4 7-4-3-4-7 1-8 4-8z" className="fill" />
      <path d="M10 8h4M9.5 11h5M9.5 14h5M10 17h4" />
      <path d="M8 20c-2-2-3-6-2-9M16 20c2-2 3-6 2-9" />
    </>
  ),
  // Vaina: soja, arveja, vicia
  pod: (
    <>
      <path d="M5 18C7 9 13 5 19 5c0 6-4 12-13 14z" className="fill" />
      <circle cx="10" cy="14" r="1.6" /><circle cx="13" cy="11" r="1.6" /><circle cx="16" cy="8" r="1.6" />
    </>
  ),
  // Girasol
  sunflower: (
    <>
      <path d="M12 3l1.5 3.2L17 5l-.6 3.4L20 9.5 17.5 12 20 14.5l-3.6 1.1.6 3.4-3.5-1.2L12 21l-1.5-3.2L7 19l.6-3.4L4 14.5 6.5 12 4 9.5l3.6-1.1L7 5l3.5 1.2z" className="fill" />
      <circle cx="12" cy="12" r="3.2" className="center" />
    </>
  ),
  // Colza: flor de cuatro pétalos
  flower: (
    <>
      <circle cx="12" cy="7" r="3.2" className="fill" /><circle cx="17" cy="12" r="3.2" className="fill" />
      <circle cx="12" cy="17" r="3.2" className="fill" /><circle cx="7" cy="12" r="3.2" className="fill" />
      <circle cx="12" cy="12" r="1.8" className="center" />
    </>
  ),
  // Arroz: granos
  rice: (
    <>
      <ellipse cx="9" cy="9" rx="2.2" ry="3.6" transform="rotate(-25 9 9)" className="fill" />
      <ellipse cx="15" cy="9" rx="2.2" ry="3.6" transform="rotate(25 15 9)" className="fill" />
      <ellipse cx="12" cy="16" rx="2.2" ry="3.6" className="fill" />
    </>
  ),
  // Trébol y alfalfa: tres hojas
  clover: (
    <>
      <path d="M12 12c-4-1-6-4-4-6s4 0 4 3c0-3 2-5 4-3s0 5-4 6z" className="fill" />
      <path d="M12 12c-3 1-6 4-4 6s4-1 4-4" className="fill" />
      <path d="M12 12c3 1 6 4 4 6s-4-1-4-4" className="fill" />
      <path d="M12 12v9" />
    </>
  ),
};

const KIND = {
  wheat: "grain", barley: "grain", oats: "grain", ryegrass: "grain", sorghum: "grain",
  corn: "corn", soybean: "pod", pea: "pod", vetch: "pod",
  sunflower: "sunflower", canola: "flower", rice: "rice", redclover: "clover", alfalfa: "clover", pasturemix: "clover",
};

export default function CropIcon({ crop, size = 22 }) {
  if (!crop) return <span className="crop-icon empty" style={{ width: size, height: size }} aria-hidden="true" />;
  return (
    <svg className="crop-icon" viewBox="0 0 24 24" width={size} height={size} style={{ "--c": cropStyle(crop).color }} aria-hidden="true">
      {SHAPES[KIND[crop] ?? "grain"]}
    </svg>
  );
}
