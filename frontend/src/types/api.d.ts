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

export interface RotationSuggestionRequest extends FieldRequest {
  history: PlotHistory[];
  priorities?: Priority[];
  constraints?: { irrigation?: boolean; specializedMachinery?: boolean; livestock?: boolean };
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
  constraints?: { irrigation?: boolean; specializedMachinery?: boolean; livestock?: boolean };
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
  rotation: { score: number; findings: { severity: RotationFinding["severity"]; title: string }[] } | null;
  reasons: string[];
  gaps: string[];
}

export interface SuitabilityResponse {
  season: Season;
  climateSource: string;
  plots: { plotId: string; crops: CropSuitability[] }[];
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
  waterUseMm: number;
  cycleDays: { min: number; max: number };
  nitrogenFixation: 0 | 1 | 2;
  needsIrrigation: boolean;
  ecocropCode: number;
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

export interface RotationSuggestionResponse {
  simulated: boolean;
  alternatives: {
    id: string;
    name: string;
    assignments: Assignment[];
    reason: string;
    evidence: { statement: string; value: string; source: string }[];
    benefits: string[];
    risks: string[];
    gaps: string[];
  }[];
}
