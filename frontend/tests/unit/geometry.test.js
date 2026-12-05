import { describe, expect, it } from "vitest";
import { addPlot, areaHa, splitField } from "../../src/utils/geometry.js";

// Cuadrado de ~1 km de lado en Río Negro
const FIELD = { type: "Polygon", coordinates: [[[-57.72, -32.76], [-57.709, -32.76], [-57.709, -32.751], [-57.72, -32.751], [-57.72, -32.76]]] };
const square = (w, s, d) => ({ type: "Polygon", coordinates: [[[w, s], [w + d, s], [w + d, s + d], [w, s + d], [w, s]]] });

describe("geometría del campo", () => {
  it("calcula la superficie en hectáreas", () => {
    expect(areaHa(FIELD)).toBeGreaterThan(90);
    expect(areaHa(FIELD)).toBeLessThan(115);
  });

  it("divide el campo en franjas que suman su superficie", () => {
    const plots = splitField(FIELD, 3);
    expect(plots).toHaveLength(3);
    const total = plots.reduce((sum, p) => sum + areaHa(p.geometry), 0);
    expect(total).toBeCloseTo(areaHa(FIELD), 0);
  });

  it("no acepta parcelas fuera del campo y recorta las que se superponen", () => {
    expect(addPlot(FIELD, [], square(-57.6, -32.6, 0.002))).toBeNull();
    const first = addPlot(FIELD, [], square(-57.719, -32.759, 0.004));
    const second = addPlot(FIELD, first.plots, square(-57.717, -32.759, 0.004));
    expect(second.trimmed).toBe(1);
    expect(second.plots).toHaveLength(2);
  });
});
