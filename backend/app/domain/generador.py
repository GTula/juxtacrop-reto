"""Generador de rotaciones (tarjetas 6.4 y nice to have 2).

Arma planes de varias temporadas seguidas (3 años por defecto) para una parcela,
eligiendo en cada temporada un cultivo con el motor de aptitud (6.3). Como el
puntaje de cada temporada depende de lo sembrado antes (fechas y reglas de
rotación), busca paso a paso quedándose con los mejores planes parciales
(búsqueda en haz). Devuelve las mejores alternativas que difieran entre sí.
Parámetros en config/reglas/generador.json.
"""

import json
from datetime import date
from functools import lru_cache
from pathlib import Path
from statistics import mean

from app.domain import aptitud
from app.domain.rotacion.rules import check_sequence, season_id, season_index, season_label

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "reglas" / "generador.json"


@lru_cache
def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def next_season(today: date | None = None) -> str:
    """Primera temporada que todavía se puede planificar.

    Entre enero y abril, el invierno de ese año; entre mayo y octubre, el verano
    de ese año; en noviembre y diciembre, el invierno del año siguiente.
    """
    today = today or date.today()
    if today.month <= 4:
        return f"{today.year}-winter"
    if today.month <= 10:
        return f"{today.year}-summer"
    return f"{today.year + 1}-winter"


def _step(plan: list[dict], history: list[tuple[str, str]], season: str, climate: dict,
          irrigation: bool, soil: dict | None, excluded: frozenset = frozenset()) -> list[dict]:
    """Opciones para la temporada siguiente de un plan parcial."""
    entries = history + [(p["season"], p["crop"]) for p in plan]
    pasture = aptitud._occupying_pasture(entries, season)
    if pasture:
        # La pastura sigue: no se elige otro cultivo
        sown = next(p for p in plan if p["season"] == pasture[0]) if any(p["season"] == pasture[0] for p in plan) else None
        score = sown["score"] if sown else None
        return [{"season": season, "crop": pasture[1], "planting": "pasture", "score": score,
                 "continues": True, "result": None, "sown": sown["result"] if sown else None}]
    return [
        {"season": season, "crop": r["crop"], "planting": r["planting"], "score": r["score"],
         "continues": False, "result": r}
        for r in aptitud.rank(season, entries, climate, irrigation, soil)
        if r["fits"] and r["crop"] not in excluded
    ]


def plan_scenarios(results: list[dict | None]) -> dict | None:
    """Puntaje medio del plan en un año seco, normal y húmedo (cada temporada con su propio tercil)."""
    parts = [r["scenarios"] for r in results if r and r.get("scenarios")]
    if not parts or len(parts) < len([r for r in results if r]):
        return None
    return {k: round(mean(p[k]["score"] for p in parts)) for k in aptitud.SCENARIOS}


def _plan_score(plan: list[dict]) -> float:
    scores = [p["score"] for p in plan if p["score"] is not None]
    return mean(scores) if scores else 0.0


def generate(history: list[tuple[str, str]], climate: dict, soil: dict | None = None,
             irrigation: bool = False, start: str | None = None,
             excluded: list[str] | None = None) -> list[dict]:
    """Mejores planes para una parcela, ordenados del mejor al peor.

    `excluded`: cultivos que el productor no quiere sembrar (una pastura ya sembrada sigue igual).
    """
    config = load_config()
    excluded = frozenset(excluded or ())
    start = start or next_season()
    seasons = [season_id(season_index(start) + k) for k in range(config["horizonSeasons"])]
    # El historial que interesa es el anterior al plan
    history = [(s, c) for s, c in history if season_index(s) < season_index(start)]

    beam: list[list[dict]] = [[]]
    for season in seasons:
        expanded = [plan + [option]
                    for plan in beam
                    for option in _step(plan, history, season, climate, irrigation, soil, excluded)]
        # Como mucho la mitad del plan con pasturas (límite provisorio; justificación y estado de la
        # fuente en docs/requisitos/generador-rotaciones.md)
        limit = config["maxPastureShare"] * config["horizonSeasons"]
        expanded = [plan for plan in expanded if sum(p["planting"] == "pasture" for p in plan) <= limit]
        if not expanded:
            break
        expanded.sort(key=_plan_score, reverse=True)
        # Además de los mejores en general, se guardan los mejores de cada estrategia de invierno,
        # para no perder planes con grano de invierno o pasturas aunque puntúen algo menos
        beam = expanded[:config["beamWidth"]]
        for key in {_strategy(plan) for plan in expanded}:
            beam += [plan for plan in expanded if _strategy(plan) == key][:config["perStrategy"]]
        beam = sorted({id(p): p for p in beam}.values(), key=_plan_score, reverse=True)

    alternatives = [_describe(plan, history, rank) for rank, plan in enumerate(_pick(beam, config), start=1)]
    # Si la mejor en un año seco no es la recomendada, se avisa: es la opción más segura ante una seca
    dry = [a for a in alternatives if a["scenarios"]]
    if len(dry) > 1:
        safest = max(dry, key=lambda a: a["scenarios"]["dry"])
        if safest is not alternatives[0] and safest["scenarios"]["dry"] > alternatives[0]["scenarios"]["dry"]:
            safest["benefits"].insert(0, "La que mejor aguanta un año seco")
    return alternatives


def _strategy(plan: list[dict]) -> str:
    """Cómo usa el plan los inviernos: grano, cobertura, pastura o una mezcla."""
    kinds = {p["planting"] for p in plan if p["planting"] in ("winter", "cover", "pasture")}
    return "+".join(sorted(kinds)) or "none"


def _pick(beam: list[list[dict]], config: dict) -> list[list[dict]]:
    """Las mejores alternativas: primero una por estrategia distinta, después las que más difieran."""
    chosen: list[list[dict]] = []

    def different(plan):
        crops = [p["crop"] for p in plan]
        return all(sum(a != b for a, b in zip(crops, [p["crop"] for p in other])) >= config["minDifferentSeasons"]
                   for other in chosen)

    for plan in beam:  # ya ordenados de mejor a peor
        if len(chosen) < config["alternatives"] and _strategy(plan) not in {_strategy(c) for c in chosen} \
                and different(plan):
            chosen.append(plan)
    for plan in beam:
        if len(chosen) < config["alternatives"] and plan not in chosen and different(plan):
            chosen.append(plan)
    return sorted(chosen, key=_plan_score, reverse=True)


def _describe(plan: list[dict], history: list[tuple[str, str]], rank: int) -> dict:
    names = [aptitud._name(p["crop"]) for p in plan]
    unique = list(dict.fromkeys(names))
    findings = [
        f for f in check_sequence(history + [(p["season"], p["crop"]) for p in plan])
        if any(s in f["seasons"] for s in (p["season"] for p in plan)) and f["rule"] != "insufficientHistory"
    ]
    score = round(_plan_score(plan))
    families = {aptitud._crops()[p["crop"]]["family"] for p in plan}
    protective = [p for p in plan if p["planting"] in ("cover", "pasture")]

    reason = (f"Puntaje medio {score} en {len(plan)} temporadas. Rota {len(families)} "
              f"{'familia' if len(families) == 1 else 'familias'} de cultivos")
    reason += (f" e incluye {aptitud._name(protective[0]['crop'], False)} para cubrir el suelo."
               if protective else ".")

    evidence, gaps = [], []
    for p in plan:
        label = season_label(p["season"]).capitalize()
        if p["continues"]:
            evidence.append({"statement": f"{label}: {aptitud._name(p['crop'])} (sigue la pastura)",
                             "value": "—", "source": "Calendario de cultivos: duración de la pastura"})
            continue
        result = p["result"]
        evidence.append({
            "statement": f"{label}: {aptitud._name(p['crop'])} ({PLANTING_NAMES[p['planting']]})",
            "value": f"{p['score']}/100",
            "source": "Motor de aptitud: EcoCrop (FAO), NASA POWER, SoilGrids y reglas de rotación",
        })
        gaps += result["gaps"]
    if any(p["planting"] == "cover" for p in plan):
        gaps.append("Las coberturas no se cosechan: el puntaje todavía no considera el ingreso de cada cultivo.")

    return {
        "id": f"alt-{rank}",
        "name": " → ".join(unique[:4]) + (" …" if len(unique) > 4 else ""),
        "score": score,
        "light": aptitud._light(score),
        "assignments": [{"season": p["season"], "crop": p["crop"], "planting": p["planting"],
                         "score": p["score"]} for p in plan],
        # Una pastura que sigue se cuenta con la evaluación de cuando se sembró
        "scenarios": plan_scenarios([p["sown"] if p["continues"] else p["result"]
                                     for p in plan if not p["continues"] or p.get("sown")]),
        "reason": reason,
        "evidence": evidence,
        "benefits": list(dict.fromkeys(f["title"] for f in findings if f["severity"] == "positive")),
        "risks": list(dict.fromkeys(f["title"] for f in findings if f["severity"] in ("alert", "warning"))),
        "gaps": list(dict.fromkeys(gaps)),
    }


PLANTING_NAMES = {
    "winter": "cultivo de invierno",
    "first": "de primera",
    "second": "de segunda",
    "cover": "cobertura",
    "pasture": "pastura",
}


def evaluate_plan(history: list[tuple[str, str]], plan: list[tuple[str, str | None]], climate: dict,
                  soil: dict | None = None, irrigation: bool = False) -> dict:
    """Evalúa un plan armado o modificado por el productor, temporada por temporada.

    Para cada temporada devuelve la evaluación del cultivo elegido y el ranking de opciones
    (teniendo en cuenta lo elegido antes), para poder explicar cada cambio al momento.
    `plan` es [(temporada, cultivo o None)] en orden.
    """
    first = season_index(plan[0][0]) if plan else 0
    history = [(s, c) for s, c in history if season_index(s) < first]
    chosen: list[tuple[str, str]] = []
    seasons = []
    for season, crop in plan:
        entries = history + chosen
        options = aptitud.rank(season, entries, climate, irrigation, soil)
        pick = None
        if crop:
            pick = next((o for o in options if o["crop"] == crop), None) \
                or aptitud.evaluate(crop, season, entries, climate, irrigation, soil)
            chosen.append((season, crop))
        seasons.append({"season": season, "chosen": pick, "options": options})

    scores = [s["chosen"]["score"] for s in seasons if s["chosen"] and s["chosen"]["fits"]]
    score = round(mean(scores)) if scores else None
    findings = [
        f for f in check_sequence(history + chosen)
        if any(s in f["seasons"] for s, _ in chosen) and f["rule"] != "insufficientHistory"
    ]
    blocked = [s for s in seasons if s["chosen"] and not s["chosen"]["fits"]]
    return {
        "seasons": seasons,
        "score": score,
        "scenarios": plan_scenarios([s["chosen"] for s in seasons if s["chosen"] and s["chosen"]["fits"]]),
        "light": aptitud._light(score) if score is not None else None,
        "benefits": list(dict.fromkeys(f["title"] for f in findings if f["severity"] == "positive")),
        "risks": list(dict.fromkeys(
            [f["title"] for f in findings if f["severity"] in ("alert", "warning")]
            + [f"{season_label(s['season']).capitalize()}: {s['chosen']['reasons'][0]}" for s in blocked])),
        "empty": [s["season"] for s in seasons if s["chosen"] is None],
    }
