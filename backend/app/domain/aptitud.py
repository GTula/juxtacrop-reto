"""Motor de aptitud (tarjeta 6.3).

Puntúa de 0 a 100 qué tan apto es cada cultivo para una parcela en una temporada:
- Clima: método EcoCrop (OpenCLIM), con la climatología mensual de NASA POWER
  durante los meses del ciclo según el calendario (6.1).
- Rotación: avisos de las reglas del 4.3 que genera sembrar ese cultivo ahí.
- Calendario: si no entra después del cultivo anterior, queda descartado.
Pesos y umbrales en config/reglas/aptitud.json; método y fuentes en
docs/requisitos/motor-aptitud.md.
"""

import json
from functools import lru_cache
from pathlib import Path
from statistics import mean, median

from app.domain import calendario
from app.domain.rotacion.rules import check_sequence, season_id, season_index, season_label
from app.services.catalog import load_catalog

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "reglas" / "aptitud.json"


@lru_cache
def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


@lru_cache
def _crops() -> dict[str, dict]:
    return {crop["id"]: crop for crop in load_catalog()["crops"]}


def _name(crop_id: str, capital: bool = True) -> str:
    name = _crops()[crop_id]["name"]
    return name if capital else name[0].lower() + name[1:]


# ---------- Clima (EcoCrop) ----------

def ramp(value: float, low: float, mid: float, high: float) -> float:
    """Puntaje EcoCrop: 0 fuera de los límites absolutos, 100 en el punto medio del óptimo."""
    if low < value <= mid:
        return 100 * (value - low) / (mid - low)
    if mid < value < high:
        return 100 * (high - value) / (high - mid)
    return 0.0


def cycle_months(planting: dict) -> list[int]:
    """Meses que el cultivo ocupa la chacra: desde la siembra hasta la cosecha (o supresión)."""
    if planting["type"] == "pasture":
        return list(range(1, 13))
    start, end = planting["sowing"][0], (planting.get("harvest") or planting["end"])[0]
    months = [start]
    while months[-1] != end:
        months.append(months[-1] % 12 + 1)
    return months


def climate_score(crop_id: str, planting: dict, climate: dict, irrigation: bool,
                  rainfall: float | None = None) -> dict:
    """Puntaje de clima del ciclo. Con `rainfall` usa esa lluvia (la de un escenario) en vez del promedio."""
    crop = _crops()[crop_id]
    months = cycle_months(planting)
    temperature = mean(climate["temperature"][m - 1] for m in months)
    if rainfall is None:
        rainfall = sum(climate["rainfall"][m - 1] for m in months)
    t, r, r_abs = crop["temperatureC"], crop["annualRainfallMm"], crop["rainfallAbsoluteMm"]

    t_mid = (t["optimalMin"] + t["optimalMax"]) / 2
    t_score = ramp(temperature, t["min"], t_mid, t["max"])
    reasons = [f"Temperatura media del ciclo ({calendario.month_range([months[0], months[-1]])}): "
               f"{temperature:.1f} °C; óptimo del cultivo {t['optimalMin']}–{t['optimalMax']} °C."]

    r_score, rain_reasons = _rain_score(crop, rainfall, irrigation)
    reasons += rain_reasons

    return {
        "score": round(min(t_score, r_score)),
        "temperature": {"value": round(temperature, 1), "score": round(t_score)},
        "rainfall": {"value": round(rainfall), "score": round(r_score)},
        "reasons": reasons,
    }


def _rain_score(crop: dict, rainfall: float, irrigation: bool) -> tuple[float, list[str]]:
    r, r_abs = crop["annualRainfallMm"], crop["rainfallAbsoluteMm"]
    r_mid = (r["min"] + r["max"]) / 2
    if crop["needsIrrigation"] and irrigation:
        return 100.0, [f"Lluvia del ciclo: {rainfall:.0f} mm; con riego, el agua no limita."]
    score = ramp(rainfall, r_abs["min"], r_mid, r_abs["max"])
    reasons = [f"Lluvia del ciclo: {rainfall:.0f} mm; óptimo del cultivo {r['min']}–{r['max']} mm."]
    if rainfall > r_mid:
        floor = load_config()["climate"]["excessRainFloor"]
        if score < floor:
            score = float(floor)
            reasons.append("Llueve más que el óptimo: el efecto depende del drenaje del suelo.")
    elif crop["needsIrrigation"]:
        reasons.append("Necesita riego: sin riego la lluvia no alcanza.")
    return score, reasons


# ---------- Escenarios seco, normal y húmedo (tarjeta 7.1) ----------

SCENARIOS = ("dry", "normal", "wet")


def cycle_rainfall_by_year(months: list[int], by_year: dict[int, list[float]]) -> list[float]:
    """Lluvia del ciclo en cada año de la serie (un ciclo que cruza el año suma meses del siguiente)."""
    out = []
    for year in sorted(by_year):
        total, y, ok = 0.0, year, True
        for i, m in enumerate(months):
            if i and m < months[i - 1]:
                y += 1
            if y not in by_year:
                ok = False
                break
            total += by_year[y][m - 1]
        if ok:
            out.append(total)
    return out


def tercile_rainfall(values: list[float]) -> dict | None:
    """Lluvia típica (mediana) de los años secos, normales y húmedos, separados por terciles.

    Terciles como en los pronósticos estacionales de la OMM y de INUMET: cada categoría
    tiene un tercio de los años de la serie ("por debajo", "cerca" y "por encima de lo normal").
    """
    if len(values) < 9:
        return None
    ordered = sorted(values)
    third = len(ordered) / 3
    groups = {"dry": ordered[:round(third)], "normal": ordered[round(third):round(2 * third)],
              "wet": ordered[round(2 * third):]}
    return {k: median(v) for k, v in groups.items()}


def scenario_rainfall(planting: dict, climate: dict) -> tuple[dict, int] | None:
    """Lluvia del ciclo en un año seco, normal y húmedo, y cuántos años de la serie se usaron."""
    by_year = climate.get("rainfallByYear")
    if not by_year:
        return None
    values = cycle_rainfall_by_year(cycle_months(planting), by_year)
    rain = tercile_rainfall(values)
    return (rain, len(values)) if rain else None


# ---------- Suelo (EcoCrop: pH y textura) ----------

TEXTURE_NAMES = {"light": "arenosa", "medium": "franca", "heavy": "arcillosa", "organic": "orgánica"}


def soil_score(crop_id: str, soil: dict | None) -> dict | None:
    """pH con la misma rampa de EcoCrop; textura fuera del rango aceptable de EcoCrop = 0."""
    if soil is None:
        return None
    crop = _crops()[crop_id]
    ph, texture = crop["ph"], crop["texture"]
    ph_score = ramp(soil["ph"], ph["min"], (ph["optimalMin"] + ph["optimalMax"]) / 2, ph["max"])
    reasons = [f"pH del suelo {soil['ph']}; óptimo del cultivo {ph['optimalMin']}–{ph['optimalMax']}."]
    name = TEXTURE_NAMES[soil["texture"]]
    if soil["texture"] not in texture["range"]:
        texture_score = 0.0
        reasons.append(f"Suelo de textura {name} ({soil['clay']:.0f} % de arcilla): fuera de lo que tolera el cultivo.")
    else:
        texture_score = 100.0
        if soil["texture"] not in texture["optimal"]:
            reasons.append(f"Suelo de textura {name}: aceptable, pero no la ideal para el cultivo.")
    return {
        "score": round(min(ph_score, texture_score)),
        "ph": {"value": soil["ph"], "score": round(ph_score)},
        "texture": {"value": soil["texture"], "score": round(texture_score)},
        "reasons": reasons,
    }


# ---------- Rotación (reglas 4.3) ----------

def rotation_score(entries: list[tuple[str, str]], season: str, crop_id: str) -> dict:
    """Avisos que genera poner `crop_id` en `season`, después del historial."""
    previous = [(s, c) for s, c in entries if s != season]
    findings = [
        f for f in check_sequence(previous + [(season, crop_id)])
        if season in f["seasons"] and f["rule"] != "insufficientHistory"
    ]
    deltas = load_config()["rotation"]
    score = deltas["start"] + sum(deltas[f["severity"]] for f in findings)
    return {"score": max(0, min(100, score)), "findings": findings}


# ---------- Evaluación ----------

def _occupying_pasture(entries: list[tuple[str, str]], season: str) -> tuple[str, str] | None:
    """La pastura que todavía ocupa la parcela en `season`, si hay una.

    Una pastura aparece en varias temporadas seguidas; se siembra en la primera de la racha.
    """
    index = season_index(season)
    by_index = {season_index(s): c for s, c in entries}
    for start, crop in by_index.items():
        if by_index.get(start - 1) == crop:
            continue  # no es el comienzo de la racha
        if start < index < start + calendario.seasons_occupied(crop):
            return season_id(start), crop
    return None


def candidates(season: str) -> list[tuple[str, dict]]:
    """Cultivos que se pueden sugerir en esa temporada, con su forma de siembra posible."""
    winter = season.endswith("winter")
    out = []
    for crop_id, entry in calendario.load_calendar()["crops"].items():
        if entry.get("suggest", True) is False:
            continue
        types = calendario.WINTER_TYPES if winter else calendario.SUMMER_TYPES
        if any(p["type"] in types for p in entry["plantings"]):
            out.append((crop_id, entry))
    return out


def evaluate(crop_id: str, season: str, entries: list[tuple[str, str]], climate: dict,
             irrigation: bool = False, soil: dict | None = None) -> dict:
    by_season = dict(entries)
    previous_season = season_id(season_index(season) - 1)
    previous = by_season.get(previous_season)
    gaps = []

    winter = season.endswith("winter")
    types = calendario.WINTER_TYPES if winter else calendario.SUMMER_TYPES
    continuing = (_occupying_pasture(entries, season) or (None, None))[1] == crop_id  # una pastura que sigue
    if not continuing and not any(p["type"] in types for p in calendario.plantings(crop_id)):
        kind = "invierno" if winter else "verano"
        other = "verano" if winter else "invierno"
        return _discarded(crop_id, f"{_name(crop_id)} es un cultivo de {other}: no se siembra en {kind}.")
    pasture = _occupying_pasture(entries, season)
    if pasture and pasture[1] != crop_id:
        return _discarded(crop_id, f"La parcela sigue con {_name(pasture[1], False)} "
                                   f"(sembrada en {season_label(pasture[0])}).")
    if not pasture and previous == crop_id and calendario.seasons_occupied(crop_id) > 1:
        return _discarded(crop_id, f"Recién termina {_name(crop_id, False)}: en una rotación con pasturas "
                                   "después de la pastura vienen cultivos, no otra vez la misma pastura.")
    if previous is None:
        gaps.append(f"No se sabe qué hubo en {season_label(previous_season)}: no se pudo revisar si entra por fechas.")
        fit = calendario.can_follow(None, crop_id)
    else:
        fit = calendario.can_follow(previous, crop_id)
        if not fit.ok:
            return _discarded(crop_id, fit.reason)
    planting = fit.planting

    # El puntaje principal es el de un año normal (tercil del medio); los otros dos se informan aparte.
    # Sin la serie año a año, se usa la lluvia promedio.
    scenario_rain = scenario_rainfall(planting, climate)
    climates = ({k: climate_score(crop_id, planting, climate, irrigation, v) for k, v in scenario_rain[0].items()}
                if scenario_rain else None)
    climate_part = climates["normal"] if climates else climate_score(crop_id, planting, climate, irrigation)
    if climates:
        climate_part["reasons"][1] = climate_part["reasons"][1].replace(
            "Lluvia del ciclo:", "Lluvia del ciclo en un año normal:", 1)
    soil_part = soil_score(crop_id, soil)
    rotation_part = rotation_score(entries, season, crop_id)

    def combine(climate_value: int) -> int:
        # Como en EcoCrop, el ambiente vale lo que su factor más limitante (clima o suelo)
        environment = min(climate_value, soil_part["score"]) if soil_part else climate_value
        if environment == 0:
            return 0  # EcoCrop: fuera de los límites absolutos el cultivo no es apto, por más rotación que tenga
        weights = load_config()["weights"]
        return round(weights["environment"] * environment + weights["rotation"] * rotation_part["score"])

    score = combine(climate_part["score"])
    scenarios = None
    if climates:
        scenarios = {k: {"rainfall": climates[k]["rainfall"]["value"], "score": combine(climates[k]["score"])}
                     for k in SCENARIOS}
        scenarios["years"] = scenario_rain[1]
    else:
        gaps.append("Sin la serie de lluvia año a año: se usó la lluvia promedio y no se calcularon "
                    "los escenarios seco, normal y húmedo.")
    if soil_part is None:
        gaps.append("Sin datos de suelo para esta parcela: el puntaje no considera pH ni textura.")

    if not planting["verified"]:
        gaps.append(f"Las fechas de siembra de {_name(crop_id, False)} no tienen fuente uruguaya verificada.")
    return {
        "crop": crop_id,
        "fits": True,
        "planting": planting["type"],
        "score": score,
        "light": _light(score),
        "climate": climate_part,
        "soil": soil_part,
        "scenarios": scenarios,
        "rotation": {"score": rotation_part["score"],
                     "findings": [{"severity": f["severity"], "title": f["title"]} for f in rotation_part["findings"]]},
        "reasons": climate_part["reasons"] + (soil_part["reasons"] if soil_part else [])
                   + [f["title"] for f in rotation_part["findings"]],
        "gaps": gaps,
    }


def _discarded(crop_id: str, reason: str) -> dict:
    return {"crop": crop_id, "fits": False, "planting": None, "score": None, "light": None,
            "climate": None, "soil": None, "scenarios": None, "rotation": None, "reasons": [reason], "gaps": []}


def _light(score: int) -> str:
    lights = load_config()["lights"]
    return "green" if score >= lights["green"] else "yellow" if score >= lights["yellow"] else "red"


def rank(season: str, entries: list[tuple[str, str]], climate: dict, irrigation: bool = False,
         soil: dict | None = None) -> list[dict]:
    results = [evaluate(crop_id, season, entries, climate, irrigation, soil) for crop_id, _ in candidates(season)]
    return sorted(results, key=lambda r: (not r["fits"], -(r["score"] or 0)))
