from datetime import date

from app.domain.calendario import can_follow
from app.domain.generador import _strategy, generate, next_season
from app.domain.rotacion import check_sequence

# Climatología de NASA POWER para Río Negro (-32,75; -57,7), 2001–2025
CLIMATE = {
    "temperature": [24.86, 23.85, 21.52, 17.88, 13.99, 11.19, 10.47, 12.22, 14.14, 17.37, 20.35, 22.95],
    "rainfall": [128.3, 143.9, 118.4, 140.1, 109.7, 79.2, 64.2, 98.0, 102.3, 138.0, 110.7, 123.1],
}
MEDIUM_SOIL = {"clay": 22.0, "sand": 40.0, "silt": 38.0, "ph": 6.5, "organicCarbon": 18.0, "texture": "medium"}
HISTORY = [("2025-summer", "soybean"), ("2026-winter", "wheat"), ("2026-summer", "soybean")]


def test_next_season_skips_what_is_already_sown():
    assert next_season(date(2026, 3, 1)) == "2026-winter"
    assert next_season(date(2026, 8, 1)) == "2026-summer"
    assert next_season(date(2026, 12, 1)) == "2027-winter"


def test_generates_up_to_three_different_six_season_plans():
    plans = generate(HISTORY, CLIMATE, MEDIUM_SOIL, start="2027-winter")
    assert 1 <= len(plans) <= 3
    for plan in plans:
        assert [a["season"] for a in plan["assignments"]] == [
            "2027-winter", "2027-summer", "2028-winter", "2028-summer", "2029-winter", "2029-summer"]
    crops = [[a["crop"] for a in p["assignments"]] for p in plans]
    for i, a in enumerate(crops):
        for b in crops[i + 1:]:
            assert sum(x != y for x, y in zip(a, b)) >= 3


def test_plans_are_sorted_and_explained():
    plans = generate(HISTORY, CLIMATE, MEDIUM_SOIL, start="2027-winter")
    assert [p["score"] for p in plans] == sorted((p["score"] for p in plans), reverse=True)
    for plan in plans:
        assert plan["reason"].startswith("Puntaje medio")
        assert len(plan["evidence"]) == 6


def test_every_step_respects_the_calendar():
    for plan in generate(HISTORY, CLIMATE, MEDIUM_SOIL, start="2027-winter"):
        sequence = [HISTORY[-1][1]] + [a["crop"] for a in plan["assignments"]]
        for previous, following, step in zip(sequence, sequence[1:], plan["assignments"]):
            if step["planting"] == "pasture" and previous == following:
                continue  # la pastura sigue
            assert can_follow(previous, following).ok, (previous, following)


def test_plans_avoid_rotation_alerts():
    for plan in generate(HISTORY, CLIMATE, MEDIUM_SOIL, start="2027-winter"):
        entries = HISTORY + [(a["season"], a["crop"]) for a in plan["assignments"]]
        alerts = [f for f in check_sequence(entries) if f["severity"] == "alert"
                  and any(s.startswith(("2027", "2028", "2029")) for s in f["seasons"])]
        assert not alerts, alerts


def test_alternatives_use_different_winter_strategies_when_possible():
    plans = generate(HISTORY, CLIMATE, MEDIUM_SOIL, start="2027-winter")
    strategies = {_strategy([{"planting": a["planting"]} for a in p["assignments"]]) for p in plans}
    assert len(strategies) >= 2


def test_after_wheat_the_first_summer_is_second_season():
    plans = generate([("2026-winter", "wheat")], CLIMATE, MEDIUM_SOIL, start="2026-summer")
    assert all(p["assignments"][0]["planting"] == "second" for p in plans)


def test_pastures_take_at_most_half_of_the_plan_and_are_not_resown():
    for history in ([], HISTORY):
        for soil in (None, MEDIUM_SOIL):
            for plan in generate(history, CLIMATE, soil, start="2027-winter"):
                crops = [a["crop"] for a in plan["assignments"]]
                pasture = [a for a in plan["assignments"] if a["planting"] == "pasture"]
                assert len(pasture) <= 3, crops
                # La misma pastura no ocupa más temporadas seguidas de las que dura
                assert "redclover," * 5 not in ",".join(crops) + ",", crops


def test_excluded_crops_are_never_suggested():
    plans = generate(HISTORY, CLIMATE, MEDIUM_SOIL, start="2027-winter", excluded=["vetch", "redclover", "soybean"])
    crops = {a["crop"] for p in plans for a in p["assignments"]}
    assert plans and not crops & {"vetch", "redclover", "soybean"}

