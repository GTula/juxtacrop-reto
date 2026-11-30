"""Respuestas simuladas. Cada función se reemplaza por su implementación real:
alternativas y comparación (Etapas 6 a 8).
"""

from app.schemas.contract import (
    PlanComparisonRequest,
    RotationSuggestionRequest,
)

SOURCE = "Dato simulado"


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
