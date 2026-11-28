from fastapi import APIRouter, Query

from app.schemas import contract as c
from app.services import mocks
from app.services.catalog import load_catalog
from app.services.validation import validate_field, validate_history, validate_plans

router = APIRouter(
    prefix="/api/v1",
    responses={422: {"model": c.InvalidInputResponse}, 503: {"model": c.UnavailableResponse}},
)


@router.get("/crops")
def crops() -> dict:
    return load_catalog()


@router.get("/locations/search", response_model=c.LocationSearchResponse)
def search_locations(q: str = Query(min_length=1, pattern=r"\S")):
    return mocks.search_locations(q)


@router.post("/conditions", response_model=c.ConditionsResponse)
def conditions(request: c.FieldRequest):
    validate_field(request)
    return mocks.conditions(request)


@router.post("/plan-comparisons", response_model=c.PlanComparisonResponse)
def plan_comparisons(request: c.PlanComparisonRequest):
    validate_field(request)
    plot_ids = {plot.id for plot in request.plots}
    validate_history(request.history, plot_ids)
    validate_plans(request.plans, plot_ids)
    return mocks.compare_plans(request)


@router.post("/rotation-suggestions", response_model=c.RotationSuggestionResponse)
def rotation_suggestions(request: c.RotationSuggestionRequest):
    validate_field(request)
    validate_history(request.history, {plot.id for plot in request.plots})
    return mocks.suggest_rotations(request)
