from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, model_validator

from shapely.geometry import shape

from app.core.errors import InvalidInput
from app.domain import aptitud
from app.domain.rotacion import check_sequence
from app.services.climatology import get_climatology
from app.schemas import contract as c
from app.services import mocks
from app.services.catalog import load_catalog
from app.services.weather import get_conditions
from app.services.locations import search_locations
from app.services.validation import validate_field, validate_history, validate_plans
from app.services import fields as field_store

router = APIRouter(
    prefix="/api/v1",
    responses={422: {"model": c.InvalidInputResponse}, 503: {"model": c.UnavailableResponse}},
)


class FieldSave(BaseModel):
    id: str | None = None
    geometry: dict
    plots: list[dict] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_geojson(self):
        if self.geometry.get("type") != "Polygon" or not self.geometry.get("coordinates"):
            raise ValueError("El campo debe ser un GeoJSON Polygon.")
        for plot in self.plots:
            if plot.get("geometry", {}).get("type") not in ("Polygon", "MultiPolygon"):
                raise ValueError("Cada parcela debe ser un GeoJSON Polygon o MultiPolygon.")
        return self


@router.put("/fields", status_code=200)
def save_field(request: FieldSave):
    try:
        return field_store.validate_and_save(request.geometry, request.plots, request.id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail={"code": "invalid_geometry", "detail": str(error)}) from error


@router.get("/fields/{field_id}")
def read_field(field_id: str):
    result = field_store.get_field(field_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Campo no encontrado")
    return result


@router.get("/crops")
def crops() -> dict:
    return load_catalog()


@router.get("/locations/search", response_model=c.LocationSearchResponse)
def locations_search(q: str = Query(min_length=1, pattern=r"\S")):
    return search_locations(q)


@router.post("/conditions", response_model=c.ConditionsResponse)
def conditions(request: c.ConditionsRequest):
    validate_field(request)
    return get_conditions(request)


@router.post("/plan-comparisons", response_model=c.PlanComparisonResponse)
def plan_comparisons(request: c.PlanComparisonRequest):
    validate_field(request)
    plot_ids = {plot.id for plot in request.plots}
    validate_history(request.history, plot_ids)
    validate_plans(request.plans, plot_ids)
    return mocks.compare_plans(request)


@router.post("/rotation-checks", response_model=c.RotationCheckResponse)
def rotation_checks(request: c.RotationCheckRequest):
    validate_history(request.history, {item.plotId for item in request.history})
    return {
        "plots": [
            {
                "plotId": item.plotId,
                "findings": check_sequence([(entry.season, entry.crop) for entry in item.entries]),
            }
            for item in request.history
        ]
    }


@router.post("/suitability", response_model=c.SuitabilityResponse)
def suitability(request: c.SuitabilityRequest):
    plot_ids = {plot.id for plot in request.plots}
    if len(plot_ids) != len(request.plots):
        raise InvalidInput("duplicate_plot_id", "plots", "Identificador de parcela repetido")
    validate_history(request.history, plot_ids)
    point = shape(request.field.model_dump()).representative_point()
    climate = get_climatology(point.x, point.y)
    history = {item.plotId: [(e.season, e.crop) for e in item.entries] for item in request.history}
    config = aptitud.load_config()
    return {
        "season": request.season,
        "climateSource": f"NASA POWER, climatología mensual ({climate['period']})",
        "plots": [
            {"plotId": plot.id,
             "crops": aptitud.rank(request.season, history[plot.id], climate, request.constraints.irrigation)}
            for plot in request.plots
        ],
        "gaps": [
            "Sin datos de suelo (textura, pH, carbono): todavía no entran en el puntaje.",
            "La pendiente todavía no entra en el puntaje. El MGAP exige que la erosión estimada no supere "
            "la tolerancia del suelo.",
            "El clima es el promedio de 25 años: no considera años secos o húmedos (eso es la etapa 7).",
        ],
        "sources": list(config["sources"].values()),
    }


@router.post("/rotation-suggestions", response_model=c.RotationSuggestionResponse)
def rotation_suggestions(request: c.RotationSuggestionRequest):
    validate_field(request)
    validate_history(request.history, {plot.id for plot in request.plots})
    return mocks.suggest_rotations(request)
