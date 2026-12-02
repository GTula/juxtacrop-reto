from app.domain.aptitud import evaluate, soil_score
from app.services import site as site_service
from app.services.soil import texture_class

# Climatología de NASA POWER para Río Negro (-32,75; -57,7), 2001–2025
CLIMATE = {
    "temperature": [24.86, 23.85, 21.52, 17.88, 13.99, 11.19, 10.47, 12.22, 14.14, 17.37, 20.35, 22.95],
    "rainfall": [128.3, 143.9, 118.4, 140.1, 109.7, 79.2, 64.2, 98.0, 102.3, 138.0, 110.7, 123.1],
}

HEAVY = {"clay": 41.0, "sand": 22.0, "silt": 37.0, "ph": 6.3, "organicCarbon": 22.0, "texture": "heavy"}
MEDIUM = {"clay": 22.0, "sand": 40.0, "silt": 38.0, "ph": 6.5, "organicCarbon": 18.0, "texture": "medium"}


def test_texture_classes_follow_the_usda_triangle():
    assert texture_class(clay=45, sand=20, silt=35) == "heavy"   # arcillosa
    assert texture_class(clay=42, sand=10, silt=48) == "heavy"   # arcillo limosa
    assert texture_class(clay=5, sand=88, silt=7) == "light"     # arena
    assert texture_class(clay=10, sand=65, silt=25) == "light"   # franco arenosa
    assert texture_class(clay=20, sand=40, silt=40) == "medium"  # franca
    assert texture_class(clay=30, sand=30, silt=40) == "medium"  # franco arcillosa


def test_texture_outside_ecocrop_range_is_not_suitable():
    alfalfa = soil_score("alfalfa", HEAVY)  # EcoCrop: alfalfa solo tolera texturas medias y livianas
    assert alfalfa["score"] == 0 and "arcillosa" in alfalfa["reasons"][-1]
    assert soil_score("alfalfa", MEDIUM)["score"] > 50


def test_ph_uses_the_ecocrop_ramp():
    acid = dict(MEDIUM, ph=5.0)
    assert soil_score("barley", acid)["ph"]["score"] == 0          # pH mínimo de la cebada: 6
    assert soil_score("barley", MEDIUM)["ph"]["score"] > 0


def test_soil_changes_the_final_score():
    on_heavy = evaluate("alfalfa", "2027-winter", [("2026-summer", "corn")], CLIMATE, soil=HEAVY)
    on_medium = evaluate("alfalfa", "2027-winter", [("2026-summer", "corn")], CLIMATE, soil=MEDIUM)
    assert on_heavy["score"] == 0 and on_medium["score"] > 0
    without = evaluate("alfalfa", "2027-winter", [("2026-summer", "corn")], CLIMATE)
    assert any("Sin datos de suelo" in gap for gap in without["gaps"])


def test_plot_site_reports_steep_slopes_and_coneat(monkeypatch):
    monkeypatch.setattr(site_service, "mean_slope", lambda polygon: 12.5)
    monkeypatch.setattr(site_service, "get_soil", lambda lon, lat: MEDIUM)
    monkeypatch.setattr(site_service, "get_coneat", lambda lon, lat: {"index": 118, "padron": "286",
                                                                      "department": "RIO NEGRO", "group": "10.2"})
    square = {"type": "Polygon", "coordinates": [[[-57.7, -32.7], [-57.69, -32.7], [-57.69, -32.69], [-57.7, -32.69], [-57.7, -32.7]]]}
    result = site_service.plot_site(square)
    assert result["slope"] == 12.5 and result["soil"] == MEDIUM
    assert any("0–9 %" in note for note in result["notes"])
    assert any("CONEAT del padrón: 118" in note for note in result["notes"])
