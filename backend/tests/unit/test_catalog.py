from app.services.catalog import load_catalog


def test_catalog_size_and_unique_ids():
    ids = [crop["id"] for crop in load_catalog()["crops"]]
    assert 10 <= len(ids) <= 15
    assert len(ids) == len(set(ids))


def test_crop_parameters_are_complete_and_consistent():
    for crop in load_catalog()["crops"]:
        t = crop["temperatureC"]
        assert t["min"] <= t["optimalMin"] <= t["optimalMax"] <= t["max"], crop["id"]
        assert crop["annualRainfallMm"]["min"] <= crop["annualRainfallMm"]["max"], crop["id"]
        assert 0 < crop["cycleDays"]["min"] <= crop["cycleDays"]["max"], crop["id"]
        assert crop["family"], crop["id"]
        assert crop["waterUseMm"] is None or crop["waterUseMm"] > 0, crop["id"]  # None: sin dato con fuente
        assert crop["nitrogenFixation"] in (0, 1, 2), crop["id"]
        assert crop["season"] in ("summer", "winter", "perennial"), crop["id"]
        # En el catálogo actual, solo las leguminosas fijan nitrógeno
        assert (crop["nitrogenFixation"] > 0) == ("Fabaceae" in crop["family"]), crop["id"]
