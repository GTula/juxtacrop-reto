from math import cos, hypot, isfinite, radians
from statistics import mean

import httpx
from shapely.geometry import Point

ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"
STEP_METERS = 90


def mean_slope(field) -> float | None:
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
    try:
        response = httpx.get(ELEVATION_URL, params={
            "longitude": ",".join(f"{lon:.7f}" for lon, _ in coordinates),
            "latitude": ",".join(f"{lat:.7f}" for _, lat in coordinates),
        }, timeout=5)
        response.raise_for_status()
        elevations = response.json()["elevation"]
        if len(elevations) != len(coordinates) or any(
            not isinstance(value, (int, float)) or not isfinite(value) for value in elevations
        ):
            return None
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None

    slopes = [
        hypot(east - west, north - south) / (2 * STEP_METERS) * 100
        for west, east, south, north in zip(
            elevations[::4], elevations[1::4], elevations[2::4], elevations[3::4],
        )
    ]
    return round(mean(slopes), 2)
