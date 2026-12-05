"""Valida la lluvia y la temperatura de NASA POWER y ERA5 contra estaciones de INUMET (tarjeta 9.2).

Baja los datos diarios de las estaciones uruguayas publicadas en GHCN-Daily (NOAA), los pasa a
meses completos y los compara, en el mismo punto que usaría la app, con:
- NASA POWER (lluvia elegida en el ADR 0001) y ERA5 (temperatura elegida, respaldo de lluvia);
- mes a mes: sesgo, error medio y correlación;
- temporada a temporada: si la fuente y la estación ponen cada año en el mismo tercio
  (seco, normal o húmedo), que es lo que usan los escenarios 7.1.

Uso (desde backend/):  python scripts/validar_estaciones.py
Escribe docs/validacion/estaciones.md y docs/validacion/estaciones.json.
"""

import csv
import hashlib
import io
import json
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from statistics import mean

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.domain.validacion import compare, monthly_from_daily, season_totals, tercile_agreement  # noqa: E402

YEARS = (2001, 2025)
GHCN_URL = "https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/{}.csv"
POWER_URL = "https://power.larc.nasa.gov/api/temporal/monthly/point"
ERA5_URL = "https://archive-api.open-meteo.com/v1/archive"
DOCS = Path(__file__).resolve().parents[2] / "docs" / "validacion"

# Estaciones de INUMET en GHCN-Daily con lluvia desde antes de 2005 hasta después de 2020
STATIONS = {
    "UY000086315": "Bella Unión", "UY000086330": "Artigas", "UYM00086350": "Rivera",
    "UY000086360": "Salto", "UY000001405": "Tacuarembó", "UY000086430": "Paysandú",
    "UY000001856": "Young", "UY000001915": "Paso de los Toros", "UY000001709": "Melo",
    "UY000086490": "Mercedes", "UY000002206": "Durazno", "UYM00086500": "Treinta y Tres",
    "UYM00086560": "Colonia (Laguna de los Patos)", "UY000086565": "Rocha", "UYM00086580": "Montevideo (Carrasco)",
}
# Temporadas de los escenarios: ciclo típico de un cultivo de invierno (trigo) y de uno de verano (soja)
SEASONS = {"invierno (jun–nov)": [6, 7, 8, 9, 10, 11], "verano (nov–abr)": [11, 12, 1, 2, 3, 4]}
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


CACHE = Path(tempfile.gettempdir()) / "juxtacrop-validacion"


def fetch(url: str, params: dict | None = None) -> str:
    """GET con caché en disco y reintentos (Open-Meteo limita los pedidos por minuto)."""
    CACHE.mkdir(exist_ok=True)
    path = CACHE / hashlib.sha1(f"{url}{sorted((params or {}).items())}".encode()).hexdigest()
    if path.exists():
        return path.read_text(encoding="utf-8")
    for attempt in range(6):
        response = httpx.get(url, params=params, timeout=180, follow_redirects=True)
        if response.status_code == 429:
            time.sleep(65)
            continue
        response.raise_for_status()
        path.write_text(response.text, encoding="utf-8")
        return response.text
    response.raise_for_status()


def _tenths(value: str) -> float | None:
    value = value.strip()
    return int(value) / 10 if value else None


def station(code: str) -> dict:
    """Datos diarios de la estación; descarta los valores con bandera de calidad de GHCN."""
    rows, meta = [], {}
    for r in csv.DictReader(io.StringIO(fetch(GHCN_URL.format(code)))):
        if not YEARS[0] <= int(r["DATE"][:4]) <= YEARS[1]:
            continue
        meta = {"lat": float(r["LATITUDE"]), "lon": float(r["LONGITUDE"])}

        def ok(field):
            flags = (r.get(f"{field}_ATTRIBUTES") or ",,").split(",")
            return len(flags) < 2 or not flags[1].strip()  # segundo campo: bandera de calidad

        tavg = _tenths(r.get("TAVG") or "") if ok("TAVG") else None
        if tavg is None and (r.get("TMAX") or "").strip() and (r.get("TMIN") or "").strip() and ok("TMAX") and ok("TMIN"):
            tavg = (_tenths(r["TMAX"]) + _tenths(r["TMIN"])) / 2
        rows.append({"date": r["DATE"], "prcp": _tenths(r.get("PRCP") or "") if ok("PRCP") else None, "tavg": tavg})
    return {**meta, **monthly_from_daily(rows)}


def power(lat: float, lon: float) -> dict:
    p = json.loads(fetch(POWER_URL, {
        "parameters": "PRECTOTCORR,T2M", "community": "AG", "latitude": round(lat, 1), "longitude": round(lon, 1),
        "start": YEARS[0], "end": YEARS[1], "format": "JSON"}))["properties"]["parameter"]
    rain, temp = {}, {}
    for year in range(YEARS[0], YEARS[1] + 1):
        for m in range(1, 13):
            key = f"{year}{m:02d}"
            r, t = p["PRECTOTCORR"].get(key), p["T2M"].get(key)
            if r is not None and r >= 0:
                rain[(year, m)] = r * DAYS[m - 1]
            if t is not None and t > -900:
                temp[(year, m)] = t
    return {"rainfall": rain, "temperature": temp}


def era5(lat: float, lon: float) -> dict:
    d = json.loads(fetch(ERA5_URL, {
        "latitude": round(lat, 1), "longitude": round(lon, 1), "start_date": f"{YEARS[0]}-01-01",
        "end_date": f"{YEARS[1]}-12-31", "daily": "temperature_2m_mean,precipitation_sum", "models": "era5",
        "timezone": "UTC"}))["daily"]
    return monthly_from_daily([{"date": t, "prcp": p, "tavg": a}
                               for t, p, a in zip(d["time"], d["precipitation_sum"], d["temperature_2m_mean"])])


def evaluate(code: str) -> dict:
    st = station(code)
    sources = {"NASA POWER": power(st["lat"], st["lon"]), "ERA5": era5(st["lat"], st["lon"])}
    out = {"code": code, "name": STATIONS[code], "lat": st["lat"], "lon": st["lon"],
           "rainMonths": len(st["rainfall"]), "tempMonths": len(st["temperature"]), "sources": {}}
    for name, src in sources.items():
        out["sources"][name] = {
            "rainfall": compare(st["rainfall"], src["rainfall"]),
            "temperature": compare(st["temperature"], src["temperature"]),
            "terciles": {s: tercile_agreement(season_totals(st["rainfall"], months), season_totals(src["rainfall"], months))
                         for s, months in SEASONS.items()},
        }
    return out


def report(results: list[dict]) -> str:
    lines = [
        "# Validación de las fuentes de clima contra estaciones (tarjeta 9.2)",
        "",
        f"Generado el {date.today().isoformat()} con `backend/scripts/validar_estaciones.py` (se puede volver a correr).",
        "",
        "Estaciones de INUMET publicadas en GHCN-Daily (NOAA), 2001–2025. Solo se usan meses con al menos el 90 % "
        "de los días con dato y sin bandera de calidad. Cada fuente se consulta en el punto de la estación "
        "redondeado a 0,1°, como hace la app. Sesgo y error en mm/mes (lluvia) y °C (temperatura); sesgo = fuente − estación.",
        "",
    ]
    for var, unit, title in (("rainfall", "mm", "Lluvia mensual"), ("temperature", "°C", "Temperatura media mensual")):
        lines += [f"## {title}", "", "| Estación | Meses | Fuente | Sesgo | Error medio | Correlación |", "|---|---|---|---|---|---|"]
        for r in results:
            for src, data in r["sources"].items():
                c = data[var]
                if c:
                    lines.append(f"| {r['name']} | {c['months']} | {src} | {c['bias']:+.1f} {unit} | {c['mae']:.1f} {unit} | "
                                 f"{c['correlation']:.2f} |")
        lines.append("")
    lines += ["## Escenarios: ¿coincide el tercio de cada año?", "",
              "Para cada temporada se suma la lluvia de cada año, se ordenan los años y se dividen en tercios (seco, normal, "
              "húmedo) por separado en la estación y en la fuente. **Coincidencia**: años en el mismo tercio (al azar sería "
              "33 %). **Secos acertados**: de los años secos de la estación, cuántos marca secos la fuente. **Opuestos**: años "
              "que una marca secos y la otra húmedos (el error grave).", "",
              "| Estación | Temporada | Fuente | Años | Coincidencia | Secos acertados | Opuestos | Correlación |",
              "|---|---|---|---|---|---|---|---|"]
    for r in results:
        for src, data in r["sources"].items():
            for season, t in data["terciles"].items():
                if t:
                    lines.append(f"| {r['name']} | {season} | {src} | {t['years']} | {100 * t['agreement']:.0f} % | "
                                 f"{100 * t['dryHits']:.0f} % | {100 * t['opposite']:.0f} % | {t['correlation']:.2f} |")
    lines.append("")

    # Resumen por fuente
    lines += ["## Resumen", "", "| Fuente | Lluvia: correlación media | Lluvia: error medio | Temp.: error medio | "
              "Tercios: coincidencia media | Tercios: opuestos |", "|---|---|---|---|---|---|"]
    summary = {}
    for src in ("NASA POWER", "ERA5"):
        rain = [r["sources"][src]["rainfall"] for r in results if r["sources"][src]["rainfall"]]
        temp = [r["sources"][src]["temperature"] for r in results if r["sources"][src]["temperature"]]
        terc = [t for r in results for t in r["sources"][src]["terciles"].values() if t]
        summary[src] = {
            "rainCorrelation": mean(c["correlation"] for c in rain) if rain else None,
            "rainMae": mean(c["mae"] for c in rain) if rain else None,
            "tempMae": mean(c["mae"] for c in temp) if temp else None,
            "agreement": mean(t["agreement"] for t in terc) if terc else None,
            "opposite": mean(t["opposite"] for t in terc) if terc else None,
            "stations": len(rain),
        }
        s = summary[src]
        def fmt(v, pattern):
            return "–" if v is None else pattern.format(v)
        lines.append(f"| {src} | {fmt(s['rainCorrelation'], '{:.2f}')} | {fmt(s['rainMae'], '{:.1f} mm')} | "
                     f"{fmt(s['tempMae'], '{:.2f} °C')} | {fmt(s['agreement'] and 100 * s['agreement'], '{:.0f} %')} | "
                     f"{fmt(s['opposite'] if s['opposite'] is None else 100 * s['opposite'], '{:.0f} %')} |")
    lines.append("")
    return "\n".join(lines), summary


def main():
    with ThreadPoolExecutor(max_workers=1) as pool:  # de a uno: Open-Meteo limita los pedidos
        results = []
        for result in pool.map(_safe, STATIONS):
            if result:
                results.append(result)
                print(f"{result['name']}: {result['rainMonths']} meses de lluvia, {result['tempMonths']} de temperatura")
    text, summary = report(results)
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "estaciones.md").write_text(text, encoding="utf-8")

    def keys(obj):
        return {k: keys(v) for k, v in obj.items()} if isinstance(obj, dict) else obj

    (DOCS / "estaciones.json").write_text(json.dumps({"summary": summary, "stations": keys(results)},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False))


def _safe(code):
    try:
        return evaluate(code)
    except (httpx.HTTPError, KeyError, ValueError) as error:
        print(f"{STATIONS[code]}: sin datos ({error})")
        return None


if __name__ == "__main__":
    main()
