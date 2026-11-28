"""Validación espacial con Shapely y persistencia en memoria del proceso."""
from itertools import combinations
from uuid import uuid4

from shapely.geometry import shape

_fields: dict[str, dict] = {}


def validate_and_save(geometry: dict, plots: list[dict], field_id: str | None = None) -> dict:
    field = shape(geometry)
    if not field.is_valid or field.area <= 0:
        raise ValueError("El contorno del campo no es válido.")
    geometries = {}
    for plot in plots:
        if not plot.get("id") or plot["id"] in geometries:
            raise ValueError("Cada parcela debe tener un identificador único.")
        parcel = shape(plot["geometry"])
        if not parcel.is_valid or parcel.area <= 0:
            raise ValueError(f"La geometría de {plot['name']} no es válida.")
        if not field.buffer(1e-7).covers(parcel):
            raise ValueError(f"La parcela {plot['name']} queda fuera del campo.")
        geometries[plot["id"]] = parcel
    for (id_a, a), (id_b, b) in combinations(geometries.items(), 2):
        if a.intersection(b).area > 1e-12:
            raise ValueError(f"Las parcelas {id_a} y {id_b} se superponen.")
    field_id = field_id or str(uuid4())
    result = {"id": field_id, "geometry": geometry, "plots": plots}
    _fields[field_id] = result
    return result


def get_field(field_id: str) -> dict | None:
    return _fields.get(field_id)
