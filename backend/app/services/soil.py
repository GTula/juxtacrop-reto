"""Datos de suelo por punto: SoilGrids (ISRIC) y CONEAT (MGAP)."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import httpx

from app.services import http
from PIL import Image

SOILGRIDS_WCS = "https://maps.isric.org/mapserv"
CONEAT_URL = "https://dgrn.mgap.gub.uy/arcgis/rest/services/CONEAT"
PROPERTIES = ("clay", "sand", "silt", "phh2o", "soc")
DEPTHS = {"0-5cm": 5, "5-15cm": 10, "15-30cm": 15}  # espesor en cm, para promediar 0–30 cm
HALF_CELL = 0.002  # ~200 m alrededor del punto: una o dos celdas de 250 m
NODATA = -32768


def _coverage_mean(prop: str, depth: str, longitude: float, latitude: float) -> float | None:
    try:
        response = http.get(SOILGRIDS_WCS, params=[
            ("map", f"/map/{prop}.map"), ("SERVICE", "WCS"), ("VERSION", "2.0.1"),
            ("REQUEST", "GetCoverage"), ("COVERAGEID", f"{prop}_{depth}_mean"), ("FORMAT", "image/tiff"),
            ("SUBSET", f"long({longitude - HALF_CELL},{longitude + HALF_CELL})"),
            ("SUBSET", f"lat({latitude - HALF_CELL},{latitude + HALF_CELL})"),
            ("SUBSETTINGCRS", "http://www.opengis.net/def/crs/EPSG/0/4326"),
            ("OUTPUTCRS", "http://www.opengis.net/def/crs/EPSG/0/4326"),
        ], timeout=8, attempts=1)  # si SoilGrids está caído, no esperar de más
        response.raise_for_status()
        pixels = [v for v in Image.open(BytesIO(response.content)).getdata() if v not in (NODATA, 0)]
    except (httpx.HTTPError, OSError, ValueError):
        return None
    return sum(pixels) / len(pixels) if pixels else None


def get_soil(longitude: float, latitude: float) -> dict | None:
    """Textura (%), pH en agua y carbono orgánico (g/kg) de 0 a 30 cm. None si falla."""
    return _soilgrids(round(longitude, 3), round(latitude, 3))


@http.cached()
def _soilgrids(longitude: float, latitude: float) -> dict | None:
    # Se usa el servicio de mapas (WCS) y no la API de consulta por punto, que tarda 45–70 s.
    # Todas las propiedades de SoilGrids vienen multiplicadas por 10 (g/kg, pH×10, dg/kg).
    jobs = [(prop, depth) for prop in PROPERTIES for depth in DEPTHS]
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        results = dict(zip(jobs, pool.map(lambda job: _coverage_mean(*job, longitude, latitude), jobs)))
    values = {}
    for prop in PROPERTIES:
        weighted = [(results[(prop, d)] / 10, w) for d, w in DEPTHS.items() if results[(prop, d)] is not None]
        if weighted:
            values[prop] = sum(v * w for v, w in weighted) / sum(w for _, w in weighted)
    if not {"clay", "sand", "silt", "phh2o"} <= values.keys():
        return None
    return {
        "clay": round(values["clay"], 1),
        "sand": round(values["sand"], 1),
        "silt": round(values["silt"], 1),
        "ph": round(values["phh2o"], 1),
        "organicCarbon": round(values["soc"], 1) if "soc" in values else None,
        "texture": texture_class(values["clay"], values["sand"], values["silt"]),
    }


def texture_class(clay: float, sand: float, silt: float) -> str:
    """Clase EcoCrop a partir de la clase textural USDA.

    light = arenosas (arena, arena franca, franco arenosa); heavy = arcillosas
    (arcillosa, arcillo limosa, arcillo arenosa); medium = el resto (francas).
    """
    if clay >= 40 and silt < 40 and sand <= 45:
        return "heavy"  # arcillosa
    if clay >= 40 and silt >= 40:
        return "heavy"  # arcillo limosa
    if clay >= 35 and sand > 45:
        return "heavy"  # arcillo arenosa
    if silt + 1.5 * clay < 15:
        return "light"  # arena
    if silt + 2 * clay < 30:
        return "light"  # arena franca
    if (7 <= clay < 20 and sand > 52 and silt + 2 * clay >= 30) or (clay < 7 and silt < 50 and silt + 2 * clay >= 30):
        return "light"  # franco arenosa
    return "medium"


def get_coneat(longitude: float, latitude: float) -> dict | None:
    """Índice CONEAT del padrón y grupo CONEAT del suelo en ese punto. None si falla."""
    return _coneat(round(longitude, 4), round(latitude, 4))


@http.cached()
def _coneat(longitude: float, latitude: float) -> dict | None:
    params = {
        "geometry": f"{longitude},{latitude}",
        "geometryType": "esriGeometryPoint",
        "inSR": 4326,
        "spatialRel": "esriSpatialRelIntersects",
        "returnGeometry": "false",
        "f": "json",
    }
    try:
        index = http.get(f"{CONEAT_URL}/IndicesConeat/MapServer/0/query",
                          params={**params, "outFields": "IND_CONEAT,PADRON,DEPTO"}, timeout=20)
        group = http.get(f"{CONEAT_URL}/SuelosConeat/MapServer/1/query",
                          params={**params, "outFields": "SC"}, timeout=20)
        index.raise_for_status()
        group.raise_for_status()
        padron = index.json()["features"]
        groups = group.json()["features"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
    if not padron and not groups:
        return None
    attributes = padron[0]["attributes"] if padron else {}
    return {
        "index": int(attributes["IND_CONEAT"]) if attributes.get("IND_CONEAT") not in (None, "") else None,
        "padron": str(attributes.get("PADRON") or "") or None,
        "department": attributes.get("DEPTO"),
        "group": groups[0]["attributes"]["SC"] if groups else None,
    }
