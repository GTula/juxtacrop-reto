from math import isfinite
from statistics import mean

import httpx
from shapely.geometry import shape

from app.core.errors import DependencyUnavailable
from app.schemas.contract import ConditionsRequest
from app.services.terrain import mean_slope

POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"


def get_conditions(request: ConditionsRequest) -> dict:
    field = shape(request.field.model_dump())
    point = field.representative_point()
    period = request.referencePeriod
    start, end = period.from_, period.to
    days = (end - start).days + 1

    try:
        response = httpx.get(
            POWER_URL,
            params={
                "parameters": "PRECTOTCORR,T2M,GWETTOP",
                "community": "AG",
                "longitude": point.x,
                "latitude": point.y,
                "start": start.strftime("%Y%m%d"),
                "end": end.strftime("%Y%m%d"),
                "format": "JSON",
            },
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        series = payload["properties"]["parameter"]
        fill_value = payload["header"]["fill_value"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        series = {}
        fill_value = None
        weather_failed = True
    else:
        weather_failed = False

    indicators = []
    missing = [("vegetation", "Fuente aún no integrada.")]
    for parameter, variable, unit, aggregate in (
        ("PRECTOTCORR", "rainfall", "mm", sum),
        ("T2M", "temperature", "°C", mean),
        ("GWETTOP", "soilMoisture", "% de saturación", lambda values: mean(values) * 100),
    ):
        values = [
            value for value in series.get(parameter, {}).values()
            if isinstance(value, (int, float)) and isfinite(value) and value != fill_value
        ]
        if values:
            indicators.append({
                "variable": variable,
                "value": round(aggregate(values), 2),
                "unit": unit,
                "source": "NASA POWER (MERRA-2)",
                "resolution": "0,5° × 0,625°",
                "period": period,
                "coverage": len(values) / days,
            })
        else:
            reason = "No se pudo consultar NASA POWER." if weather_failed else "NASA POWER no devolvió datos para el período."
            missing.append((variable, reason))

    # El clima es común a todo el campo (celda de 0,5°); la pendiente se calcula para cada parcela.
    areas = [(plot.id, shape(plot.geometry.model_dump())) for plot in request.plots] or [("field", field)]
    slopes = {plot_id: mean_slope(area) for plot_id, area in areas}
    if all(value is None for value in slopes.values()) and weather_failed:
        raise DependencyUnavailable("source_unavailable", "No se pudo consultar NASA POWER ni Open-Meteo.")

    result_indicators, result_missing = [], []
    for plot_id, _ in areas:
        result_indicators += [{"plotId": plot_id, **item} for item in indicators]
        result_missing += [{"plotId": plot_id, "variable": v, "reason": r} for v, r in missing]
        if slopes[plot_id] is None:
            result_missing.append({"plotId": plot_id, "variable": "slope",
                                   "reason": "No se pudo obtener la elevación de Open-Meteo."})
        else:
            result_indicators.append({
                "plotId": plot_id,
                "variable": "slope",
                "value": slopes[plot_id],
                "unit": "%",
                "source": "Copernicus DEM GLO-90 (Open-Meteo)",
                "resolution": "90 m",
                "period": None,
                "coverage": 1.0,
            })
    return {"simulated": False, "indicators": result_indicators, "missing": result_missing}
