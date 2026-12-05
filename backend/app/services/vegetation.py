"""Índice de vegetación (NDVI) de MODIS MOD13Q1 por punto (ORNL DAAC).

250 m, una imagen cada 16 días. Ver docs/adr/0001-fuentes-de-datos.md.
"""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

import httpx

from app.services import http

MODIS_URL = "https://modis.ornl.gov/rst/api/v1/MOD13Q1"
BAND = "250m_16_days_NDVI"
SCALE = 0.0001
FILL = -3000
MAX_DATES = 10  # límite de fechas por consulta del servicio


def get_ndvi(longitude: float, latitude: float, start: str, end: str) -> dict | None:
    """{'mean': NDVI, 'monthly': [{'month': 'AAAA-MM', 'ndvi'}], 'coverage': 0–1} o None si falla."""
    return _ndvi(round(longitude, 4), round(latitude, 4), start, end)


@http.cached()
def _ndvi(longitude: float, latitude: float, start: str, end: str) -> dict | None:
    point = {"latitude": latitude, "longitude": longitude}
    try:
        dates = http.get(f"{MODIS_URL}/dates", params=point, timeout=20).json()["dates"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
    wanted = [d for d in dates if start <= d["calendar_date"] <= end]
    if not wanted:
        return None
    chunks = [wanted[i:i + MAX_DATES] for i in range(0, len(wanted), MAX_DATES)]

    def fetch(chunk):
        try:
            response = http.get(f"{MODIS_URL}/subset", params={
                **point, "band": BAND, "kmAboveBelow": 0, "kmLeftRight": 0,
                "startDate": chunk[0]["modis_date"], "endDate": chunk[-1]["modis_date"],
            }, timeout=90)
            return response.json()["subset"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return []

    with ThreadPoolExecutor(max_workers=len(chunks)) as pool:
        images = [image for part in pool.map(fetch, chunks) for image in part]
    values = [(image["calendar_date"], image["data"][0] * SCALE)
              for image in images if image.get("data") and image["data"][0] != FILL]
    if not values:
        return None
    by_month = defaultdict(list)
    for day, value in values:
        by_month[day[:7]].append(value)
    return {
        "mean": round(mean(v for _, v in values), 3),
        "monthly": [{"month": m, "ndvi": round(mean(v), 3)} for m, v in sorted(by_month.items())],
        "coverage": round(len(values) / len(wanted), 2),
    }
