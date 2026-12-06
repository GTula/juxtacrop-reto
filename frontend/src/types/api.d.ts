// Tipos del contrato de la API. Deben coincidir con backend/app/schemas/contract.py

export type Variable = "rainfall" | "temperature" | "soilMoisture" | "vegetation" | "slope";
export type Scenario = "dry" | "normal" | "wet";
export type Priority = "organicMatter" | "water" | "erosion" | "nitrogen" | "pests" | "income";
/** Por ejemplo "2027-winter" */
export type Season = `${number}-${"summer" | "winter"}`;

export interface Polygon {
  type: "Polygon";
  /** [longitud, latitud] */
  coordinates: [number, number][][];
}

export interface MultiPolygon {
  type: "MultiPolygon";
  coordinates: [number, number][][][];
}

export interface Plot {
  id: string;
  geometry: Polygon | MultiPolygon;
}

export interface ReferencePeriod {
  /** AAAA-MM-DD */
  from: string;
  to: string;
}

export interface FieldRequest {
  field: Polygon;
  plots: Plot[];
  referencePeriod: ReferencePeriod;
}

export interface PlotHistory {
  plotId: string;
  status: "known" | "unknown";
  entries: { season: Season; crop: string }[];
}

export interface Assignment {
  plotId: string;
  season: Season;
  crop: string;
}

export interface Plan {
  id: string;
  name: string;
  assignments: Assignment[];
}

export interface PlanComparisonRequest extends FieldRequest {
  history: PlotHistory[];
  plans: [Plan, Plan];
  scenario: Scenario;
}

export interface RotationSuggestionRequest {
  field: Polygon;
  plots: Plot[];
  history: PlotHistory[];
  /** Primera temporada del plan; si falta, la próxima que todavía se puede planificar */
  startSeason?: Season;
  /** Todavía no cambian el resultado (tarjeta 8.2) */
  priorities?: Priority[];
  constraints?: { irrigation?: boolean; specializedMachinery?: boolean; livestock?: boolean; excludedCrops?: string[] };
}

export interface RotationCheckRequest {
  history: PlotHistory[];
}

export interface RotationFinding {
  rule:
    | "monoculture" | "cerealStubble" | "canolaRepeat" | "sclerotinia"
    | "noPastureOrCover" | "legumeCredit" | "insufficientHistory";
  severity: "alert" | "warning" | "info" | "positive";
  seasons: Season[];
  crops: string[];
  /** Recomendación corta */
  title: string;
  /** Justificación; vacía si no hay */
  message: string;
  /** local: fuente uruguaya verificada */
  sources: { name: string; url: string | null; local: boolean }[];
}

export interface RotationCheckResponse {
  plots: { plotId: string; findings: RotationFinding[] }[];
}

export interface SuitabilityRequest {
  field: Polygon;
  plots: Plot[];
  history: PlotHistory[];
  season: Season;
  constraints?: { irrigation?: boolean; specializedMachinery?: boolean; livestock?: boolean; excludedCrops?: string[] };
}

export interface CropSuitability {
  crop: string;
  /** false si no entra por fechas o porque sigue una pastura */
  fits: boolean;
  planting: "winter" | "first" | "second" | "cover" | "pasture" | null;
  /** 0 a 100 */
  score: number | null;
  light: "green" | "yellow" | "red" | null;
  climate: {
    score: number;
    temperature: { value: number; score: number };
    rainfall: { value: number; score: number };
    reasons: string[];
  } | null;
  soil: {
    score: number;
    ph: { value: number; score: number };
    texture: { value: SoilTexture; score: number };
    reasons: string[];
  } | null;
  /** Escenarios de lluvia (7.1): terciles 2001–2025, lluvia mediana de cada tercil */
  scenarios?: {
    dry: ScenarioScore; normal: ScenarioScore; wet: ScenarioScore;
    years: number;
  } | null;
  rotation: { score: number; findings: { severity: RotationFinding["severity"]; title: string }[] } | null;
  reasons: string[];
  gaps: string[];
}

export interface ScenarioScore { rainfall: number; score: number }
/** Puntaje medio de un plan en año seco, normal y húmedo */
export interface PlanScenarios { dry: number; normal: number; wet: number }

export type SoilTexture = "light" | "medium" | "heavy" | "organic";

export interface PlotSite {
  /** % */
  slope: number | null;
  /** SoilGrids 0–30 cm: textura en %, carbono orgánico en g/kg */
  soil: { clay: number; sand: number; silt: number; ph: number; organicCarbon: number | null; texture: SoilTexture } | null;
  /** index: 100 = productividad media del país (ganadería) */
  coneat: { index: number | null; padron: string | null; department: string | null; group: string | null } | null;
  notes: string[];
}

export interface SuitabilityResponse {
  season: Season;
  climateSource: string;
  plots: { plotId: string; site: PlotSite; crops: CropSuitability[] }[];
  gaps: string[];
  sources: RotationFinding["sources"];
}

export interface Crop {
  id: string;
  name: string;
  scientificName: string;
  family: string;
  season: "summer" | "winter" | "perennial";
  temperatureC: { optimalMin: number; optimalMax: number; min: number; max: number };
  annualRainfallMm: { min: number; max: number };
  /** EcoCrop RMIN y RMAX */
  rainfallAbsoluteMm: { min: number; max: number };
  /** EcoCrop PHMIN, PHOPMN, PHOPMX, PHMAX */
  ph: { min: number; optimalMin: number; optimalMax: number; max: number };
  /** EcoCrop TEXT (óptimas) y TEXTR (aceptables) */
  texture: { optimal: SoilTexture[]; range: SoilTexture[] };
  waterUseMm: number | null;
  cycleDays: { min: number; max: number };
  nitrogenFixation: 0 | 1 | 2;
  needsIrrigation: boolean;
  ecocropCode: number | number[];
}

export interface CropCatalog {
  sources: Record<string, string>;
  units: Record<string, string>;
  crops: Crop[];
}

export interface LocationSearchResponse {
  simulated: boolean;
  results: { name: string; latitude: number; longitude: number }[];
}

export interface ConditionsResponse {
  simulated: boolean;
  indicators: {
    plotId: string;
    variable: Variable;
    value: number;
    unit: string;
    source: string;
    resolution: string;
    period: ReferencePeriod | null;
    /** 0 a 1 */
    coverage: number;
  }[];
  missing: { plotId: string; variable: Variable; reason: string }[];
  /** Suelo (SoilGrids) y CONEAT de cada parcela; vacío si se consultó el campo sin parcelas */
  soils: { plotId: string; soil: PlotSite["soil"]; coneat: PlotSite["coneat"] }[];
  /** Lluvia (mm) y temperatura media (°C) de cada mes del período */
  monthly: { month: string; rainfall: number | null; temperature: number | null }[];
}

export interface VegetationResponse {
  plots: {
    plotId: string;
    indicator: ConditionsResponse["indicators"][number] | null;
    reason: string | null;
    monthly: { month: string; ndvi: number }[];
  }[];
}

export interface PlanComparisonResponse {
  simulated: boolean;
  scenario: Scenario;
  evaluations: {
    planId: string;
    plots: { plotId: string; score: number | null; reason: string | null; warnings: string[] }[];
  }[];
  /** scoreDelta: plan 2 menos plan 1 */
  differences: { plotId: string; scoreDelta: number | null; factors: string[] }[];
}

export interface RotationAlternative {
  id: string;
  name: string;
  /** Puntaje medio de las temporadas, 0 a 100 */
  score: number;
  light: "green" | "yellow" | "red";
  assignments: { season: Season; crop: string; planting: NonNullable<CropSuitability["planting"]>; score: number | null }[];
  scenarios?: PlanScenarios | null;
  reason: string;
  evidence: { statement: string; value: string; source: string }[];
  benefits: string[];
  risks: string[];
  gaps: string[];
}

export interface RotationSuggestionResponse {
  simulated: boolean;
  startSeason: Season;
  climateSource: string;
  plots: { plotId: string; site: PlotSite; alternatives: RotationAlternative[] }[];
  gaps: string[];
  sources: RotationFinding["sources"];
}

export interface PlanCheckRequest {
  field: Polygon;
  plot: Plot;
  history: PlotHistory;
  /** crop null: temporada sin elegir */
  plan: { season: Season; crop: string | null }[];
  constraints?: { irrigation?: boolean };
}

export interface PlanCheckResponse {
  seasons: { season: Season; chosen: CropSuitability | null; options: CropSuitability[] }[];
  score: number | null;
  scenarios?: PlanScenarios | null;
  light: "green" | "yellow" | "red" | null;
  benefits: string[];
  risks: string[];
  empty: Season[];
  site: PlotSite;
}
