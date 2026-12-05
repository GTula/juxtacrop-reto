"""Contenido del informe exportable (PDF y Excel): planes de todas las parcelas, sus alternativas,
la comparación con la recomendada (incluidos los cambios del productor) y los escenarios de lluvia.

Arma un único diccionario con todo lo calculado; app/services/export/ solo le da formato.
"""

from datetime import datetime, timedelta, timezone
from math import cos, radians
from shapely.affinity import scale
from shapely.geometry import shape

from app.domain import aptitud, generador
from app.domain.rotacion.rules import season_label

ALT_LABELS = ["Recomendada", "Opción 2", "Opción 3"]
SCENARIO_NAMES = {"dry": "Año seco", "normal": "Año normal", "wet": "Año húmedo"}

# Mismos colores que la app (frontend/src/utils/crops.js)
CROP_COLORS = {
    "soybean": "8DB255", "corn": "E8B93C", "sorghum": "C2703D", "sunflower": "F2C230", "rice": "7FC4C9",
    "wheat": "D9A75B", "barley": "C9B26B", "oats": "A9C27A", "canola": "E6D43A", "pea": "6FAE5C",
    "ryegrass": "5E9E62", "vetch": "7E79B8", "redclover": "C46A8A", "alfalfa": "8E6FB5",
}


def area_ha(geometry: dict) -> float:
    """Superficie aproximada (proyección equirectangular local; error menor al 1 % en un campo)."""
    polygon = shape(geometry)
    kx, ky = 111_320 * cos(radians(polygon.centroid.y)), 110_540
    return scale(polygon, xfact=kx, yfact=ky, origin=(0, 0)).area / 10_000


def name(crop: str | None) -> str:
    return aptitud._name(crop) if crop else "—"


def label(season: str) -> str:
    return season_label(season).capitalize()


def build(*, place: str | None, field: dict, plots: list[dict], history: dict[str, list[tuple[str, str]]],
          sites: list[dict], climate: dict, start: str, seasons: list[str], irrigation: bool,
          excluded: list[str]) -> dict:
    """`plots`: [{id, name, geometry, plan: {temporada: cultivo | None}}] con el plan actual de cada parcela."""
    out_plots = [_plot(p, history.get(p["id"], []), site, climate, start, seasons, irrigation, excluded)
                 for p, site in zip(plots, sites)]
    total = sum(p["areaHa"] for p in out_plots)

    def weighted(key):
        rows = [(p["current"]["scenarios"] or {}).get(key) if key != "normal" else p["current"]["score"]
                for p in out_plots]
        pairs = [(v, p["areaHa"]) for v, p in zip(rows, out_plots) if v is not None]
        return round(sum(v * a for v, a in pairs) / sum(a for _, a in pairs)) if pairs else None

    crop_area = []
    for season in seasons:
        by_crop: dict[str, float] = {}
        for p in out_plots:
            crop = next((s["crop"] for s in p["current"]["seasons"] if s["season"] == season), None)
            if crop:
                by_crop[crop] = by_crop.get(crop, 0) + p["areaHa"]
        crop_area.append({"season": season, "label": label(season),
                          "crops": sorted(({"crop": c, "name": name(c), "ha": round(v, 1)}
                                           for c, v in by_crop.items()), key=lambda x: -x["ha"])})

    return {
        # Hora de Uruguay (UTC−3, sin horario de verano desde 2015)
        "generatedAt": datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y %H:%M"),
        "place": place or "Sin ubicación",
        "fieldAreaHa": round(area_ha(field), 1),
        "plotsAreaHa": round(total, 1),
        "seasons": [{"id": s, "label": label(s)} for s in seasons],
        "preferences": {
            "irrigation": irrigation,
            "excluded": [name(c) for c in excluded],
        },
        "climateSource": climate.get("period", ""),
        "field": {k: weighted(k) for k in aptitud.SCENARIOS},
        "edited": sum(p["current"]["edited"] for p in out_plots),
        "plots": out_plots,
        "cropArea": crop_area,
        "sources": list(aptitud.load_config()["sources"].values()),
        "method": [
            "Puntaje de 0 a 100 por temporada: 70 % ambiente (lo más limitante entre clima y suelo, método "
            "EcoCrop de la FAO) y 30 % rotación (reglas con fuentes uruguayas: INIA, Facultad de Agronomía, MGAP).",
            "Clima: lluvia de NASA POWER y temperatura de ERA5, 2001–2025. Suelo: SoilGrids (ISRIC); "
            "índice CONEAT del MGAP. Pendiente: modelo de elevación Copernicus.",
            "Escenarios: los 25 años se ordenan por la lluvia del ciclo de cada cultivo y se dividen en tres "
            "tercios (seco, normal y húmedo), como en los pronósticos estacionales de la OMM e INUMET. "
            "Cada escenario usa un año típico (la mediana) de su tercio. El puntaje principal es el del año normal.",
            "Las alternativas salen de un generador que prueba combinaciones respetando el calendario de "
            "siembra y cosecha de INIA, y elige las mejores que difieren entre sí.",
        ],
        "limitations": [
            "La pendiente se informa pero no entra en el puntaje (para eso hace falta estimar la erosión "
            "con USLE/RUSLE, como en los planes de uso del MGAP).",
            "El drenaje del suelo no se mide: el exceso de lluvia casi no baja el puntaje en año húmedo.",
            "Los escenarios cambian solo la lluvia, y cada temporada se evalúa por separado "
            "(no modela años secos seguidos).",
            "No considera precios, rendimientos ni costos.",
            "Pesos y umbrales provisorios hasta la revisión con un agrónomo. Es una orientación: "
            "las decisiones deben revisarse con un profesional.",
        ],
    }


def _plot(plot, history, site, climate, start, seasons, irrigation, excluded) -> dict:
    soil = site["soil"]
    alternatives = generador.generate(history, climate, soil, irrigation, start, excluded)
    plan = [(s, plot["plan"].get(s)) for s in seasons]
    check = generador.evaluate_plan(history, plan, climate, soil, irrigation)

    crops = [c for _, c in plan]
    alts = []
    for i, alt in enumerate(alternatives):
        by_season = {a["season"]: a for a in alt["assignments"]}
        alts.append({
            "id": alt["id"], "label": ALT_LABELS[i] if i < len(ALT_LABELS) else alt["id"],
            "name": alt["name"], "score": alt["score"], "scenarios": alt["scenarios"],
            "crops": [by_season.get(s, {}).get("crop") for s in seasons],
            "names": [name(by_season.get(s, {}).get("crop")) for s in seasons],
            "benefits": alt["benefits"], "risks": alt["risks"], "reason": alt["reason"],
        })
    same = next((a for a in alts if a["crops"] == crops), None)
    edited = same is None

    current_seasons = []
    for s in check["seasons"]:
        chosen = s["chosen"]
        # La mejor alternativa al cultivo elegido (entre los que el productor acepta)
        best = next((o for o in s["options"] if o["fits"] and o["crop"] not in excluded
                     and (not chosen or o["crop"] != chosen["crop"])), None)
        if best and chosen and chosen["fits"] and (chosen["score"] or 0) >= (best["score"] or 0):
            best = None  # lo elegido ya es lo mejor
        row = {"season": s["season"], "label": label(s["season"]), "crop": chosen["crop"] if chosen else None,
               "name": name(chosen["crop"]) if chosen else "Sin elegir", "fits": bool(chosen and chosen["fits"]),
               "best": name(best["crop"]) if best else None, "bestScore": best["score"] if best else None}
        if chosen and chosen["fits"]:
            sc = chosen.get("scenarios") or {}
            row.update({
                "planting": generador.PLANTING_NAMES.get(chosen["planting"], chosen["planting"]),
                "score": chosen["score"],
                "dry": sc.get("dry", {}).get("score"), "wet": sc.get("wet", {}).get("score"),
                "rainDry": sc.get("dry", {}).get("rainfall"), "rainNormal": sc.get("normal", {}).get("rainfall"),
                "rainWet": sc.get("wet", {}).get("rainfall"),
                "climate": chosen["climate"]["score"], "soil": chosen["soil"]["score"] if chosen["soil"] else None,
                "rotation": chosen["rotation"]["score"],
                "findings": [f["title"] for f in chosen["rotation"]["findings"]],
                "reasons": chosen["climate"]["reasons"] + (chosen["soil"]["reasons"] if chosen["soil"] else []),
            })
        elif chosen:
            row.update({"planting": "—", "score": 0, "reasons": chosen["reasons"], "findings": []})
        else:
            row.update({"planting": "—", "score": None, "reasons": [], "findings": []})
        current_seasons.append(row)

    current = {
        "source": same["label"] if same else "Plan propio",
        "edited": edited,
        "score": check["score"], "scenarios": check["scenarios"], "light": check["light"],
        "benefits": check["benefits"], "risks": check["risks"], "empty": [label(s) for s in check["empty"]],
        "seasons": current_seasons,
    }

    comparison = None
    base = alts[0] if alts else None
    if base and current["source"] != base["label"]:
        changes = [{"season": label(s), "from": name(b), "to": name(c)}
                   for s, b, c in zip(seasons, base["crops"], crops) if b != c]

        def delta(key):
            mine = current["score"] if key == "normal" else (current["scenarios"] or {}).get(key)
            theirs = base["score"] if key == "normal" else (base["scenarios"] or {}).get(key)
            return None if mine is None or theirs is None else mine - theirs

        comparison = {
            "against": base["label"], "changes": changes,
            "delta": {k: delta(k) for k in aptitud.SCENARIOS},
            "newRisks": [r for r in current["risks"] if r not in base["risks"]],
            "lostBenefits": [b for b in base["benefits"] if b not in current["benefits"]],
        }

    coneat = site.get("coneat") or {}
    return {
        "id": plot["id"], "name": plot.get("name") or plot["id"], "areaHa": round(area_ha(plot["geometry"]), 1),
        "site": {
            "slope": site.get("slope"),
            "texture": aptitud.TEXTURE_NAMES.get(soil["texture"]) if soil else None,
            "ph": soil["ph"] if soil else None,
            "clay": soil["clay"] if soil else None,
            "organicCarbon": soil.get("organicCarbon") if soil else None,
            "coneat": coneat.get("index"), "coneatGroup": coneat.get("group"),
            "notes": site.get("notes", []),
        },
        "history": [{"season": label(s), "crop": name(c)} for s, c in history],
        "alternatives": alts,
        "current": current,
        "comparison": comparison,
    }
