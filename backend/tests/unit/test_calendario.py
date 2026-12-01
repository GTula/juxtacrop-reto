from app.domain.calendario import (
    can_follow, is_verified, load_calendar, plantings, seasons_occupied, WINTER_TYPES, SUMMER_TYPES,
)
from app.services.catalog import load_catalog


def test_every_catalog_crop_has_a_valid_calendar():
    catalog = {crop["id"]: crop for crop in load_catalog()["crops"]}
    calendar = load_calendar()["crops"]
    assert set(calendar) == set(catalog)
    for crop_id, entry in calendar.items():
        for planting in entry["plantings"]:
            months = planting["sowing"] + planting.get("harvest", []) + planting.get("end", [])
            assert all(1 <= m <= 12 for m in months), crop_id
            assert ("harvest" in planting) != ("end" in planting) or planting["type"] == "pasture", crop_id
            # La estación del catálogo coincide con el tipo de siembra
            season = catalog[crop_id]["season"]
            expected = {"summer": SUMMER_TYPES, "winter": WINTER_TYPES - {"pasture"}, "perennial": {"pasture"}}[season]
            assert planting["type"] in expected, crop_id


def test_after_wheat_only_second_season_summer_crops_fit():
    soy = can_follow("wheat", "soybean")
    assert soy.ok and soy.planting["type"] == "second"
    rice = can_follow("wheat", "rice")
    assert not rice.ok
    assert "octubre" in rice.reason and "trigo" in rice.reason


def test_after_a_cover_crop_first_season_crops_fit():
    rice = can_follow("oats", "rice")
    assert rice.ok and rice.planting["type"] == "first"
    soy = can_follow("vetch", "soybean")
    assert soy.ok and soy.planting["type"] == "first"


def test_canola_frees_the_field_for_second_season_soybean():
    fit = can_follow("canola", "soybean")
    assert fit.ok and fit.planting["type"] == "second"


def test_winter_crops_fit_after_summer_crops():
    for summer in ("soybean", "corn", "sorghum", "rice", "sunflower"):
        for winter in ("wheat", "barley", "canola", "oats", "alfalfa"):
            assert can_follow(summer, winter).ok, (summer, winter)


def test_free_previous_season_prefers_first_season_planting():
    assert can_follow(None, "corn").planting["type"] == "first"


def test_pastures_occupy_several_seasons():
    assert seasons_occupied("alfalfa") == 6
    assert seasons_occupied("redclover") == 4
    assert seasons_occupied("wheat") == 1


def test_crops_without_uruguayan_source_are_flagged():
    assert not is_verified("pea")
    assert not is_verified("sunflower")
    assert is_verified("wheat")
    assert [p["verified"] for p in plantings("soybean")] == [False, True]
