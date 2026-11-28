"""Respuestas simuladas. Cada función se reemplaza por su implementación real:
búsqueda (Etapa 3), condiciones (Etapa 5), alternativas y comparación (Etapas 6 a 8).
"""

import unicodedata

from app.schemas.contract import (
    PlanComparisonRequest,
    FieldRequest,
    RotationSuggestionRequest,
)

SOURCE = "Dato simulado"

LOCATIONS = [
    {"name": "Dolores, Soriano", "latitude": -33.53, "longitude": -58.22},
    {"name": "Mercedes, Soriano", "latitude": -33.25, "longitude": -58.03},
    {"name": "Young, Río Negro", "latitude": -32.69, "longitude": -57.63},
    {"name": "Paysandú, Paysandú", "latitude": -32.32, "longitude": -58.08},
]


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c)).strip()


def search_locations(query: str) -> dict:
    wanted = _normalize(query)
    results = [place for place in LOCATIONS if wanted in _normalize(place["name"])]
    return {"simulated": True, "results": results}


def conditions(request: FieldRequest) -> dict:
    # La vegetación se devuelve como faltante para poder probar ese caso en la interfaz
    examples = [
        ("rainfall", 1150, "mm/año"),
        ("temperature", 17.8, "°C"),
        ("soilMoisture", 0.27, "m³/m³"),
        ("slope", 2.4, "%"),
    ]
    period = request.referencePeriod.model_dump(by_alias=True)
    return {
        "simulated": True,
        "indicators": [
            {
                "plotId": plot.id,
                "variable": variable,
                "value": value,
                "unit": unit,
                "source": SOURCE,
                "resolution": "No aplica",
                "period": period,
                "coverage": 1.0,
            }
            for plot in request.plots
            for variable, value, unit in examples
        ],
        "missing": [
            {"plotId": plot.id, "variable": "vegetation", "reason": "Fuente sin cobertura (ejemplo)"}
            for plot in request.plots
        ],
    }


def compare_plans(request: PlanComparisonRequest) -> dict:
    first, second = request.plans
    evaluations = []
    scores: dict = {}
    for plan, base in ((first, 60.0), (second, 68.0)):
        assigned = {item.plotId for item in plan.assignments}
        plots = []
        for plot in request.plots:
            score = base if plot.id in assigned else None
            scores[plan.id, plot.id] = score
            plots.append(
                {
                    "plotId": plot.id,
                    "score": score,
                    "reason": None if score is not None else "La parcela no tiene cultivos asignados",
                    "warnings": [],
                }
            )
        evaluations.append({"planId": plan.id, "plots": plots})

    differences = []
    for plot in request.plots:
        a, b = scores[first.id, plot.id], scores[second.id, plot.id]
        comparable = a is not None and b is not None
        differences.append(
            {
                "plotId": plot.id,
                "scoreDelta": b - a if comparable else None,
                "factors": ["Diferencia de ejemplo"] if comparable else ["Falta un plan para esta parcela"],
            }
        )
    return {
        "simulated": True,
        "scenario": request.scenario,
        "evaluations": evaluations,
        "differences": differences,
    }


def suggest_rotations(request: RotationSuggestionRequest) -> dict:
    options = [
        ("alt-1", "Trigo y soja", "wheat", "soybean"),
        ("alt-2", "Vicia y maíz", "vetch", "corn"),
        ("alt-3", "Cebada y sorgo", "barley", "sorghum"),
    ]
    return {
        "simulated": True,
        "alternatives": [
            {
                "id": option_id,
                "name": name,
                "assignments": [
                    {"plotId": plot.id, "season": season, "crop": crop}
                    for plot in request.plots
                    for season, crop in (("2027-winter", winter), ("2027-summer", summer))
                ],
                "reason": "Alternativa de ejemplo",
                "evidence": [{"statement": "Evidencia de ejemplo", "value": "—", "source": SOURCE}],
                "benefits": ["Beneficio de ejemplo"],
                "risks": ["Riesgo de ejemplo"],
                "gaps": ["Todavía no se analizan datos reales"],
            }
            for option_id, name, winter, summer in options
        ],
    }
