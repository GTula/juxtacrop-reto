import copy

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_caches():
    """Las consultas externas quedan en memoria: cada test empieza sin nada guardado."""
    from app.services import climatology, soil, terrain, vegetation, weather
    caches = [weather._power, weather._era5, terrain._copernicus, terrain._srtm, soil._soilgrids, soil._coneat,
              climatology._fetch, vegetation._ndvi]
    for cache in caches:
        cache.cache_clear()
    yield
    for cache in caches:
        cache.cache_clear()


def square(west, south, size):
    east, north = west + size, south + size
    ring = [[west, south], [east, south], [east, north], [west, north], [west, south]]
    return {"type": "Polygon", "coordinates": [ring]}


FIELD_REQUEST = {
    "field": square(-58.0, -33.0, 0.02),
    "plots": [
        {"id": "p1", "geometry": square(-58.0, -33.0, 0.01)},
        {"id": "p2", "geometry": square(-57.99, -33.0, 0.01)},  # comparte borde con p1
    ],
    "referencePeriod": {"from": "2025-01-01", "to": "2025-12-31"},
}

HISTORY = [
    {"plotId": "p1", "status": "known", "entries": [{"season": "2025-summer", "crop": "soybean"}]},
    {"plotId": "p2", "status": "unknown", "entries": []},
]

COMPARISON = {
    **FIELD_REQUEST,
    "history": HISTORY,
    "scenario": "dry",
    "plans": [
        {"id": "a", "name": "Actual", "assignments": [{"plotId": "p1", "season": "2027-summer", "crop": "soybean"}]},
        {"id": "b", "name": "Nuevo", "assignments": [{"plotId": "p1", "season": "2027-summer", "crop": "corn"}]},
    ],
}


def post(path, body):
    return client.post(f"/api/v1/{path}", json=body)


def assert_invalid(response, code):
    assert response.status_code == 422, response.text
    body = response.json()
    assert set(body) == {"code", "field", "detail"}
    assert body["code"] == code


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_crops():
    response = client.get("/api/v1/crops")
    assert response.status_code == 200
    assert len(response.json()["crops"]) >= 10


def test_location_search_retries_with_locality(monkeypatch):
    queries = []

    def ide_response(self, url, *, params):
        queries.append(params["q"])
        matches = [{"localidad": "MELO", "departamento": "CERRO LARGO", "lat": -32.3678, "lng": -54.1665}]
        return httpx.Response(200, request=httpx.Request("GET", url), json=matches if params["q"] == "melo" else [])

    monkeypatch.setattr(httpx.Client, "get", ide_response)
    response = client.request("GET", "/api/v1/locations/search", params={"q": "melo, uruguaay"})
    assert queries == ["melo, uruguaay", "melo"]
    assert response.json() == {
        "simulated": False,
        "results": [{"name": "MELO, CERRO LARGO", "latitude": -32.3678, "longitude": -54.1665}],
    }


def test_location_search_without_matches(monkeypatch):
    def ide_response(self, url, *, params):
        return httpx.Response(200, request=httpx.Request("GET", url), json=[])

    monkeypatch.setattr(httpx.Client, "get", ide_response)
    assert client.request("GET", "/api/v1/locations/search", params={"q": "zzz"}).json()["results"] == []


@pytest.mark.parametrize("params", [{}, {"q": ""}, {"q": "   "}])
def test_location_search_requires_query(params):
    assert_invalid(client.get("/api/v1/locations/search", params=params), "invalid_request")


SOIL = {"clay": 22.0, "sand": 40.0, "silt": 38.0, "ph": 6.5, "organicCarbon": 18.0, "texture": "medium"}


@pytest.fixture
def power_response(monkeypatch):
    from app.services import weather
    monkeypatch.setattr(weather, "get_soil", lambda lon, lat: SOIL)
    monkeypatch.setattr(weather, "get_coneat", lambda lon, lat: None)

    def fetch(url, *, params, timeout):
        if url.endswith("/elevation"):
            count = len(params["latitude"].split(","))
            return httpx.Response(200, request=httpx.Request("GET", url), json={
                "elevation": [100, 118, 100, 100] * (count // 4),
            })
        assert params["parameters"] == "PRECTOTCORR,T2M,GWETTOP"
        assert params["longitude"] == pytest.approx(-57.99)
        assert params["latitude"] == pytest.approx(-32.99)
        assert params["start"] == "20250101"
        assert params["end"] == "20251231"
        return httpx.Response(200, request=httpx.Request("GET", url), json={
            "header": {"fill_value": -999},
            "properties": {"parameter": {
                "PRECTOTCORR": {"20250101": 0.07, "20250102": 2.7, "20250103": -999},
                "T2M": {"20250101": 23.98, "20250102": 24.44},
                "GWETTOP": {"20250101": 0.72, "20250102": 0.71, "20250103": -999},
            }},
        })

    monkeypatch.setattr(httpx, "get", fetch)


def test_conditions(power_response):
    response = post("conditions", FIELD_REQUEST)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["simulated"] is False
    reported = {(i["plotId"], i["variable"]) for i in body["indicators"] + body["missing"]}
    assert len(reported) == 10  # 5 variables por 2 parcelas, con dato o con motivo
    assert body["indicators"][0]["period"] == FIELD_REQUEST["referencePeriod"]
    assert [item["value"] for item in body["indicators"]] == [2.77, 24.21, 71.5, 10.0] * 2
    assert [s["plotId"] for s in body["soils"]] == ["p1", "p2"] and body["soils"][0]["soil"]["texture"] == "medium"
    assert body["indicators"][2]["unit"] == "% de saturación"
    assert body["indicators"][2]["coverage"] == pytest.approx(2 / 365)
    assert body["indicators"][3]["period"] is None
    assert body["indicators"][0]["coverage"] == pytest.approx(2 / 365)


def test_conditions_without_parcels(power_response):
    response = post("conditions", {**FIELD_REQUEST, "plots": []})
    assert response.status_code == 200, response.text
    assert [item["plotId"] for item in response.json()["indicators"]] == ["field"] * 4


def test_conditions_preserve_weather_when_elevation_fails(power_response, monkeypatch):
    fetch = httpx.get

    def fetch_without_elevation(url, **kwargs):
        if url.endswith("/elevation") or "opentopodata" in url:
            raise httpx.ReadTimeout("timeout")
        return fetch(url, **kwargs)

    monkeypatch.setattr(httpx, "get", fetch_without_elevation)
    response = post("conditions", {**FIELD_REQUEST, "plots": []})
    assert response.status_code == 200, response.text
    assert [item["variable"] for item in response.json()["indicators"]] == ["rainfall", "temperature", "soilMoisture"]
    assert any(item["variable"] == "slope" for item in response.json()["missing"])


@pytest.mark.parametrize(
    "change, code",
    [
        (lambda r: r["plots"][1].update(geometry=square(-57.0, -33.0, 0.01)), "plot_outside_field"),
        (lambda r: r["plots"][1].update(geometry=square(-57.995, -33.0, 0.01)), "overlapping_plots"),
        (lambda r: r["plots"][1].update(id="p1"), "duplicate_plot_id"),
        (lambda r: r["referencePeriod"].update({"from": "2026-01-01"}), "invalid_period"),
        (lambda r: r["field"]["coordinates"][0].pop(), "invalid_request"),
    ],
)
def test_conditions_rejects_invalid_input(change, code):
    request = copy.deepcopy(FIELD_REQUEST)
    change(request)
    assert_invalid(post("conditions", request), code)


def test_plan_comparison():
    response = post("plan-comparisons", COMPARISON)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["scenario"] == "dry"
    assert [e["planId"] for e in body["evaluations"]] == ["a", "b"]
    without_plan = next(p for p in body["evaluations"][0]["plots"] if p["plotId"] == "p2")
    assert without_plan["score"] is None and without_plan["reason"]


@pytest.mark.parametrize(
    "change, code",
    [
        (lambda r: r["plans"][0]["assignments"][0].update(plotId="x"), "unknown_plot"),
        (lambda r: r["plans"][0]["assignments"][0].update(crop="x"), "unknown_crop"),
        (lambda r: r["plans"].pop(), "invalid_request"),
        (lambda r: r["plans"][1].update(id="a"), "duplicate_plan_id"),
        (lambda r: r["history"].pop(), "invalid_history"),
        (lambda r: r["history"][1].update(status="known"), "invalid_history"),
    ],
)
def test_plan_comparison_rejects_invalid_input(change, code):
    request = copy.deepcopy(COMPARISON)
    change(request)
    assert_invalid(post("plan-comparisons", request), code)


def test_dependency_failure_returns_503(monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr(httpx, "get", fail)
    response = post("conditions", FIELD_REQUEST)
    assert response.status_code == 503
    assert response.json() == {"code": "source_unavailable", "detail": "No se pudo consultar NASA POWER, ERA5 ni la elevación."}


def test_plot_in_several_parts(power_response):
    request = copy.deepcopy(FIELD_REQUEST)
    parts = [square(-58.0, -33.0, 0.004)["coordinates"], square(-57.994, -33.0, 0.004)["coordinates"]]
    request["plots"] = [{"id": "p1", "geometry": {"type": "MultiPolygon", "coordinates": parts}}]
    assert post("conditions", request).status_code == 200
    saved = client.put("/api/v1/fields", json={"geometry": request["field"], "plots": [{**request["plots"][0], "name": "P1"}]})
    assert saved.status_code == 200, saved.text


def test_rotation_checks_returns_findings_per_plot():
    history = [
        {"plotId": "p1", "status": "known", "entries": [
            {"season": "2023-summer", "crop": "soybean"}, {"season": "2024-summer", "crop": "soybean"}]},
        {"plotId": "p2", "status": "unknown", "entries": []},
    ]
    response = post("rotation-checks", {"history": history})
    assert response.status_code == 200, response.text
    plots = {plot["plotId"]: plot["findings"] for plot in response.json()["plots"]}
    assert [f["rule"] for f in plots["p1"]] == ["monoculture"]
    assert plots["p1"][0]["sources"][0]["url"].startswith("https://")
    assert [f["rule"] for f in plots["p2"]] == ["insufficientHistory"]


@pytest.mark.parametrize(
    ("history", "code"),
    [
        ([{"plotId": "p1", "status": "known", "entries": [{"season": "2024-summer", "crop": "banana"}]}], "unknown_crop"),
        ([{"plotId": "p1", "status": "known", "entries": [
            {"season": "2024-summer", "crop": "corn"}, {"season": "2024-summer", "crop": "soybean"}]}], "duplicate_season"),
        ([{"plotId": "p1", "status": "unknown", "entries": []}] * 2, "invalid_history"),
    ],
)
def test_rotation_checks_rejects_invalid_history(history, code):
    assert_invalid(post("rotation-checks", {"history": history}), code)


CLIMATOLOGY = {
    "header": {"range": "2001-2025"},
    "properties": {"parameter": {
        "T2M": dict(zip(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"],
                        [24.9, 23.9, 21.5, 17.9, 14.0, 11.2, 10.5, 12.2, 14.1, 17.4, 20.4, 23.0])),
        "PRECTOTCORR": dict(zip(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"],
                                [4.1, 5.1, 3.8, 4.7, 3.5, 2.6, 2.1, 3.2, 3.4, 4.5, 3.7, 4.0])),
    }},
}


@pytest.fixture
def climatology(monkeypatch):
    from app.services import climatology as service
    service._fetch.cache_clear()
    monkeypatch.setattr(httpx, "get", lambda *a, **k: httpx.Response(200, json=CLIMATOLOGY, request=httpx.Request("GET", a[0])))
    yield
    service._fetch.cache_clear()


def test_suitability_ranks_crops_per_plot(climatology):
    request = {
        "field": FIELD_REQUEST["field"],
        "plots": FIELD_REQUEST["plots"],
        "history": [
            {"plotId": "p1", "status": "known", "entries": [{"season": "2026-winter", "crop": "wheat"}]},
            {"plotId": "p2", "status": "unknown", "entries": []},
        ],
        "season": "2026-summer",
    }
    response = post("suitability", request)
    assert response.status_code == 200, response.text
    body = response.json()
    p1 = {c["crop"]: c for c in body["plots"][0]["crops"]}
    assert p1["rice"]["fits"] is False
    assert p1["soybean"]["planting"] == "second" and 0 <= p1["soybean"]["score"] <= 100
    p2 = {c["crop"]: c for c in body["plots"][1]["crops"]}
    assert p2["rice"]["fits"] is True  # sin historial no se descarta por fechas
    assert body["sources"] and body["gaps"]


def test_suitability_returns_503_when_power_fails(monkeypatch):
    from app.services import climatology as service
    service._fetch.cache_clear()

    def fail(*args, **kwargs):
        raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr(httpx, "get", fail)
    request = {"field": FIELD_REQUEST["field"], "plots": FIELD_REQUEST["plots"],
               "history": HISTORY, "season": "2026-summer"}
    assert post("suitability", request).status_code == 503


def test_rotation_suggestions_returns_three_year_plans_per_plot(climatology):
    request = {
        "field": FIELD_REQUEST["field"],
        "plots": FIELD_REQUEST["plots"],
        "history": [
            {"plotId": "p1", "status": "known", "entries": [{"season": "2026-winter", "crop": "wheat"}]},
            {"plotId": "p2", "status": "unknown", "entries": []},
        ],
        "startSeason": "2026-summer",
        "priorities": ["water"],
    }
    response = post("rotation-suggestions", request)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["simulated"] is False and body["startSeason"] == "2026-summer"
    for plot in body["plots"]:
        alternatives = plot["alternatives"]
        assert 1 <= len(alternatives) <= 3
        for alt in alternatives:
            assert len(alt["assignments"]) == 6
            assert alt["reason"] and alt["evidence"] and 0 <= alt["score"] <= 100
    # Después del trigo, el verano tiene que ser de segunda
    first = body["plots"][0]["alternatives"][0]["assignments"][0]
    assert first["season"] == "2026-summer" and first["planting"] == "second"

    # Preferencias: cultivos excluidos y uno desconocido
    request["constraints"] = {"excludedCrops": ["soybean"]}
    body = post("rotation-suggestions", request).json()
    assert all(a["crop"] != "soybean" for p in body["plots"] for alt in p["alternatives"] for a in alt["assignments"])
    request["constraints"] = {"excludedCrops": ["banana"]}
    assert post("rotation-suggestions", request).status_code == 422


def test_climatology_prefers_era5_for_temperature_and_power_for_rain(monkeypatch):
    from app.services import climatology as service
    service._fetch.cache_clear()
    monkeypatch.setattr(service, "_power", lambda lon, lat: {"temperature": [10.0] * 12, "rainfall": [100.0] * 12})
    monkeypatch.setattr(service, "_era5", lambda lon, lat: {"temperature": [11.0] * 12, "rainfall": [90.0] * 12})
    both = service.get_climatology(-57.7, -32.7)
    assert both["temperature"][0] == 11.0 and both["rainfall"][0] == 100.0
    service._fetch.cache_clear()
    monkeypatch.setattr(service, "_era5", lambda lon, lat: None)
    backup = service.get_climatology(-57.7, -32.7)
    assert backup["temperature"][0] == 10.0 and backup["sources"]["temperature"] == "NASA POWER (respaldo)"
    service._fetch.cache_clear()


def _response(url, payload, status=200):
    return httpx.Response(status, json=payload, request=httpx.Request("GET", url))


def test_conditions_use_era5_temperature_srtm_backup_and_monthly_series(power_response, monkeypatch):
    fetch = httpx.get

    def fake(url, **kwargs):
        if "archive-api" in url:
            days = ["2025-01-01", "2025-01-02", "2025-02-01"]
            return _response(url, {"daily": {"time": days, "temperature_2m_mean": [20.0, 22.0, 30.0],
                                             "precipitation_sum": [1.0, 1.0, 1.0]}})
        if url.endswith("/elevation"):
            raise httpx.ReadTimeout("timeout")
        if "opentopodata" in url:
            count = len(kwargs["params"]["locations"].split("|"))
            return _response(url, {"results": [{"elevation": e} for e in [100, 118, 100, 100] * (count // 4)]})
        return fetch(url, **kwargs)

    monkeypatch.setattr(httpx, "get", fake)
    body = post("conditions", {**FIELD_REQUEST, "plots": []}).json()
    by_variable = {item["variable"]: item for item in body["indicators"]}
    assert by_variable["temperature"]["source"] == "ERA5 (Open-Meteo)" and by_variable["temperature"]["value"] == 24.0
    assert by_variable["rainfall"]["source"] == "NASA POWER (MERRA-2)"
    assert by_variable["slope"]["source"].startswith("SRTM") and by_variable["slope"]["value"] == 10.0
    assert body["monthly"][0] == {"month": "2025-01", "rainfall": 2.8, "temperature": 21.0}


def test_external_calls_are_retried_once(monkeypatch):
    from app.services import http
    calls = []

    def flaky(url, **kwargs):
        calls.append(url)
        if len(calls) == 1:
            raise httpx.ConnectError("caído")
        return _response(url, {"ok": True})

    monkeypatch.setattr(httpx, "get", flaky)
    assert http.get("https://example.org").json() == {"ok": True} and len(calls) == 2


def test_vegetation_returns_mean_and_monthly_ndvi(monkeypatch):
    def fake(url, **kwargs):
        if url.endswith("/dates"):
            return _response(url, {"dates": [{"modis_date": "A2025001", "calendar_date": "2025-01-01"},
                                             {"modis_date": "A2025017", "calendar_date": "2025-01-17"},
                                             {"modis_date": "A2025033", "calendar_date": "2025-02-02"}]})
        return _response(url, {"subset": [{"calendar_date": "2025-01-01", "data": [6000]},
                                          {"calendar_date": "2025-01-17", "data": [-3000]},
                                          {"calendar_date": "2025-02-02", "data": [4000]}]})

    monkeypatch.setattr(httpx, "get", fake)
    body = post("vegetation", FIELD_REQUEST).json()
    p1 = body["plots"][0]
    assert p1["indicator"]["value"] == 0.5 and p1["indicator"]["unit"] == "NDVI"
    assert p1["indicator"]["coverage"] == pytest.approx(0.67)
    assert p1["monthly"] == [{"month": "2025-01", "ndvi": 0.6}, {"month": "2025-02", "ndvi": 0.4}]


def test_plan_check_explains_each_season_of_a_custom_plan(climatology):
    request = {
        "field": FIELD_REQUEST["field"],
        "plot": FIELD_REQUEST["plots"][0],
        "history": {"plotId": "p1", "status": "known", "entries": [{"season": "2026-winter", "crop": "wheat"}]},
        "plan": [{"season": "2026-summer", "crop": "rice"}, {"season": "2027-winter", "crop": "vetch"},
                 {"season": "2027-summer", "crop": None}],
    }
    response = post("plan-check", request)
    assert response.status_code == 200, response.text
    body = response.json()
    rice, vetch, empty = body["seasons"]
    assert rice["chosen"]["fits"] is False and "octubre" in rice["chosen"]["reasons"][0]
    assert any("Arroz" in risk for risk in body["risks"])
    assert vetch["chosen"]["fits"] is True and vetch["options"]
    assert empty["chosen"] is None and body["empty"] == ["2027-summer"]
    assert body["score"] == vetch["chosen"]["score"]
    bad = {**request, "plan": [{"season": "2026-summer", "crop": "banana"}]}
    assert_invalid(post("plan-check", bad), "unknown_crop")


def test_report_exports_pdf_and_excel_with_the_producer_changes():
    from io import BytesIO

    from openpyxl import load_workbook

    request = {
        "field": FIELD_REQUEST["field"],
        "plots": [{**FIELD_REQUEST["plots"][0], "name": "Norte",
                   "plan": [{"season": "2027-winter", "crop": "wheat"}, {"season": "2027-summer", "crop": "soybean"}]},
                  {**FIELD_REQUEST["plots"][1], "name": "Sur", "plan": []}],
        "history": [{"plotId": "p1", "status": "known", "entries": [{"season": "2026-summer", "crop": "soybean"}]},
                    {"plotId": "p2", "status": "unknown", "entries": []}],
        "startSeason": "2027-winter",
        "place": "Campo de prueba",
    }
    pdf = post("reports?format=pdf", request)
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"] == "application/pdf" and pdf.content.startswith(b"%PDF")
    assert "attachment" in pdf.headers["content-disposition"]

    xlsx = post("reports?format=xlsx", request)
    assert xlsx.status_code == 200, xlsx.text
    book = load_workbook(BytesIO(xlsx.content))
    assert {"Resumen", "Planes", "Comparación", "Detalle por temporada", "Superficie por cultivo",
            "Sitio e historial", "Método y fuentes"} <= set(book.sheetnames)
    # El plan de Norte fue armado por el productor: aparece como propio y se compara con la recomendada
    rows = [[c.value for c in r] for r in book["Comparación"].iter_rows()]
    assert any(r[0] == "Norte" and r[1] == "Plan propio" for r in rows)

    request["constraints"] = {"excludedCrops": ["banana"]}
    assert post("reports?format=pdf", request).status_code == 422
    assert post("reports?format=doc", {**request, "constraints": {}}).status_code == 422
