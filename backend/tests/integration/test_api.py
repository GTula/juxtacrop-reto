import copy

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.errors import DependencyUnavailable
from app.main import app
from app.services import mocks

client = TestClient(app)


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


def test_conditions():
    response = post("conditions", FIELD_REQUEST)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["simulated"] is True
    reported = {(i["plotId"], i["variable"]) for i in body["indicators"] + body["missing"]}
    assert len(reported) == 10  # 5 variables por 2 parcelas, con dato o con motivo
    assert body["indicators"][0]["period"] == FIELD_REQUEST["referencePeriod"]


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


def test_rotation_suggestions():
    request = {**FIELD_REQUEST, "history": HISTORY, "priorities": ["water"]}
    response = post("rotation-suggestions", request)
    assert response.status_code == 200, response.text
    alternatives = response.json()["alternatives"]
    assert len({tuple(a["crop"] for a in alt["assignments"]) for alt in alternatives}) >= 3


def test_dependency_failure_returns_503(monkeypatch):
    def fail(_):
        raise DependencyUnavailable("source_unavailable", "Fuente caída")

    monkeypatch.setattr(mocks, "conditions", fail)
    response = post("conditions", FIELD_REQUEST)
    assert response.status_code == 503
    assert response.json() == {"code": "source_unavailable", "detail": "Fuente caída"}


def test_plot_in_several_parts():
    request = copy.deepcopy(FIELD_REQUEST)
    parts = [square(-58.0, -33.0, 0.004)["coordinates"], square(-57.994, -33.0, 0.004)["coordinates"]]
    request["plots"] = [{"id": "p1", "geometry": {"type": "MultiPolygon", "coordinates": parts}}]
    assert post("conditions", request).status_code == 200
    saved = client.put("/api/v1/fields", json={"geometry": request["field"], "plots": [{**request["plots"][0], "name": "P1"}]})
    assert saved.status_code == 200, saved.text
