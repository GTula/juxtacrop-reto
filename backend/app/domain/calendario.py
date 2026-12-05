"""Calendario de siembra y cosecha (tarjeta 6.1).

Dice qué cultivos pueden ir uno detrás de otro según las fechas: por ejemplo,
después de un trigo (cosechado a fines de noviembre) el verano tiene que ser de
segunda (siembra en diciembre), así que el arroz (siembra en octubre) no entra.
Datos en config/calendario.json; fuentes en docs/requisitos/calendario-cultivos.md.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.services.catalog import load_catalog

CALENDAR_PATH = Path(__file__).resolve().parents[2] / "config" / "calendario.json"

MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
          "agosto", "setiembre", "octubre", "noviembre", "diciembre"]
WINTER_TYPES = {"winter", "cover", "pasture"}
SUMMER_TYPES = {"first", "second"}


@lru_cache
def load_calendar() -> dict:
    return json.loads(CALENDAR_PATH.read_text(encoding="utf-8"))


def plantings(crop: str) -> list[dict]:
    return load_calendar()["crops"][crop]["plantings"]


def month_range(months: list[int]) -> str:
    start, end = (MONTHS[m - 1] for m in months)
    return start if start == end else f"{start} a {end}"


def _frees_at(planting: dict) -> int:
    """Primer mes en que la chacra queda libre (cosecha o supresión)."""
    if planting["type"] == "pasture":
        return 1  # una pastura que termina se puede levantar cuando haga falta: no limita por fechas
    return (planting.get("harvest") or planting["end"])[0]


@dataclass
class Fit:
    ok: bool
    planting: dict | None  # cómo se siembra el cultivo siguiente, si entra
    reason: str


def can_follow(previous: str | None, following: str) -> Fit:
    """¿Puede sembrarse `following` en la temporada siguiente a `previous`?

    `previous` es None si la temporada anterior quedó libre. Las pasturas que
    siguen ocupando la chacra se resuelven aparte (ver `seasons_occupied`).
    """
    options = plantings(following)
    winter = options[0]["type"] in WINTER_TYPES
    if previous is None:
        # Chacra libre: verano de primera si existe; en invierno, cualquier siembra
        chosen = next((p for p in options if p["type"] in ("first", *WINTER_TYPES)), options[0])
        return Fit(True, chosen, "La temporada anterior quedó libre.")

    # Si el anterior es un verano con siembra de primera o de segunda, se toma la
    # que libera más tarde (no sabemos cuál fue): así no se promete lo que quizás no entra.
    before = max(plantings(previous), key=_frees_at)
    frees = _frees_at(before)
    for planting in options:
        if planting["sowing"][0] >= frees:
            return Fit(True, planting, "")
    first = options[0]
    return Fit(
        False,
        None,
        f"{_name(following)} se siembra de {month_range(first['sowing'])}, antes de que se libere la "
        f"chacra después de {_name(previous).lower()} ({month_range(before.get('harvest') or before['end'])}).",
    )


def _name(crop: str) -> str:
    return next((c["name"] for c in load_catalog()["crops"] if c["id"] == crop), crop)


def seasons_occupied(crop: str) -> int:
    """Temporadas seguidas que ocupa el cultivo (más de 1 solo en pasturas)."""
    return plantings(crop)[0].get("seasons", 1)


def is_verified(crop: str) -> bool:
    return all(p["verified"] for p in plantings(crop))
