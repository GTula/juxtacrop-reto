from datetime import date

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field, model_validator

from concurrent.futures import ThreadPoolExecutor

from shapely.geometry import shape

from app.core.errors import InvalidInput
from app.domain import aptitud, generador, informe
from app.domain.rotacion import check_sequence
from app.services.climatology import get_climatology
from app.services.site import plot_site
from app.services.vegetation import get_ndvi
from app.schemas import contract as c
from app.services import mocks
from app.domain.rotacion.rules import season_id, season_index
from app.services.catalog import crop_ids, load_catalog
from app.services.export.excel import build_xlsx
from app.services.export.pdf import build_pdf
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


@router.post("/vegetation", response_model=c.VegetationResponse)
def vegetation(request: c.ConditionsRequest):
    """NDVI de MODIS por parcela. Va aparte de /conditions porque MODIS puede tardar 30 s o más."""
    validate_field(request)
    start, end = request.referencePeriod.from_.isoformat(), request.referencePeriod.to.isoformat()
    areas = [(p.id, shape(p.geometry.model_dump())) for p in request.plots]         or [("field", shape(request.field.model_dump()))]
    with ThreadPoolExecutor(max_workers=len(areas)) as pool:
        results = list(pool.map(lambda a: get_ndvi(*a[1].representative_point().coords[0], start, end), areas))
    plots = []
    for (plot_id, _), ndvi in zip(areas, results):
        if ndvi is None:
            plots.append({"plotId": plot_id, "indicator": None, "reason": "No se pudo consultar MODIS."})
            continue
        plots.append({"plotId": plot_id, "monthly": ndvi["monthly"], "indicator": {
            "plotId": plot_id, "variable": "vegetation", "value": ndvi["mean"], "unit": "NDVI",
            "source": "MODIS MOD13Q1 (NASA, ORNL DAAC)", "resolution": "250 m",
            "period": request.referencePeriod, "coverage": ndvi["coverage"]}})
    return {"plots": plots}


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


def _field_context(request) -> tuple[dict, dict, list[dict]]:
    """Validación, clima del campo, historial por parcela y datos propios de cada parcela."""
    plot_ids = {plot.id for plot in request.plots}
    if len(plot_ids) != len(request.plots):
        raise InvalidInput("duplicate_plot_id", "plots", "Identificador de parcela repetido")
    validate_history(request.history, plot_ids)
    point = shape(request.field.model_dump()).representative_point()
    climate = get_climatology(point.x, point.y)
    history = {item.plotId: [(e.season, e.crop) for e in item.entries] for item in request.history}
    with ThreadPoolExecutor(max_workers=min(8, len(request.plots))) as pool:
        sites = list(pool.map(lambda plot: plot_site(plot.geometry.model_dump()), request.plots))
    return climate, history, sites


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.post("/reports", response_class=Response,
             responses={200: {"content": {"application/pdf": {}, XLSX: {}}}})
def report(request: c.ReportRequest, format: str = Query("pdf", pattern="^(pdf|xlsx)$")):
    """Informe con los planes de todas las parcelas, sus alternativas y la comparación, en PDF o Excel."""
    for i, crop in enumerate(request.constraints.excludedCrops):
        if crop not in crop_ids():
            raise InvalidInput("unknown_crop", f"constraints.excludedCrops.{i}", f"Cultivo fuera del catálogo: {crop}")
    for p, plot in enumerate(request.plots):
        for i, item in enumerate(plot.plan):
            if item.crop is not None and item.crop not in crop_ids():
                raise InvalidInput("unknown_crop", f"plots.{p}.plan.{i}.crop", f"Cultivo fuera del catálogo: {item.crop}")
    climate, history, sites = _field_context(request)
    start = request.startSeason or generador.next_season()
    seasons = [season_id(season_index(start) + k) for k in range(generador.load_config()["horizonSeasons"])]
    content = informe.build(
        place=request.place, field=request.field.model_dump(),
        plots=[{"id": p.id, "name": p.name, "geometry": p.geometry.model_dump(),
                "plan": {item.season: item.crop for item in p.plan}} for p in request.plots],
        history=history, sites=sites, climate=climate, start=start, seasons=seasons,
        irrigation=request.constraints.irrigation, excluded=request.constraints.excludedCrops)
    if format == "xlsx":
        body, media, ext = build_xlsx(content), XLSX, "xlsx"
    else:
        body, media, ext = build_pdf(content), "application/pdf", "pdf"
    name = f"juxtacrop-plan-{date.today().isoformat()}.{ext}"
    return Response(body, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


COMMON_GAPS = [
    "La pendiente se informa pero no puntúa: para eso hay que estimar la erosión con USLE/RUSLE, "
    "como exige el MGAP en los planes de uso.",
    "El drenaje del suelo no entra en el puntaje (SoilGrids no lo da).",
    "Los escenarios seco, normal y húmedo cambian solo la lluvia; no modelan años secos seguidos.",
]


@router.post("/suitability", response_model=c.SuitabilityResponse)
def suitability(request: c.SuitabilityRequest):
    climate, history, sites = _field_context(request)
    return {
        "season": request.season,
        "climateSource": f"Climatología mensual {climate['period']}",
        "plots": [
            {"plotId": plot.id,
             "site": site,
             "crops": aptitud.rank(request.season, history[plot.id], climate,
                                   request.constraints.irrigation, site["soil"])}
            for plot, site in zip(request.plots, sites)
        ],
        "gaps": COMMON_GAPS,
        "sources": list(aptitud.load_config()["sources"].values()),
    }


@router.post("/plan-check", response_model=c.PlanCheckResponse)
def plan_check(request: c.PlanCheckRequest):
    """Evalúa un plan propio o modificado: puntaje y explicación de cada temporada."""
    if request.history.plotId != request.plot.id:
        raise InvalidInput("invalid_history", "history.plotId", "El historial no es de esta parcela")
    validate_history([request.history], {request.plot.id})
    seasons = [item.season for item in request.plan]
    if len(seasons) != len(set(seasons)):
        raise InvalidInput("duplicate_season", "plan", "Temporada repetida en el plan")
    for i, item in enumerate(request.plan):
        if item.crop is not None and item.crop not in crop_ids():
            raise InvalidInput("unknown_crop", f"plan.{i}.crop", f"Cultivo fuera del catálogo: {item.crop}")
    point = shape(request.field.model_dump()).representative_point()
    climate = get_climatology(point.x, point.y)
    site = plot_site(request.plot.geometry.model_dump())
    plan = sorted(((item.season, item.crop) for item in request.plan), key=lambda x: season_index(x[0]))
    history = [(e.season, e.crop) for e in request.history.entries]
    return {**generador.evaluate_plan(history, plan, climate, site["soil"], request.constraints.irrigation),
            "site": site}


@router.post("/rotation-suggestions", response_model=c.RotationSuggestionResponse)
def rotation_suggestions(request: c.RotationSuggestionRequest):
    for i, crop in enumerate(request.constraints.excludedCrops):
        if crop not in crop_ids():
            raise InvalidInput("unknown_crop", f"constraints.excludedCrops.{i}", f"Cultivo fuera del catálogo: {crop}")
    climate, history, sites = _field_context(request)
    start = request.startSeason or generador.next_season()
    return {
        "simulated": False,
        "startSeason": start,
        "climateSource": f"Climatología mensual {climate['period']}",
        "plots": [
            {"plotId": plot.id,
             "site": site,
             "alternatives": generador.generate(history[plot.id], climate, site["soil"],
                                                request.constraints.irrigation, start,
                                                request.constraints.excludedCrops)}
            for plot, site in zip(request.plots, sites)
        ],
        "gaps": COMMON_GAPS,
        "sources": list(aptitud.load_config()["sources"].values()),
    }
