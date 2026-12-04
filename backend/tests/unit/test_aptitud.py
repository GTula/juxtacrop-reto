from app.domain.aptitud import candidates, climate_score, cycle_months, evaluate, ramp, rank
from app.domain.calendario import plantings

# Climatología de NASA POWER para Río Negro (-32,75; -57,7), 2001–2025
CLIMATE = {
    "temperature": [24.86, 23.85, 21.52, 17.88, 13.99, 11.19, 10.47, 12.22, 14.14, 17.37, 20.35, 22.95],
    "rainfall": [128.3, 143.9, 118.4, 140.1, 109.7, 79.2, 64.2, 98.0, 102.3, 138.0, 110.7, 123.1],
}


def test_ramp_follows_ecocrop():
    assert ramp(5, 10, 20, 30) == 0
    assert ramp(15, 10, 20, 30) == 50
    assert ramp(20, 10, 20, 30) == 100
    assert ramp(25, 10, 20, 30) == 50
    assert ramp(30, 10, 20, 30) == 0


def test_cycle_goes_from_sowing_to_harvest_across_new_year():
    soy_second = next(p for p in plantings("soybean") if p["type"] == "second")
    assert cycle_months(soy_second) == [12, 1, 2, 3, 4]
    assert cycle_months(plantings("alfalfa")[0]) == list(range(1, 13))


def test_rice_needs_irrigation():
    rice = plantings("rice")[0]
    dry = climate_score("rice", rice, CLIMATE, irrigation=False)
    irrigated = climate_score("rice", rice, CLIMATE, irrigation=True)
    assert dry["rainfall"]["score"] < 20
    assert irrigated["rainfall"]["score"] == 100 and irrigated["score"] > dry["score"]


def test_excess_rain_does_not_zero_out_sorghum():
    sorghum = next(p for p in plantings("sorghum") if p["type"] == "first")
    result = climate_score("sorghum", sorghum, CLIMATE, irrigation=False)
    assert result["rainfall"]["score"] == 50
    assert any("drenaje" in reason for reason in result["reasons"])


def test_rice_after_wheat_is_discarded_by_the_calendar():
    result = evaluate("rice", "2026-summer", [("2026-winter", "wheat")], CLIMATE)
    assert result["fits"] is False and result["score"] is None
    assert "octubre" in result["reasons"][0]


def test_repeating_soybean_lowers_the_score():
    fresh = evaluate("soybean", "2026-summer", [("2025-summer", "corn"), ("2026-winter", "wheat")], CLIMATE)
    repeated = evaluate("soybean", "2026-summer", [("2025-summer", "soybean"), ("2026-winter", "wheat")], CLIMATE)
    assert repeated["score"] < fresh["score"]
    assert repeated["rotation"]["findings"][0]["title"].startswith("Cambiá de cultivo")


def test_unknown_previous_season_is_reported_as_a_gap():
    result = evaluate("corn", "2026-summer", [], CLIMATE)
    assert result["fits"] and result["planting"] == "first"
    assert any("No se sabe" in gap for gap in result["gaps"])


def test_a_pasture_keeps_the_plot_busy():
    entries = [("2025-winter", "alfalfa")]
    other = evaluate("wheat", "2026-winter", entries, CLIMATE)
    assert other["fits"] is False and "alfalfa" in other["reasons"][0]


def test_candidates_match_the_season_and_skip_pea():
    winter = [crop for crop, _ in candidates("2027-winter")]
    summer = [crop for crop, _ in candidates("2026-summer")]
    assert "wheat" in winter and "soybean" not in winter and "pea" not in winter
    assert "soybean" in summer and "wheat" not in summer


def test_rank_puts_fitting_crops_first_sorted_by_score():
    results = rank("2026-summer", [("2026-winter", "wheat")], CLIMATE)
    fitting = [r for r in results if r["fits"]]
    assert results[:len(fitting)] == fitting
    scores = [r["score"] for r in fitting]
    assert scores == sorted(scores, reverse=True)
    assert all(r["light"] in ("green", "yellow", "red") for r in fitting)


def test_pasture_occupancy_counts_from_its_sowing():
    # Trébol rojo (4 temporadas) cargado en cada temporada del historial: se sembró en invierno 2025
    entries = [("2025-winter", "redclover"), ("2025-summer", "redclover"), ("2026-winter", "redclover")]
    assert evaluate("wheat", "2027-winter", entries, CLIMATE)["fits"] is True
    busy = evaluate("soybean", "2026-summer", entries, CLIMATE)
    assert busy["fits"] is False and "trébol rojo" in busy["reasons"][0]


def test_a_pasture_is_not_resown_right_after_it_ends():
    entries = [("2025-winter", "redclover"), ("2025-summer", "redclover"),
               ("2026-winter", "redclover"), ("2026-summer", "redclover")]
    result = evaluate("redclover", "2027-winter", entries, CLIMATE)
    assert result["fits"] is False and "Recién termina" in result["reasons"][0]


def test_crops_only_fit_their_own_season():
    summer_in_winter = evaluate("sunflower", "2027-winter", [], CLIMATE)
    assert summer_in_winter["fits"] is False and "cultivo de verano" in summer_in_winter["reasons"][0]
    assert evaluate("wheat", "2027-summer", [], CLIMATE)["fits"] is False


def test_a_continuing_pasture_fits_in_summer():
    entries = [("2027-winter", "alfalfa")]
    assert evaluate("alfalfa", "2027-summer", entries, CLIMATE)["fits"] is True
