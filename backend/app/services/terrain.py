"""Pendiente media de un polígono a partir de un modelo de elevación.

Principal: Copernicus DEM GLO-90 (Open-Meteo). Respaldo: SRTM 90 m (OpenTopoData).
Ver docs/adr/0001-fuentes-de-datos.md.
"""

from math import cos, hypot, isfinite, radians
from statistics import mean

import httpx
from shapely.geometry import Point

from app.services import http

ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"
SRTM_URL = "https://api.opentopodata.org/v1/srtm90m"
STEP_METERS = 90
SOURCES = {
    "copernicus": {"source": "Copernicus DEM GLO-90 (Open-Meteo)", "resolution": "90 m"},
    "srtm": {"source": "SRTM 90 m (OpenTopoData, respaldo)", "resolution": "90 m"},
}


def mean_slope(field) -> float | None:
    estimate = slope_estimate(field)
    return estimate["value"] if estimate else None


def slope_estimate(field) -> dict | None:
    """{'value': %, 'source', 'resolution'} o None si fallan las dos fuentes."""
    west, south, east, north = field.bounds
    centers = [
        Point(west + (east - west) * (column + 0.5) / 4, south + (north - south) * (row + 0.5) / 4)
        for row in range(4) for column in range(4)
    ]
    centers = [point for point in centers if field.covers(point)] or [field.representative_point()]

    coordinates = []
    dy = STEP_METERS / 110540
    for point in centers:
        dx = STEP_METERS / (111320 * cos(radians(point.y)))
        coordinates.extend([
            (point.x - dx, point.y), (point.x + dx, point.y),
            (point.x, point.y - dy), (point.x, point.y + dy),
        ])
    key = tuple((round(lon, 7), round(lat, 7)) for lon, lat in coordinates)
    for name, fetch in (("copernicus", _copernicus), ("srtm", _srtm)):
        elevations = fetch(key)
        if elevations:
            slopes = [
                hypot(e - w, n - s) / (2 * STEP_METERS) * 100
                for w, e, s, n in zip(elevations[::4], elevations[1::4], elevations[2::4], elevations[3::4])
            ]
            return {"value": round(mean(slopes), 2), **SOURCES[name]}
    return None


def _valid(elevations, count) -> list[float] | None:
    if len(elevations) != count or any(not isinstance(v, (int, float)) or not isfinite(v) for v in elevations):
        return None
    return elevations


@http.cached()
def _copernicus(coordinates: tuple) -> list[float] | None:
    try:
        response = http.get(ELEVATION_URL, params={
            "longitude": ",".join(f"{lon:.7f}" for lon, _ in coordinates),
            "latitude": ",".join(f"{lat:.7f}" for _, lat in coordinates),
        }, timeout=8)
        return _valid(response.json()["elevation"], len(coordinates))
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None


@http.cached()
def _srtm(coordinates: tuple) -> list[float] | None:
    # OpenTopoData acepta hasta 100 puntos por consulta (usamos como mucho 64)
    try:
        response = http.get(SRTM_URL, params={
            "locations": "|".join(f"{lat:.7f},{lon:.7f}" for lon, lat in coordinates),
        }, timeout=10)
        return _valid([r["elevation"] for r in response.json()["results"]], len(coordinates))
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
