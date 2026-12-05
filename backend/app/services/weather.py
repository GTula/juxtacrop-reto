"""Condiciones de un período para el campo y sus parcelas.

Fuentes (docs/adr/0001-fuentes-de-datos.md): lluvia y humedad de NASA POWER, temperatura de ERA5;
cada una respalda a la otra en lluvia y temperatura. Pendiente, suelo y CONEAT por parcela.
Todo se consulta en paralelo y queda en memoria para no repetir consultas.
"""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from math import isfinite
from statistics import mean

import httpx
from shapely.geometry import shape

from app.core.errors import DependencyUnavailable
from app.schemas.contract import ConditionsRequest
from app.services import http
from app.services.soil import get_coneat, get_soil
from app.services.terrain import slope_estimate

POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
ERA5_URL = "https://archive-api.open-meteo.com/v1/archive"
SOURCE = {
    "power": ("NASA POWER (MERRA-2)", "0,5° × 0,625°"),
    "era5": ("ERA5 (Open-Meteo)", "0,25°"),
}
VARIABLES = {  # variable: (unidad, cómo se agrega, fuentes en orden de preferencia)
    "rainfall": ("mm", sum, ("power", "era5")),
    "temperature": ("°C", mean, ("era5", "power")),
    "soilMoisture": ("% de saturación", lambda values: mean(values) * 100, ("power",)),
}


@http.cached()
def _power(longitude: float, latitude: float, start: str, end: str) -> dict | None:
    try:
        payload = http.get(POWER_URL, params={
            "parameters": "PRECTOTCORR,T2M,GWETTOP", "community": "AG",
            "longitude": longitude, "latitude": latitude,
            "start": start.replace("-", ""), "end": end.replace("-", ""), "format": "JSON",
        }, timeout=20).json()
        series, fill = payload["properties"]["parameter"], payload["header"]["fill_value"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
    clean = lambda values: {f"{d[:4]}-{d[4:6]}-{d[6:]}": v for d, v in values.items()
                            if isinstance(v, (int, float)) and isfinite(v) and v != fill}
    return {"rainfall": clean(series.get("PRECTOTCORR", {})), "temperature": clean(series.get("T2M", {})),
            "soilMoisture": clean(series.get("GWETTOP", {}))}


@http.cached()
def _era5(longitude: float, latitude: float, start: str, end: str) -> dict | None:
    try:
        daily = http.get(ERA5_URL, params={
            "latitude": latitude, "longitude": longitude, "start_date": start, "end_date": end,
            "daily": "temperature_2m_mean,precipitation_sum", "models": "era5", "timezone": "UTC",
        }, timeout=20).json()["daily"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
    pick = lambda key: {d: v for d, v in zip(daily["time"], daily[key]) if v is not None}
    return {"rainfall": pick("precipitation_sum"), "temperature": pick("temperature_2m_mean")}


def get_conditions(request: ConditionsRequest) -> dict:
    field = shape(request.field.model_dump())
    point = field.representative_point()
    period = request.referencePeriod
    start, end = period.from_.isoformat(), period.to.isoformat()
    days = (period.to - period.from_).days + 1
    lon, lat = round(point.x, 2), round(point.y, 2)
    areas = [(plot.id, shape(plot.geometry.model_dump())) for plot in request.plots] or [("field", field)]

    with ThreadPoolExecutor(max_workers=4 + 3 * len(areas)) as pool:
        power = pool.submit(_power, lon, lat, start, end)
        era5 = pool.submit(_era5, lon, lat, start, end)
        slopes = {plot_id: pool.submit(slope_estimate, area) for plot_id, area in areas}
        sites = {plot_id: (pool.submit(get_soil, *area.representative_point().coords[0]),
                           pool.submit(get_coneat, *area.representative_point().coords[0]))
                 for plot_id, area in areas} if request.plots else {}
        data = {"power": power.result(), "era5": era5.result()}
        slopes = {plot_id: future.result() for plot_id, future in slopes.items()}
        soils = [{"plotId": plot_id, "soil": soil.result(), "coneat": coneat.result()}
                 for plot_id, (soil, coneat) in sites.items()]

    if not any(data.values()) and all(s is None for s in slopes.values()):
        raise DependencyUnavailable("source_unavailable", "No se pudo consultar NASA POWER, ERA5 ni la elevación.")

    indicators, missing, chosen = [], [], {}
    for variable, (unit, aggregate, order) in VARIABLES.items():
        name = next((n for n in order if data[n] and data[n].get(variable)), None)
        if name is None:
            missing.append((variable, "No se pudieron consultar las fuentes de clima para el período."))
            continue
        chosen[variable] = data[name][variable]
        source, resolution = SOURCE[name]
        indicators.append({
            "variable": variable, "value": round(aggregate(list(chosen[variable].values())), 2), "unit": unit,
            "source": source + (" (respaldo)" if name != order[0] else ""), "resolution": resolution,
            "period": period, "coverage": len(chosen[variable]) / days,
        })

    monthly = defaultdict(lambda: {"rainfall": None, "temperature": None})
    for variable, aggregate in (("rainfall", sum), ("temperature", mean)):
        groups = defaultdict(list)
        for day, value in chosen.get(variable, {}).items():
            groups[day[:7]].append(value)
        for month, values in groups.items():
            monthly[month][variable] = round(aggregate(values), 1)

    result_indicators, result_missing = [], []
    for plot_id, _ in areas:
        result_indicators += [{"plotId": plot_id, **item} for item in indicators]
        result_missing += [{"plotId": plot_id, "variable": v, "reason": r} for v, r in missing]
        result_missing.append({"plotId": plot_id, "variable": "vegetation",
                               "reason": "Se consulta aparte (MODIS tarda más)."})
        estimate = slopes[plot_id]
        if estimate is None:
            result_missing.append({"plotId": plot_id, "variable": "slope",
                                   "reason": "No se pudo obtener la elevación (Copernicus ni SRTM)."})
        else:
            result_indicators.append({"plotId": plot_id, "variable": "slope", "value": estimate["value"],
                                      "unit": "%", "source": estimate["source"],
                                      "resolution": estimate["resolution"], "period": None, "coverage": 1.0})
    return {
        "simulated": False,
        "indicators": result_indicators,
        "missing": result_missing,
        "soils": soils,
        "monthly": [{"month": m, **v} for m, v in sorted(monthly.items())],
    }
