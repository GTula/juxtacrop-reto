"""Respuestas simuladas. Cada función se reemplaza por su implementación real:
comparación de planes (Etapa 8).
"""

from app.schemas.contract import (
    PlanComparisonRequest,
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
