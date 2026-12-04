"""Esquemas de entrada y salida de la API (/api/v1)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Variable = Literal["rainfall", "temperature", "soilMoisture", "vegetation", "slope"]
Scenario = Literal["dry", "normal", "wet"]
Priority = Literal["organicMatter", "water", "erosion", "nitrogen", "pests", "income"]
# Año + estación, por ejemplo "2027-winter"
SEASON_PATTERN = r"^\d{4}-(summer|winter)$"


# ---------- Datos comunes ----------

class Polygon(BaseModel):
    type: Literal["Polygon"]
    coordinates: list[list[tuple[float, float]]] = Field(min_length=1)  # [lon, lat]

    @field_validator("coordinates")
    @classmethod
    def check_rings(cls, rings):
        for ring in rings:
            if len(ring) < 4 or ring[0] != ring[-1]:
                raise ValueError("Cada anillo debe estar cerrado y tener al menos 3 vértices")
            if any(not (-180 <= lon <= 180 and -90 <= lat <= 90) for lon, lat in ring):
                raise ValueError("Coordenadas fuera de rango; el orden es longitud, latitud")
        return rings


class MultiPolygon(BaseModel):
    """Parcela en varias partes, por ejemplo al recortarla contra un campo cóncavo."""

    type: Literal["MultiPolygon"]
    coordinates: list[list[list[tuple[float, float]]]] = Field(min_length=1)

    @field_validator("coordinates")
    @classmethod
    def check_parts(cls, parts):
        for rings in parts:
            Polygon.check_rings(rings)
        return parts


class Plot(BaseModel):
    id: str = Field(min_length=1)
    geometry: Polygon | MultiPolygon = Field(discriminator="type")


class ReferencePeriod(BaseModel):
    from_: date = Field(alias="from")
    to: date


class FieldRequest(BaseModel):
    field: Polygon
    plots: list[Plot] = Field(min_length=1)
    referencePeriod: ReferencePeriod


class ConditionsRequest(FieldRequest):
    plots: list[Plot] = Field(default_factory=list)


class HistoryEntry(BaseModel):
    season: str = Field(pattern=SEASON_PATTERN)
    crop: str


class PlotHistory(BaseModel):
    plotId: str
    status: Literal["known", "unknown"]
    entries: list[HistoryEntry] = Field(default_factory=list, max_length=6)


class Assignment(BaseModel):
    plotId: str
    season: str = Field(pattern=SEASON_PATTERN)
    crop: str


class Plan(BaseModel):
    id: str = Field(min_length=1)
    name: str
    assignments: list[Assignment] = Field(min_length=1)


class PlanComparisonRequest(FieldRequest):
    history: list[PlotHistory]
    plans: list[Plan] = Field(min_length=2, max_length=2)
    scenario: Scenario


class Constraints(BaseModel):
    irrigation: bool = False
    specializedMachinery: bool = False
    livestock: bool = False
    # Preferencias del productor para el generador
    excludedCrops: list[str] = Field(default_factory=list)  # cultivos que no quiere o no puede sembrar


class RotationCheckRequest(BaseModel):
    history: list[PlotHistory] = Field(min_length=1)


class SuitabilityRequest(BaseModel):
    field: Polygon
    plots: list[Plot] = Field(min_length=1)
    history: list[PlotHistory]
    season: str = Field(pattern=SEASON_PATTERN)
    constraints: Constraints = Field(default_factory=Constraints)


class PlanSeason(BaseModel):
    season: str = Field(pattern=SEASON_PATTERN)
    crop: str | None = None  # None: temporada sin elegir


class PlanCheckRequest(BaseModel):
    field: Polygon
    plot: Plot
    history: PlotHistory
    plan: list[PlanSeason] = Field(min_length=1, max_length=12)
    constraints: Constraints = Field(default_factory=Constraints)


class ReportPlot(Plot):
    name: str = Field(default="", max_length=80)
    plan: list[PlanSeason] = Field(default_factory=list, max_length=12)  # plan actual (con los cambios del productor)


class ReportRequest(BaseModel):
    field: Polygon
    plots: list[ReportPlot] = Field(min_length=1)
    history: list[PlotHistory]
    startSeason: str | None = Field(default=None, pattern=SEASON_PATTERN)
    place: str | None = Field(default=None, max_length=120)
    constraints: Constraints = Field(default_factory=Constraints)


class RotationSuggestionRequest(BaseModel):
    field: Polygon
    plots: list[Plot] = Field(min_length=1)
    history: list[PlotHistory]
    # Primera temporada del plan; si falta, la próxima que todavía se puede planificar
    startSeason: str | None = Field(default=None, pattern=SEASON_PATTERN)
    priorities: list[Priority] = Field(default_factory=list)  # todavía no se usan (tarjeta 8.2)
    constraints: Constraints = Field(default_factory=Constraints)


# ---------- Respuestas ----------
# "simulated" indica que los valores son de ejemplo (RNF-05).

class Location(BaseModel):
    name: str
    latitude: float
    longitude: float


class LocationSearchResponse(BaseModel):
    simulated: bool
    results: list[Location]


class Indicator(BaseModel):
    plotId: str
    variable: Variable
    value: float
    unit: str
    source: str
    resolution: str
    period: ReferencePeriod | None
    coverage: float = Field(ge=0, le=1)


class MissingIndicator(BaseModel):
    plotId: str
    variable: Variable
    reason: str


class PlotSoil(BaseModel):
    plotId: str
    soil: "SoilData | None"  # SoilGrids, 250 m
    coneat: "ConeatData | None"  # MGAP


class ConditionsResponse(BaseModel):
    simulated: bool
    indicators: list[Indicator]
    missing: list[MissingIndicator]
    soils: list[PlotSoil] = Field(default_factory=list)
    monthly: list["MonthlyClimate"] = Field(default_factory=list)


class MonthlyClimate(BaseModel):
    month: str  # AAAA-MM
    rainfall: float | None  # mm
    temperature: float | None  # °C


class MonthlyNdvi(BaseModel):
    month: str
    ndvi: float


class PlotVegetation(BaseModel):
    plotId: str
    indicator: Indicator | None
    reason: str | None = None
    monthly: list[MonthlyNdvi] = Field(default_factory=list)


class VegetationResponse(BaseModel):
    plots: list[PlotVegetation]


class PlotEvaluation(BaseModel):
    plotId: str
    score: float | None
    reason: str | None = None  # motivo cuando no hay puntaje
    warnings: list[str] = Field(default_factory=list)


class PlanEvaluation(BaseModel):
    planId: str
    plots: list[PlotEvaluation]


class PlotDifference(BaseModel):
    plotId: str
    scoreDelta: float | None  # plan 2 menos plan 1
    factors: list[str]


class PlanComparisonResponse(BaseModel):
    simulated: bool
    scenario: Scenario
    evaluations: list[PlanEvaluation]
    differences: list[PlotDifference]


class Evidence(BaseModel):
    statement: str
    value: str
    source: str


class PlannedSeason(BaseModel):
    season: str
    crop: str
    planting: Literal["winter", "first", "second", "cover", "pasture"]
    score: int | None


class Alternative(BaseModel):
    id: str
    name: str
    score: int = Field(ge=0, le=100)
    light: Literal["green", "yellow", "red"]
    assignments: list[PlannedSeason]
    scenarios: "PlanScenarios | None" = None
    reason: str
    evidence: list[Evidence]
    benefits: list[str]
    risks: list[str]
    gaps: list[str]


class PlotSuggestions(BaseModel):
    plotId: str
    site: "PlotSite"
    alternatives: list[Alternative]


class RotationSuggestionResponse(BaseModel):
    simulated: bool
    startSeason: str
    climateSource: str
    plots: list[PlotSuggestions]
    gaps: list[str]
    sources: list["SourceRef"]


class SourceRef(BaseModel):
    name: str
    url: str | None
    local: bool  # True si es una fuente uruguaya verificada


class RotationFinding(BaseModel):
    rule: Literal[
        "monoculture", "cerealStubble", "canolaRepeat", "sclerotinia",
        "noPastureOrCover", "legumeCredit", "insufficientHistory",
    ]
    severity: Literal["alert", "warning", "info", "positive"]
    seasons: list[str]
    crops: list[str]
    title: str  # recomendación corta
    message: str  # justificación; vacía si no hay
    sources: list[SourceRef]


class PlotRotationCheck(BaseModel):
    plotId: str
    findings: list[RotationFinding]


class RotationCheckResponse(BaseModel):
    plots: list[PlotRotationCheck]


class ClimateFactor(BaseModel):
    value: float
    score: int


class ClimatePart(BaseModel):
    score: int
    temperature: ClimateFactor
    rainfall: ClimateFactor
    reasons: list[str]


class SoilPart(BaseModel):
    score: int
    ph: ClimateFactor
    texture: dict  # {value: light|medium|heavy|organic, score}
    reasons: list[str]


class RotationPart(BaseModel):
    score: int
    findings: list[dict]  # {severity, title}


class ScenarioScore(BaseModel):
    rainfall: int  # mm del ciclo en un año típico de ese tercil
    score: int = Field(ge=0, le=100)


class Scenarios(BaseModel):
    """Escenarios seco, normal y húmedo (7.1): terciles de la lluvia del ciclo, 2001–2025."""
    dry: ScenarioScore
    normal: ScenarioScore
    wet: ScenarioScore
    years: int  # años de la serie usados


class PlanScenarios(BaseModel):
    dry: int
    normal: int
    wet: int


class CropSuitability(BaseModel):
    crop: str
    fits: bool  # False si no entra por fechas o por una pastura que sigue
    planting: Literal["winter", "first", "second", "cover", "pasture"] | None
    score: int | None = Field(default=None, ge=0, le=100)
    light: Literal["green", "yellow", "red"] | None
    climate: ClimatePart | None
    soil: SoilPart | None = None
    scenarios: Scenarios | None = None
    rotation: RotationPart | None
    reasons: list[str]
    gaps: list[str]


class SoilData(BaseModel):
    clay: float
    sand: float
    silt: float
    ph: float
    organicCarbon: float | None
    texture: Literal["light", "medium", "heavy", "organic"]


class ConeatData(BaseModel):
    index: int | None  # 100 = productividad media del país (ganadería)
    padron: str | None
    department: str | None
    group: str | None


class PlotSite(BaseModel):
    slope: float | None  # %
    soil: SoilData | None
    coneat: ConeatData | None
    notes: list[str]


class PlotSuitability(BaseModel):
    plotId: str
    site: PlotSite
    crops: list[CropSuitability]


class SuitabilityResponse(BaseModel):
    season: str
    climateSource: str
    plots: list[PlotSuitability]
    gaps: list[str]
    sources: list[SourceRef]


class InvalidInputResponse(BaseModel):
    code: str
    field: str
    detail: str


class UnavailableResponse(BaseModel):
    code: str
    detail: str


Alternative.model_rebuild()
PlotSuggestions.model_rebuild()
RotationSuggestionResponse.model_rebuild()
PlotSoil.model_rebuild()
ConditionsResponse.model_rebuild()


class SeasonCheck(BaseModel):
    season: str
    chosen: CropSuitability | None
    options: list[CropSuitability]


class PlanCheckResponse(BaseModel):
    seasons: list[SeasonCheck]
    score: int | None
    scenarios: PlanScenarios | None = None
    light: Literal["green", "yellow", "red"] | None
    benefits: list[str]
    risks: list[str]
    empty: list[str]
    site: PlotSite
