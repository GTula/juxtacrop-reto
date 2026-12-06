import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import Preferences, { DEFAULT_PREFS } from "../../src/components/Preferences.jsx";
import { CropDock, PlanPanel, explainPlan, planningSeasons, scoreIn, seasonFromIndex } from "../../src/components/RotationPlanner.jsx";

afterEach(cleanup);

describe("temporadas", () => {
  it("planifica 6 temporadas desde la próxima que se puede sembrar", () => {
    expect(planningSeasons(new Date(2026, 11, 4)).map((s) => s.id)).toEqual([
      "2027-winter", "2027-summer", "2028-winter", "2028-summer", "2029-winter", "2029-summer"]);
    expect(planningSeasons(new Date(2026, 6, 1))[0].id).toBe("2026-summer");
    expect(seasonFromIndex(2027 * 2 + 1)).toMatchObject({ name: "Verano 2027/28", short: "Ver 27/28" });
  });
});

const option = (crop, score, dry, wet) => ({
  crop, fits: true, score, climate: { score }, soil: null, rotation: { findings: [] }, reasons: [],
  scenarios: { dry: { score: dry, rainfall: 400 }, normal: { score, rainfall: 600 }, wet: { score: wet, rainfall: 800 }, years: 25 },
});

describe("escenarios de lluvia", () => {
  it("usa el puntaje del escenario elegido; el normal es el principal", () => {
    const row = option("wheat", 74, 40, 75);
    expect(scoreIn(row, "normal")).toBe(74);
    expect(scoreIn(row, "dry")).toBe(40);
    expect(scoreIn({ score: 70, scenarios: { dry: 50, normal: 70, wet: 72 } }, "dry")).toBe(50); // plan
    expect(scoreIn(null, "dry")).toBeNull();
  });

  it("la lista de cultivos se reordena según el año y oculta los excluidos", () => {
    const check = { seasons: [{ season: "2027-winter", options: [option("wheat", 74, 40, 75), option("ryegrass", 73, 63, 73), option("vetch", 85, 45, 88)] }] };
    const props = { plot: { name: "Norte" }, season: { id: "2027-winter", name: "Invierno 2027" }, check,
      catalog: [{ id: "wheat", name: "Trigo" }, { id: "ryegrass", name: "Raigrás anual" }, { id: "vetch", name: "Vicia" }], onAssign: () => {} };
    const names = () => [...document.querySelectorAll(".crop-name")].map((e) => e.textContent);

    render(<CropDock {...props} excluded={["vetch"]} />);
    expect(names()).toEqual(["Trigo", "Raigrás anual"]);
    cleanup();
    render(<CropDock {...props} excluded={["vetch"]} year="dry" />);
    expect(names()).toEqual(["Raigrás anual", "Trigo"]);
    expect(screen.getByText(/año seco/)).toBeTruthy();
  });
});

describe("preferencias", () => {
  const catalog = ["wheat", "barley", "oats", "soybean", "corn"].map((id, i) => ({ id, name: id, season: i < 3 ? "winter" : "summer" }));

  it("guarda los cultivos excluidos y el riego", () => {
    const onSave = vi.fn();
    render(<Preferences prefs={DEFAULT_PREFS} catalog={catalog} onSave={onSave} onClose={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: /soybean/ }));
    fireEvent.click(screen.getByRole("button", { name: "Sí" }));
    fireEvent.click(screen.getByRole("button", { name: "Generar rotaciones" }));
    expect(onSave).toHaveBeenCalledWith({ irrigation: true, excludedCrops: ["soybean"], confirmed: true });
  });

  it("pide al menos 3 cultivos para poder rotar", () => {
    render(<Preferences prefs={DEFAULT_PREFS} catalog={catalog} onSave={() => {}} onClose={() => {}} />);
    for (const id of ["wheat", "barley", "oats"]) fireEvent.click(screen.getByRole("button", { name: new RegExp(id) }));
    expect(screen.getByRole("button", { name: "Generar rotaciones" }).disabled).toBe(true);
    expect(screen.getByText(/al menos 3 cultivos/)).toBeTruthy();
  });
});

describe("por qué esta rotación (RF-16)", () => {
  const plot = { id: "p1", name: "Parcela 1", planSource: "a1" };
  const alt = {
    id: "a1", score: 71, scenarios: { dry: 52, normal: 71, wet: 72 }, reason: "Puntaje medio 71.",
    evidence: [{ statement: "Invierno 2027: Trigo", value: "74/100", source: "Motor de aptitud" }],
    benefits: ["Bien: soja antes de trigo."], risks: ["Trigo 2 inviernos seguidos."], gaps: ["No considera precios."],
  };

  it("muestra los cinco apartados de la alternativa elegida", () => {
    render(<PlanPanel plot={plot} alts={[alt]} catalog={[]} onClose={() => {}} />);
    for (const t of ["Motivo", "Evidencia", "Beneficios", "Riesgos", "Vacíos de información"]) screen.getByText(t);
    screen.getByText("Puntaje medio 71.");
    screen.getByText("74/100");
    screen.getByText("Fuente: Motor de aptitud");
    screen.getByText("No considera precios.");
  });

  it("explica un plan propio con el chequeo del plan", () => {
    const check = {
      score: 60, scenarios: { dry: 40, normal: 60, wet: 62 }, benefits: [], risks: ["Riesgo"],
      empty: ["2028-winter"],
      seasons: [{ season: "2027-winter", chosen: { crop: "wheat", fits: true, score: 60, gaps: ["Sin dato X"] } }],
    };
    const info = explainPlan({ ...plot, planSource: "custom" }, [alt], check, [{ id: "wheat", name: "Trigo" }]);
    expect(info.title).toBe("Mi plan");
    expect(info.evidence[0]).toMatchObject({ statement: "Invierno 2027: Trigo", value: "60/100" });
    expect(info.gaps).toEqual(["Sin cultivo elegido en Invierno 2028.", "Sin dato X"]);
  });
});
