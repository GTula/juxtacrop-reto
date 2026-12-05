"""Validaciones que cruzan varios campos del pedido."""

from itertools import combinations

from shapely.geometry import shape

from app.core.errors import InvalidInput
from app.schemas.contract import FieldRequest, Plan, PlotHistory
from app.services.catalog import crop_ids

BORDER_TOLERANCE_DEG = 1e-7  # ~1 cm: bordes compartidos con el campo
OVERLAP_TOLERANCE_DEG2 = 1e-10  # ~1 m²: parcelas que solo se tocan


def validate_field(request: FieldRequest) -> None:
    period = request.referencePeriod
    if period.from_ > period.to:
        raise InvalidInput("invalid_period", "referencePeriod", "'from' es posterior a 'to'")

    field = shape(request.field.model_dump())
    if not field.is_valid:
        raise InvalidInput("invalid_geometry", "field", "El contorno se cruza consigo mismo")

    allowed = field.buffer(BORDER_TOLERANCE_DEG)
    seen: dict = {}
    for i, plot in enumerate(request.plots):
        where = f"plots.{i}"
        if plot.id in seen:
            raise InvalidInput("duplicate_plot_id", f"{where}.id", f"Identificador repetido: {plot.id}")
        geometry = shape(plot.geometry.model_dump())
        if not geometry.is_valid:
            raise InvalidInput("invalid_geometry", f"{where}.geometry", "La parcela se cruza consigo misma")
        if not allowed.covers(geometry):
            raise InvalidInput("plot_outside_field", f"{where}.geometry", f"La parcela {plot.id} sale del campo")
        seen[plot.id] = geometry

    for (id_a, a), (id_b, b) in combinations(seen.items(), 2):
        if a.intersection(b).area > OVERLAP_TOLERANCE_DEG2:
            raise InvalidInput("overlapping_plots", "plots", f"Las parcelas {id_a} y {id_b} se superponen")


def _check_references(plot_id: str, crop: str, plot_ids: set[str], where: str) -> None:
    if plot_id not in plot_ids:
        raise InvalidInput("unknown_plot", f"{where}.plotId", f"No existe la parcela {plot_id}")
    if crop not in crop_ids():
        raise InvalidInput("unknown_crop", f"{where}.crop", f"Cultivo fuera del catálogo: {crop}")


def validate_history(history: list[PlotHistory], plot_ids: set[str]) -> None:
    listed = [item.plotId for item in history]
    if sorted(listed) != sorted(plot_ids):
        raise InvalidInput("invalid_history", "history", "Debe haber exactamente una entrada por parcela")

    for i, item in enumerate(history):
        where = f"history.{i}"
        if (item.status == "known") != bool(item.entries):
            raise InvalidInput(
                "invalid_history", f"{where}.entries", "'known' requiere registros y 'unknown' va sin ellos"
            )
        seasons = [entry.season for entry in item.entries]
        if len(seasons) != len(set(seasons)):
            raise InvalidInput("duplicate_season", f"{where}.entries", "Temporada repetida")
        for j, entry in enumerate(item.entries):
            _check_references(item.plotId, entry.crop, plot_ids, f"{where}.entries.{j}")


def validate_plans(plans: list[Plan], plot_ids: set[str]) -> None:
    if plans[0].id == plans[1].id:
        raise InvalidInput("duplicate_plan_id", "plans.1.id", "Los planes deben tener identificadores distintos")

    for i, plan in enumerate(plans):
        cells = set()
        for j, item in enumerate(plan.assignments):
            where = f"plans.{i}.assignments.{j}"
            _check_references(item.plotId, item.crop, plot_ids, where)
            if (item.plotId, item.season) in cells:
                raise InvalidInput("duplicate_assignment", where, "Ya hay un cultivo en esa parcela y temporada")
            cells.add((item.plotId, item.season))
