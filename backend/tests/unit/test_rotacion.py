from app.domain.rotacion import check_sequence, load_rules
from app.domain.rotacion.rules import season_index, season_label
from app.services.catalog import crop_ids


def rules_fired(entries):
    return [(f["rule"], f["severity"]) for f in check_sequence(entries)]


# ---------- Configuración ----------

def test_config_only_names_catalog_crops_and_known_sources():
    config = load_rules()
    catalog = crop_ids()
    for name, rule in config["rules"].items():
        for key in ("skip", "crops", "stubble", "focus", "hosts", "protective", "legumes", "followers"):
            assert set(rule.get(key, [])) <= catalog, f"{name}.{key}"
        sources = rule["sources"]
        keys = sources if isinstance(sources, list) else [k for v in sources.values() for k in v]
        assert set(keys) <= set(config["sources"]), name


# ---------- Temporadas ----------

def test_summer_goes_between_its_winter_and_the_next():
    assert season_index("2024-winter") < season_index("2024-summer") < season_index("2025-winter")
    assert season_label("2024-summer") == "verano 2024/25"
    assert season_label("2025-winter") == "invierno 2025"


# ---------- Historial insuficiente ----------

def test_empty_or_single_season_history_is_insufficient():
    assert rules_fired([]) == [("insufficientHistory", "info")]
    assert rules_fired([("2024-summer", "soybean")]) == [("insufficientHistory", "info")]


# ---------- Monocultivo ----------

def test_two_soybean_summers_in_a_row_is_a_warning():
    findings = check_sequence([("2023-summer", "soybean"), ("2024-summer", "soybean")])
    assert [(f["rule"], f["severity"]) for f in findings] == [("monoculture", "warning")]
    assert findings[0]["sources"][0]["local"] is True
    assert "320 kg/ha" in findings[0]["message"]
    assert findings[0]["title"] == "Cambiá de cultivo: soja va 2 veranos seguidos."


def test_three_rice_summers_in_a_row_is_an_alert():
    entries = [(f"{year}-summer", "rice") for year in (2022, 2023, 2024)]
    assert rules_fired(entries) == [("monoculture", "alert")]


def test_unknown_season_breaks_the_run():
    # Falta el verano 2023/24 ("No sé"): no se puede afirmar que hubo soja seguida
    assert rules_fired([("2022-summer", "soybean"), ("2024-summer", "soybean")]) == []


def test_crop_without_local_source_is_marked_as_general():
    findings = check_sequence([("2023-summer", "sorghum"), ("2024-summer", "sorghum")])
    assert findings[0]["sources"][0]["local"] is False


# ---------- Rastrojo de cereales (fusariosis) ----------

def test_wheat_after_corn_warns_about_fusarium():
    findings = check_sequence([("2024-summer", "corn"), ("2025-winter", "wheat")])
    assert [(f["rule"], f["severity"]) for f in findings] == [("cerealStubble", "warning")]
    assert findings[0]["crops"] == ["corn", "wheat"]


def test_wheat_after_soybean_does_not_warn_about_stubble():
    rules = [rule for rule, _ in rules_fired([("2024-summer", "soybean"), ("2025-winter", "wheat")])]
    assert "cerealStubble" not in rules


# ---------- Colza ----------

def test_canola_two_winters_in_a_row_is_an_alert():
    assert rules_fired([("2023-winter", "canola"), ("2024-winter", "canola")]) == [("canolaRepeat", "alert")]


def test_canola_three_years_apart_is_fine():
    assert rules_fired([("2021-winter", "canola"), ("2024-winter", "canola")]) == []


# ---------- Esclerotinia ----------

def test_sunflower_after_soybean_warns_about_sclerotinia():
    findings = check_sequence([("2023-summer", "soybean"), ("2024-summer", "sunflower")])
    assert [(f["rule"], f["severity"]) for f in findings] == [("sclerotinia", "warning")]
    assert findings[0]["sources"][0]["local"] is False


def test_soybean_and_canola_without_sunflower_do_not_trigger_sclerotinia():
    rules = [rule for rule, _ in rules_fired([("2023-summer", "soybean"), ("2024-winter", "canola")])]
    assert "sclerotinia" not in rules


def test_sunflower_two_summers_in_a_row_is_reported_once_as_monoculture():
    assert rules_fired([("2023-summer", "sunflower"), ("2024-summer", "sunflower")]) == [("monoculture", "warning")]


# ---------- Pasturas y coberturas ----------

def test_four_seasons_without_pasture_or_cover_is_reported():
    entries = [("2023-winter", "wheat"), ("2023-summer", "soybean"), ("2024-winter", "barley"), ("2024-summer", "sorghum")]
    assert ("noPastureOrCover", "info") in rules_fired(entries)


def test_a_cover_crop_avoids_the_pasture_warning():
    entries = [("2023-winter", "vetch"), ("2023-summer", "corn"), ("2024-winter", "barley"), ("2024-summer", "soybean")]
    assert "noPastureOrCover" not in [rule for rule, _ in rules_fired(entries)]


# ---------- Leguminosas ----------

def test_vetch_before_corn_is_positive_with_inia_figure():
    findings = check_sequence([("2024-winter", "vetch"), ("2024-summer", "corn")])
    assert [(f["rule"], f["severity"]) for f in findings] == [("legumeCredit", "positive")]
    assert "70 y 140 kg" in findings[0]["message"]


# ---------- Orden ----------

def test_findings_are_sorted_from_most_to_least_severe():
    entries = [("2022-summer", "rice"), ("2023-summer", "rice"), ("2024-summer", "rice"),
               ("2024-winter", "vetch"), ("2023-winter", "canola"), ("2025-winter", "canola")]
    severities = [severity for _, severity in rules_fired(entries)]
    order = ["alert", "warning", "info", "positive"]
    assert severities == sorted(severities, key=order.index)


def test_every_finding_has_a_short_title():
    entries = [("2022-summer", "soybean"), ("2023-summer", "soybean"), ("2024-winter", "vetch"),
               ("2024-summer", "corn"), ("2025-winter", "wheat"), ("2025-summer", "sunflower")]
    for finding in check_sequence(entries):
        assert finding["title"] and len(finding["title"]) <= 80, finding
        assert len(finding["title"]) < len(finding["message"])
