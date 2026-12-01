"""Reglas de rotación (tarjeta 4.3).

Revisa la secuencia de cultivos de una parcela y devuelve avisos con su fuente.
Los umbrales y las listas de cultivos están en config/reglas/rotacion.json; la
justificación de cada regla, en docs/requisitos/reglas-rotacion.md.

Orden de las temporadas: el verano se siembra en primavera y se cosecha al año
siguiente, así que "2024-summer" (verano 2024/25) va entre "2024-winter" y
"2025-winter".
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.services.catalog import load_catalog

RULES_PATH = Path(__file__).resolve().parents[3] / "config" / "reglas" / "rotacion.json"

SEVERITY_ORDER = {"alert": 0, "warning": 1, "info": 2, "positive": 3}


@lru_cache
def load_rules() -> dict:
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


# ---------- Temporadas ----------

def season_index(season: str) -> int:
    year, kind = season.split("-")
    return int(year) * 2 + (1 if kind == "summer" else 0)


def season_id(index: int) -> str:
    return f"{index // 2}-{'summer' if index % 2 else 'winter'}"


def season_label(season: str) -> str:
    year, kind = season.split("-")
    if kind == "summer":
        return f"verano {year}/{str(int(year) + 1)[-2:]}"
    return f"invierno {year}"


# ---------- Resultado ----------

@dataclass
class Finding:
    rule: str
    severity: str  # alert | warning | info | positive
    seasons: list[str]
    crops: list[str]
    title: str  # recomendación corta, lo primero que lee el productor
    message: str  # justificación
    sources: list[str]


@lru_cache
def _crop_names() -> dict[str, str]:
    return {crop["id"]: crop["name"] for crop in load_catalog()["crops"]}


def _crop_name(crop_id: str, capital: bool = False) -> str:
    name = _crop_names().get(crop_id, crop_id)
    return name if capital else name[0].lower() + name[1:]


def _sources_for(config: dict | list, crop_id: str) -> list[str]:
    if isinstance(config, list):
        return config
    return config.get(crop_id, config["default"])


# ---------- Reglas ----------

def _monoculture(slots: dict[int, str], rule: dict) -> list[Finding]:
    """El mismo cultivo en la misma estación en años seguidos."""
    findings = []
    for index in sorted(slots):
        crop = slots[index]
        if crop in rule["skip"] or slots.get(index - 2) == crop:
            continue  # cultivo excluido, o no es el comienzo de una racha
        run = [index]
        while slots.get(run[-1] + 2) == crop:
            run.append(run[-1] + 2)
        if len(run) < rule["warningAt"]:
            continue
        seasons = [season_id(i) for i in run]
        kind = "veranos" if run[0] % 2 else "inviernos"
        reason = {
            "soybean": "En Uruguay, seguir con soja muy frecuente más de 5 a 7 años redujo el rendimiento "
                       "unos 320 kg/ha por año.",
            "rice": "En los ensayos de INIA, el arroz continuo fue el único con margen bruto negativo.",
            "wheat": "El rastrojo mantiene el hongo de la fusariosis de la espiga.",
            "barley": "El rastrojo mantiene el hongo de la fusariosis de la espiga.",
        }.get(crop, "Repetir el mismo cultivo favorece plagas y enfermedades que se especializan en él.")
        findings.append(Finding(
            rule="monoculture",
            severity="alert" if len(run) >= rule["alertAt"] else "warning",
            seasons=seasons,
            crops=[crop],
            title=f"Cambiá de cultivo: {_crop_name(crop)} va {len(run)} {kind} seguidos.",
            message=f"{_crop_name(crop, True)} en {len(run)} {kind} seguidos "
                    f"({season_label(seasons[0])} a {season_label(seasons[-1])}). {reason}",
            sources=_sources_for(rule["sources"], crop),
        ))
    return findings


def _cereal_stubble(slots: dict[int, str], rule: dict) -> list[Finding]:
    """Trigo o cebada sembrados justo después de trigo, cebada o maíz."""
    findings = []
    for index, crop in sorted(slots.items()):
        previous = slots.get(index - 1)
        if crop in rule["crops"] and previous in rule["stubble"]:
            seasons = [season_id(index - 1), season_id(index)]
            findings.append(Finding(
                rule="cerealStubble",
                severity="warning",
                seasons=seasons,
                crops=[previous, crop],
                title=f"Evitá sembrar {_crop_name(crop)} después de {_crop_name(previous)}.",
                message=f"{_crop_name(crop, True)} sobre rastrojo de {_crop_name(previous)} "
                        f"({season_label(seasons[0])} → {season_label(seasons[1])}). Ese rastrojo es la "
                        "principal fuente del hongo de la fusariosis; INIA recomienda evitar esta secuencia.",
                sources=rule["sources"],
            ))
    return findings


def _canola_repeat(slots: dict[int, str], rule: dict) -> list[Finding]:
    """Colza repetida antes de minYears años."""
    window = rule["minYears"] * 2
    canola = [i for i, crop in sorted(slots.items()) if crop in rule["crops"]]
    findings = []
    for earlier, later in zip(canola, canola[1:]):
        if later - earlier < window:
            seasons = [season_id(earlier), season_id(later)]
            findings.append(Finding(
                rule="canolaRepeat",
                severity="alert",
                seasons=seasons,
                crops=[slots[earlier], slots[later]],
                title=f"No repitas colza antes de {rule['minYears']} años.",
                message=f"Colza en {season_label(seasons[0])} y otra vez en {season_label(seasons[1])}. "
                        "El pie negro (Phoma) sobrevive en el rastrojo; INIA recomienda no sembrar colza "
                        f"sobre colza (intervalo orientativo: {rule['minYears']} años).",
                sources=rule["sources"],
            ))
    return findings


def _sclerotinia(slots: dict[int, str], rule: dict) -> list[Finding]:
    """Girasol cerca de otro hospedante de la esclerotinia."""
    window = rule["minYears"] * 2
    hosts = [i for i, crop in sorted(slots.items()) if crop in rule["hosts"]]
    findings = []
    for position, earlier in enumerate(hosts):
        for later in hosts[position + 1:]:
            if later - earlier >= window:
                break
            pair = [slots[earlier], slots[later]]
            if not any(crop in rule["focus"] for crop in pair):
                continue
            if pair[0] == pair[1] and later - earlier == 2:
                continue  # años seguidos del mismo cultivo: ya lo avisa la regla de monocultivo
            seasons = [season_id(earlier), season_id(later)]
            findings.append(Finding(
                rule="sclerotinia",
                severity="warning",
                seasons=seasons,
                crops=pair,
                title=f"Dejá más tiempo entre {_crop_name(pair[0])} y {_crop_name(pair[1])}."
                      if pair[0] != pair[1] else f"Dejá más tiempo entre un {_crop_name(pair[0])} y el siguiente.",
                message=f"{_crop_name(pair[0], True)} ({season_label(seasons[0])}) y {_crop_name(pair[1])} "
                        f"({season_label(seasons[1])}) comparten la esclerotinia, que sobrevive en el suelo. "
                        "INTA recomienda no incluir otros hospedantes en la rotación del girasol "
                        f"(intervalo orientativo: {rule['minYears']} años).",
                sources=rule["sources"],
            ))
    return findings


def _no_pasture_or_cover(slots: dict[int, str], rule: dict) -> list[Finding]:
    """Ninguna pastura ni cultivo de cobertura en lo cargado."""
    if len(slots) < rule["minKnownSeasons"] or any(crop in rule["protective"] for crop in slots.values()):
        return []
    seasons = [season_id(i) for i in sorted(slots)]
    return [Finding(
        rule="noPastureOrCover",
        severity="info",
        seasons=seasons,
        crops=[],
        title="Sumá una pastura o un cultivo de cobertura.",
        message=f"En las {len(slots)} temporadas cargadas no hubo pasturas ni cultivos de cobertura. En el "
                "ensayo de largo plazo de INIA La Estanzuela, las rotaciones sin pasturas perdieron carbono del "
                "suelo (0,30 a 0,52 t/ha por año) y las rotaciones con pasturas lo aumentaron.",
        sources=rule["sources"],
    )]


def _legume_credit(slots: dict[int, str], rule: dict) -> list[Finding]:
    """Leguminosa justo antes de un cereal: aporte de nitrógeno."""
    findings = []
    for index, crop in sorted(slots.items()):
        following = slots.get(index + 1)
        if crop in rule["legumes"] and following in rule["followers"]:
            seasons = [season_id(index), season_id(index + 1)]
            if crop == "vetch":
                benefit = "La vicia aporta entre 70 y 140 kg de nitrógeno por hectárea."
            else:
                benefit = "Las leguminosas fijan nitrógeno que aprovecha el cultivo siguiente."
            findings.append(Finding(
                rule="legumeCredit",
                severity="positive",
                seasons=seasons,
                crops=[crop, following],
                title=f"Bien: {_crop_name(crop)} antes de {_crop_name(following)} aporta nitrógeno.",
                message=f"{_crop_name(crop, True)} antes de {_crop_name(following)} "
                        f"({season_label(seasons[0])} → {season_label(seasons[1])}). {benefit}",
                sources=_sources_for(rule["sources"], crop),
            ))
    return findings


RULES = {
    "monoculture": _monoculture,
    "cerealStubble": _cereal_stubble,
    "canolaRepeat": _canola_repeat,
    "sclerotinia": _sclerotinia,
    "noPastureOrCover": _no_pasture_or_cover,
    "legumeCredit": _legume_credit,
}


# ---------- Entrada pública ----------

def check_sequence(entries: list[tuple[str, str]]) -> list[dict]:
    """Revisa una secuencia [(temporada, cultivo)] de una parcela.

    Las temporadas que faltan son desconocidas ("No sé"): ninguna regla de
    secuencia salta por encima de ellas.
    """
    slots = {season_index(season): crop for season, crop in entries}
    if len(slots) < 2:
        findings = [Finding(
            rule="insufficientHistory",
            severity="info",
            seasons=[season for season, _ in entries],
            crops=[crop for _, crop in entries],
            title="Cargá al menos dos temporadas para revisar la rotación." if slots
                    else "Sin historial cargado: no se puede revisar la rotación.",
            message="",
            sources=[],
        )]
    else:
        config = load_rules()["rules"]
        findings = [
            finding
            for name, rule in RULES.items()
            if config[name]["enabled"]
            for finding in rule(slots, config[name])
        ]

    sources = load_rules()["sources"]
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], season_index(f.seasons[0]) if f.seasons else 0))
    return [
        {
            "rule": f.rule,
            "severity": f.severity,
            "seasons": f.seasons,
            "crops": f.crops,
            "title": f.title,
            "message": f.message,
            "sources": [sources[key] for key in f.sources],
        }
        for f in findings
    ]
