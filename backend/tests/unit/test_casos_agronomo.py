"""Casos reales que pasó el agrónomo consultado (2026): qué recomienda la app y si coincide con lo que él haría.

Cada caso tiene la zona (clima de NASA POWER y ERA5, suelo de SoilGrids, guardados en
fixtures/zonas_casos_agronomo.json para que el test no necesite red), la secuencia de cultivos que
nos pasó y lo que él evaluaría. Lo que él dijo se tradujo a un criterio que se puede comprobar; esa
traducción es nuestra, no de él, y está escrita en cada test.

Cómo se modeló lo que pasó:
- Las secuencias se tomaron como cultivos de invierno y de verano alternados (trigo = invierno, soja =
  verano...). "Avena vicia" (dos coberturas juntas) se modeló como avena.
- La pradera se modeló como la mezcla de festuca, trébol blanco y lotus (la que él dijo que es la más
  usada) y ya terminada (3 años = 6 temporadas, lo mismo que la alfalfa): su recomendación habla de lo que
  se siembra después. Una pradera todavía en curso es otro caso (ver el último test).
- La pendiente no se usó: no tenemos la de esos campos.
- El calendario y las reglas son los de las fuentes publicadas (INIA y otras); lo que contesta el agrónomo no los
  cambia. Por eso el test describe qué hace la app y no la ajusta para que coincida.
"""

import json
from pathlib import Path

import pytest

from app.domain import aptitud, generador

ZONES = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "zonas_casos_agronomo.json")
                   .read_text(encoding="utf-8"))
START = "2027-winter"  # la temporada que sigue al historial de los tres casos


def zone(key: str) -> tuple[dict, dict]:
    data = ZONES[key]
    climate = {**data["climate"], "rainfallByYear": {int(y): v for y, v in data["climate"]["rainfallByYear"].items()}}
    return climate, data["soil"]


def pradera(first_year: int) -> list[tuple[str, str]]:
    """Una pradera de festuca, trébol blanco y lotus: 3 años, 6 temporadas seguidas."""
    return [(f"{first_year + i // 2}-{'winter' if i % 2 == 0 else 'summer'}", "pasturemix") for i in range(6)]


# Soriano, agricultura de secano: trigo-soja-colza-soja-avena y vicia-maíz.
SORIANO = [("2024-winter", "wheat"), ("2024-summer", "soybean"), ("2025-winter", "canola"),
           ("2025-summer", "soybean"), ("2026-winter", "oats"), ("2026-summer", "corn")]
# Paysandú, agrícola-ganadero: trigo-soja-colza-maíz-pradera.
PAYSANDU = [("2022-winter", "wheat"), ("2022-summer", "soybean"), ("2023-winter", "canola"),
            ("2023-summer", "corn")] + pradera(2024)
# Durazno, ganadero-agrícola: trigo-sorgo-pradera.
DURAZNO = [("2023-winter", "wheat"), ("2023-summer", "sorghum")] + pradera(2024)


def options(key: str, history: list[tuple[str, str]], season: str) -> dict[str, dict]:
    climate, soil = zone(key)
    return {r["crop"]: r for r in aptitud.rank(season, history, climate, False, soil)}


def alternatives(key: str, history: list[tuple[str, str]]) -> list[dict]:
    climate, soil = zone(key)
    return generador.generate(history, climate, soil, False, START)


def has_fusariosis_warning(result: dict) -> bool:
    return any("después de maíz" in f["title"] and f["severity"] == "warning" for f in result["rotation"]["findings"])


# ---------- Soriano: "evaluaría siembra de cereal en función de riesgo de fusariosis" ----------

def test_soriano_cereal_after_maize_carries_the_fusariosis_warning():
    """Criterio: trigo y cebada después de maíz (rastrojo de maíz = más fusariosis) llevan el aviso y puntúan menos
    que lo mejor de la temporada."""
    ranked = options("soriano", SORIANO, START)
    best = max(r["score"] for r in ranked.values() if r["fits"])
    for crop in ("wheat", "barley"):
        assert has_fusariosis_warning(ranked[crop]), crop
        assert ranked[crop]["score"] < best, crop


def test_soriano_a_cereal_plan_always_shows_the_risk_and_is_not_the_recommended_one():
    """Criterio: la recomendada no abre con un cereal pegado al maíz, y si una alternativa lo hace, el riesgo
    se ve en sus riesgos (lo que él pide: decidir con el riesgo a la vista)."""
    plans = alternatives("soriano", SORIANO)
    assert plans[0]["assignments"][0]["crop"] not in ("wheat", "barley")
    for plan in plans:
        if plan["assignments"][0]["crop"] in ("wheat", "barley"):
            assert any("después de maíz" in risk for risk in plan["risks"])


# ---------- Paysandú: "evaluaría maíz de primera" ----------

def test_paysandu_first_season_maize_is_the_best_summer_crop_after_the_pradera():
    """Criterio: después de la pradera y una cobertura, el maíz de primera es lo que mejor puntúa en verano."""
    ranked = options("paysandu", PAYSANDU + [(START, "vetch")], "2027-summer")
    fitting = {c: r for c, r in ranked.items() if r["fits"]}
    best = max(fitting, key=lambda c: fitting[c]["score"])
    assert best == "corn" and fitting["corn"]["planting"] == "first"


def test_paysandu_recommended_plan_puts_first_season_maize_right_after_the_pradera():
    """Criterio: la recomendada abre con una cobertura de invierno y siembra maíz de primera en el verano siguiente."""
    plan = alternatives("paysandu", PAYSANDU)[0]
    first_winter = next(a for a in plan["assignments"] if a["season"] == START)
    first_summer = next(a for a in plan["assignments"] if a["season"] == "2027-summer")
    assert first_winter["planting"] == "cover"
    assert first_summer["crop"] == "corn" and first_summer["planting"] == "first"


def test_paysandu_pradera_is_a_good_predecessor_for_wheat():
    """Él: buenas secuencias son "leguminosa antes de cereal" y "rotar con pasturas"."""
    wheat = options("paysandu", PAYSANDU, START)["wheat"]
    assert any(f["severity"] == "positive" and "pradera" in f["title"] for f in wheat["rotation"]["findings"])


# ---------- Durazno: "evaluaría el suelo para maíz o soja de primera" ----------

def test_durazno_soil_is_evaluated_and_suits_first_season_maize_and_soybean():
    """Criterio: el motor evalúa el suelo del campo (SoilGrids) para maíz y soja de primera y los dos entran.
    No se afirma cuál puntúa más: eso depende del clima de la zona."""
    ranked = options("durazno", DURAZNO + [(START, "vetch")], "2027-summer")
    for crop in ("corn", "soybean"):
        result = ranked[crop]
        assert result["fits"] and result["planting"] == "first", crop
        assert result["soil"] is not None and result["soil"]["score"] >= 80, crop


def test_durazno_some_recommended_plan_sows_first_season_maize_or_soybean():
    """Criterio: alguna de las recomendadas siembra maíz o soja de primera, como él propone evaluar. En esa zona el
    clima del ciclo (poca lluvia) los deja por debajo del sorgo, así que no son lo primero que recomienda la app."""
    plans = alternatives("durazno", DURAZNO)
    assert any(a["crop"] in ("corn", "soybean") and a["planting"] == "first" for p in plans for a in p["assignments"])


# ---------- Una pradera todavía en curso ----------

@pytest.mark.xfail(strict=True, reason="Falla: con una pradera en curso que ocupa casi todo el plan, el generador "
                                       "devuelve un plan de 3 temporadas y puntaje 0 (el tope de pasturas y el "
                                       "puntaje de la pradera ya sembrada no se contemplan).")
def test_a_pradera_still_running_gives_a_full_plan_with_a_score():
    """Paysandú tal como lo listó (pradera sembrada en el otoño de 2026, todavía en curso): el plan debería cubrir las
    6 temporadas y tener un puntaje mayor a 0."""
    history = [("2022-winter", "wheat"), ("2022-summer", "soybean"), ("2023-winter", "canola"),
               ("2023-summer", "corn"), ("2026-winter", "pasturemix")]
    plans = alternatives("paysandu", history)
    assert plans and len(plans[0]["assignments"]) == 6 and plans[0]["score"] > 0
