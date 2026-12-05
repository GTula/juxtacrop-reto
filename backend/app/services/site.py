"""Datos propios de cada parcela: pendiente, suelo y CONEAT."""

from concurrent.futures import ThreadPoolExecutor

from shapely.geometry import shape

from app.domain.aptitud import load_config
from app.services.soil import get_coneat, get_soil
from app.services.terrain import mean_slope


def plot_site(geometry: dict) -> dict:
    polygon = shape(geometry)
    point = polygon.representative_point()
    with ThreadPoolExecutor(max_workers=3) as pool:
        slope = pool.submit(mean_slope, polygon)
        soil = pool.submit(get_soil, point.x, point.y)
        coneat = pool.submit(get_coneat, point.x, point.y)
        site = {"slope": slope.result(), "soil": soil.result(), "coneat": coneat.result()}

    notes = []
    config = load_config()
    if site["slope"] is None:
        notes.append("No se pudo calcular la pendiente de la parcela.")
    elif site["slope"] > config["slopeValidatedMaxPercent"]:
        notes.append(f"Pendiente media {site['slope']} %: mayor al rango en que la erosión está validada en "
                     f"Uruguay (0–{config['slopeValidatedMaxPercent']} %). Conviene revisar el plan de uso de suelos.")
    if site["soil"] is None:
        notes.append("No se pudieron obtener los datos de suelo de SoilGrids.")
    else:
        notes.append("Suelo estimado por SoilGrids a 250 m: es una aproximación, no reemplaza un análisis de suelo.")
    if site["coneat"] and site["coneat"]["index"] is not None:
        notes.append(f"Índice CONEAT del padrón: {site['coneat']['index']} (100 = productividad media del país "
                     "para ganadería; no mide la aptitud para cultivos).")
    site["notes"] = notes
    return site
