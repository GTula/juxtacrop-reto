"""Climatología mensual (promedios 2001–2025) para un punto.

Fuentes elegidas en docs/adr/0001-fuentes-de-datos.md, comparando con estaciones:
- Lluvia: NASA POWER (respaldo: ERA5).
- Temperatura: ERA5 vía Open-Meteo (respaldo: NASA POWER).
Además, la lluvia de cada mes de cada año (misma fuente) para los escenarios seco, normal y húmedo (7.1).
"""

from collections import defaultdict
from functools import lru_cache
from math import isfinite
from statistics import mean

import httpx

from app.core.errors import DependencyUnavailable
from app.services import http

POWER_CLIMATOLOGY_URL = "https://power.larc.nasa.gov/api/temporal/climatology/point"
POWER_MONTHLY_URL = "https://power.larc.nasa.gov/api/temporal/monthly/point"
YEARS = (2001, 2025)
ERA5_URL = "https://archive-api.open-meteo.com/v1/archive"
ERA5_YEARS = ("2001-01-01", "2025-12-31")
MONTH_KEYS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def get_climatology(longitude: float, latitude: float) -> dict:
    """{'temperature': [12 °C], 'rainfall': [12 mm/mes], 'rainfallByYear': {año: [12 mm]} | None,
    'period': str, 'sources': {...}}."""
    # Las grillas son de 0,25° (ERA5) y 0,5° (POWER): redondear a 0,1° permite reusar la consulta
    return _fetch(round(longitude, 1), round(latitude, 1))


@lru_cache(maxsize=256)
def _fetch(longitude: float, latitude: float) -> dict:
    power, era5 = _power(longitude, latitude), _era5(longitude, latitude)
    rainfall = power["rainfall"] if power else era5["rainfall"] if era5 else None
    temperature = era5["temperature"] if era5 else power["temperature"] if power else None
    if rainfall is None or temperature is None:
        raise DependencyUnavailable("source_unavailable", "No se pudo consultar NASA POWER ni ERA5.")
    sources = {"rainfall": "NASA POWER" if power else "ERA5 (respaldo)",
               "temperature": "ERA5" if era5 else "NASA POWER (respaldo)"}
    # La serie año a año sale de la misma fuente que el promedio de lluvia
    by_year = (_power_years(longitude, latitude) if power else None) or (era5 or {}).get("rainfallByYear")
    return {
        "temperature": temperature,
        "rainfall": rainfall,
        "rainfallByYear": by_year,
        "period": f"2001–2025; lluvia: {sources['rainfall']}, temperatura: {sources['temperature']}",
        "sources": sources,
    }


def _power(longitude: float, latitude: float) -> dict | None:
    try:
        response = http.get(POWER_CLIMATOLOGY_URL, params={
            "parameters": "T2M,PRECTOTCORR", "community": "AG",
            "longitude": longitude, "latitude": latitude, "format": "JSON",
        }, timeout=15)
        response.raise_for_status()
        series = response.json()["properties"]["parameter"]
        temperature = [float(series["T2M"][key]) for key in MONTH_KEYS]
        rain_per_day = [float(series["PRECTOTCORR"][key]) for key in MONTH_KEYS]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
    if not all(isfinite(v) for v in temperature + rain_per_day):
        return None
    return {"temperature": temperature,
            "rainfall": [mm * days for mm, days in zip(rain_per_day, DAYS_IN_MONTH)]}


def _power_years(longitude: float, latitude: float) -> dict[int, list[float]] | None:
    """Lluvia mensual (mm) de cada año 2001–2025 según NASA POWER."""
    try:
        response = http.get(POWER_MONTHLY_URL, params={
            "parameters": "PRECTOTCORR", "community": "AG", "longitude": longitude, "latitude": latitude,
            "start": YEARS[0], "end": YEARS[1], "format": "JSON",
        }, timeout=20)
        response.raise_for_status()
        series = response.json()["properties"]["parameter"]["PRECTOTCORR"]
        out = {}
        for year in range(YEARS[0], YEARS[1] + 1):
            values = [float(series[f"{year}{m:02d}"]) for m in range(1, 13)]
            if all(isfinite(v) and v >= 0 for v in values):
                # mm/día → mm/mes (febrero bisiesto: diferencia menor al 4 % de un mes, se ignora)
                out[year] = [v * d for v, d in zip(values, DAYS_IN_MONTH)]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
    return out or None


def _era5(longitude: float, latitude: float) -> dict | None:
    """Promedios mensuales calculados con los datos diarios de ERA5 2001–2025."""
    try:
        response = http.get(ERA5_URL, params={
            "latitude": latitude, "longitude": longitude,
            "start_date": ERA5_YEARS[0], "end_date": ERA5_YEARS[1],
            "daily": "temperature_2m_mean,precipitation_sum", "models": "era5", "timezone": "UTC",
        }, timeout=30)
        response.raise_for_status()
        daily = response.json()["daily"]
        temps, rain = defaultdict(list), defaultdict(float)
        for day, t, p in zip(daily["time"], daily["temperature_2m_mean"], daily["precipitation_sum"]):
            month = int(day[5:7])
            if t is not None:
                temps[month].append(t)
            if p is not None:
                rain[(day[:4], month)] += p
        years = len({year for year, _ in rain})
        temperature = [mean(temps[m]) for m in range(1, 13)]
        rainfall = [sum(v for (_, m), v in rain.items() if m == month) / years for month in range(1, 13)]
        by_year = {int(y): [rain[(y, m)] for m in range(1, 13)]
                   for y in sorted({year for year, _ in rain}) if all((y, m) in rain for m in range(1, 13))}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, ZeroDivisionError):
        return None
    return {"temperature": temperature, "rainfall": rainfall, "rainfallByYear": by_year or None}
