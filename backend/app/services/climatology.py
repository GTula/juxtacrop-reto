"""Climatología mensual de NASA POWER (promedios 2001–2025) para un punto."""

from functools import lru_cache
from math import isfinite

import httpx

from app.core.errors import DependencyUnavailable

POWER_CLIMATOLOGY_URL = "https://power.larc.nasa.gov/api/temporal/climatology/point"
MONTH_KEYS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def get_climatology(longitude: float, latitude: float) -> dict:
    """{'temperature': [12 °C], 'rainfall': [12 mm/mes], 'period': str}."""
    # La grilla de POWER es de 0,5°: redondear a 0,1° no cambia el dato y permite reusar la consulta
    return _fetch(round(longitude, 1), round(latitude, 1))


@lru_cache(maxsize=256)
def _fetch(longitude: float, latitude: float) -> dict:
    try:
        response = httpx.get(
            POWER_CLIMATOLOGY_URL,
            params={
                "parameters": "T2M,PRECTOTCORR",
                "community": "AG",
                "longitude": longitude,
                "latitude": latitude,
                "format": "JSON",
            },
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
        series = payload["properties"]["parameter"]
        temperature = [float(series["T2M"][key]) for key in MONTH_KEYS]
        rain_per_day = [float(series["PRECTOTCORR"][key]) for key in MONTH_KEYS]
        period = payload.get("header", {}).get("range", "")
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        raise DependencyUnavailable("source_unavailable", "No se pudo consultar la climatología de NASA POWER.") from error
    if not all(isfinite(v) for v in temperature + rain_per_day):
        raise DependencyUnavailable("source_unavailable", "NASA POWER devolvió datos incompletos.")
    return {
        "temperature": temperature,
        "rainfall": [mm * days for mm, days in zip(rain_per_day, DAYS_IN_MONTH)],
        "period": period,
    }
