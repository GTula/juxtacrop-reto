"""Informe en Excel: una hoja por tema, con colores de la app y filtros."""

from io import BytesIO

from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.domain.informe import CROP_COLORS

GREEN, INK, MUTED, LINE = "2F5D3A", "183222", "6B7A6B", "DDE5D8"
HEAD = PatternFill("solid", fgColor=GREEN)
SOFT = PatternFill("solid", fgColor="EEF4EA")
THIN = Border(bottom=Side(style="thin", color=LINE))
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _fill(hex_color: str) -> PatternFill:
    return PatternFill("solid", fgColor=hex_color)


def _title(ws, text: str, subtitle: str = "") -> int:
    ws["A1"] = text
    ws["A1"].font = Font(size=16, bold=True, color=GREEN)
    if subtitle:
        ws["A2"] = subtitle
        ws["A2"].font = Font(size=10, color=MUTED)
    return 4


def _header(ws, row: int, values: list[str]) -> None:
    for col, value in enumerate(values, start=1):
        cell = ws.cell(row=row, column=col, value=value)
        cell.fill, cell.font, cell.alignment = HEAD, Font(bold=True, color="FFFFFF"), CENTER
    ws.row_dimensions[row].height = 30


def _rows(ws, row: int, rows: list[list], wrap: bool = False) -> int:
    for values in rows:
        for col, value in enumerate(values, start=1):
            cell = ws.cell(row=row, column=col, value=value)
            cell.border = THIN
            if wrap:
                cell.alignment = WRAP
        row += 1
    return row


def _widths(ws, widths: list[int]) -> None:
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _scores(ws, ref: str) -> None:
    """Semáforo de puntajes: rojo (0) → amarillo (50) → verde (100)."""
    ws.conditional_formatting.add(ref, ColorScaleRule(
        start_type="num", start_value=0, start_color="F4B6A8",
        mid_type="num", mid_value=55, mid_color="FBE7A1",
        end_type="num", end_value=100, end_color="B9DDA6"))


def _crop_cell(cell, crop: str | None) -> None:
    if crop:
        cell.fill = _fill(CROP_COLORS.get(crop, "9AA89A"))
        cell.font = Font(bold=True, color="FFFFFF")
    cell.alignment = CENTER


def build_xlsx(report: dict) -> bytes:
    wb = Workbook()
    seasons = [s["label"] for s in report["seasons"]]

    # 1. Resumen
    ws = wb.active
    ws.title = "Resumen"
    row = _title(ws, "JuxtaCrop · Plan de rotación del campo", f"{report['place']} · generado el {report['generatedAt']}")
    prefs = report["preferences"]
    info = [
        ["Superficie del campo", f"{report['fieldAreaHa']} ha"],
        ["Parcelas", f"{len(report['plots'])} ({report['plotsAreaHa']} ha)"],
        ["Temporadas planificadas", f"{seasons[0]} a {seasons[-1]}"],
        ["Riego", "Sí" if prefs["irrigation"] else "No"],
        ["Cultivos excluidos", ", ".join(prefs["excluded"]) or "Ninguno"],
        ["Parcelas con cambios del productor", report["edited"]],
        ["Clima", report["climateSource"]],
    ]
    for label, value in info:
        ws.cell(row=row, column=1, value=label).font = Font(bold=True, color=INK)
        ws.cell(row=row, column=2, value=value)
        row += 1
    row += 1
    ws.cell(row=row, column=1, value="Puntaje del campo (promedio ponderado por superficie)").font = Font(bold=True, size=12, color=GREEN)
    row += 1
    _header(ws, row, ["Escenario", "Puntaje"])
    start = row + 1
    row = _rows(ws, start, [["Año seco", report["field"]["dry"]], ["Año normal", report["field"]["normal"]],
                            ["Año húmedo", report["field"]["wet"]]])
    _scores(ws, f"B{start}:B{row - 1}")
    row += 1
    ws.cell(row=row, column=1, value="Parcelas").font = Font(bold=True, size=12, color=GREEN)
    row += 1
    _header(ws, row, ["Parcela", "Superficie (ha)", "Plan", "¿Cambiado por el productor?",
                      "Año seco", "Año normal", "Año húmedo", "vs. recomendada (normal)"])
    start = row + 1
    rows = []
    for p in report["plots"]:
        cur, comp = p["current"], p["comparison"]
        rows.append([p["name"], p["areaHa"], cur["source"], "Sí" if cur["edited"] else "No",
                     (cur["scenarios"] or {}).get("dry"), cur["score"], (cur["scenarios"] or {}).get("wet"),
                     comp["delta"]["normal"] if comp else 0])
    row = _rows(ws, start, rows)
    _scores(ws, f"E{start}:G{row - 1}")
    _widths(ws, [34, 16, 16, 18, 11, 11, 11, 16])

    # 2. Planes (grilla parcela × temporada)
    ws = wb.create_sheet("Planes")
    row = _title(ws, "Plan actual de cada parcela", "Cultivo elegido en cada temporada (colores como en la app)")
    _header(ws, row, ["Parcela", "Plan"] + seasons + ["Puntaje"])
    for p in report["plots"]:
        row += 1
        ws.cell(row=row, column=1, value=p["name"]).font = Font(bold=True)
        ws.cell(row=row, column=2, value=p["current"]["source"])
        for i, s in enumerate(p["current"]["seasons"]):
            cell = ws.cell(row=row, column=3 + i, value=s["name"])
            _crop_cell(cell, s["crop"])
        ws.cell(row=row, column=3 + len(seasons), value=p["current"]["score"]).alignment = CENTER
        ws.row_dimensions[row].height = 28
    _scores(ws, f"{get_column_letter(3 + len(seasons))}5:{get_column_letter(3 + len(seasons))}{row}")
    _widths(ws, [22, 16] + [16] * len(seasons) + [10])
    ws.freeze_panes = "C5"

    # 3. Comparación (plan actual frente a cada alternativa)
    ws = wb.create_sheet("Comparación")
    row = _title(ws, "Comparación de planes por parcela",
                 "Plan actual frente a las alternativas generadas; diferencias contra la recomendada")
    _header(ws, row, ["Parcela", "Plan", "Es el actual", "Año seco", "Año normal", "Año húmedo"] + seasons
            + ["Beneficios", "Riesgos"])
    start = row + 1
    rows = []
    for p in report["plots"]:
        cur = p["current"]
        if cur["edited"]:
            rows.append([p["name"], "Plan propio", "Sí", (cur["scenarios"] or {}).get("dry"), cur["score"],
                         (cur["scenarios"] or {}).get("wet")] + [s["name"] for s in cur["seasons"]]
                        + ["; ".join(cur["benefits"]), "; ".join(cur["risks"])])
        for a in p["alternatives"]:
            rows.append([p["name"], a["label"], "Sí" if a["label"] == cur["source"] else "",
                         (a["scenarios"] or {}).get("dry"), a["score"], (a["scenarios"] or {}).get("wet")]
                        + a["names"] + ["; ".join(a["benefits"]), "; ".join(a["risks"])])
    row = _rows(ws, start, rows, wrap=True)
    _scores(ws, f"D{start}:F{row - 1}")
    for r in range(start, row):
        if ws.cell(row=r, column=3).value == "Sí":
            for c in range(1, 7):
                ws.cell(row=r, column=c).fill = SOFT
    row += 1
    ws.cell(row=row, column=1, value="Cambios respecto de la recomendada").font = Font(bold=True, size=12, color=GREEN)
    row += 1
    _header(ws, row, ["Parcela", "Temporada", "Recomendada", "Elegido", "Δ año seco", "Δ año normal",
                      "Δ año húmedo", "Riesgos nuevos", "Beneficios perdidos"])
    rows = []
    for p in report["plots"]:
        comp = p["comparison"]
        if not comp:
            rows.append([p["name"], "—", "Sin cambios", "", 0, 0, 0, "", ""])
            continue
        d = comp["delta"]
        for i, ch in enumerate(comp["changes"] or [{"season": "—", "from": "", "to": "Elegida otra alternativa"}]):
            first = i == 0
            rows.append([p["name"], ch["season"], ch["from"], ch["to"],
                         d["dry"] if first else None, d["normal"] if first else None, d["wet"] if first else None,
                         "; ".join(comp["newRisks"]) if first else "", "; ".join(comp["lostBenefits"]) if first else ""])
    _rows(ws, row + 1, rows, wrap=True)
    _widths(ws, [20, 16, 12, 10, 10, 10] + [14] * len(seasons) + [40, 40])
    ws.freeze_panes = "C5"

    # 4. Detalle por temporada
    ws = wb.create_sheet("Detalle por temporada")
    row = _title(ws, "Detalle del plan actual, temporada por temporada",
                 "Puntaje, escenarios de lluvia y el porqué de cada elección")
    _header(ws, row, ["Parcela", "Temporada", "Cultivo", "Siembra", "Puntaje (normal)", "Año seco", "Año húmedo",
                      "Lluvia seco (mm)", "Lluvia normal (mm)", "Lluvia húmedo (mm)", "Clima", "Suelo", "Rotación",
                      "Mejor alternativa", "Puntaje mejor alternativa", "Rotación: avisos", "Por qué"])
    start = row + 1
    rows = []
    for p in report["plots"]:
        for s in p["current"]["seasons"]:
            rows.append([p["name"], s["label"], s["name"], s.get("planting"), s.get("score"), s.get("dry"), s.get("wet"),
                         s.get("rainDry"), s.get("rainNormal"), s.get("rainWet"), s.get("climate"), s.get("soil"),
                         s.get("rotation"), s["best"] or "Lo elegido es lo mejor", s["bestScore"], "; ".join(s["findings"]), " ".join(s["reasons"])])
    row = _rows(ws, start, rows, wrap=True)
    for ref in (f"E{start}:G{row - 1}", f"K{start}:M{row - 1}", f"O{start}:O{row - 1}"):
        _scores(ws, ref)
    for r in range(start, row):
        crop = next((s["crop"] for p in report["plots"] for s in p["current"]["seasons"]
                     if p["name"] == ws.cell(row=r, column=1).value and s["label"] == ws.cell(row=r, column=2).value), None)
        if crop:
            ws.cell(row=r, column=3).fill = _fill(CROP_COLORS.get(crop, "9AA89A"))
            ws.cell(row=r, column=3).font = Font(bold=True, color="FFFFFF")
    _widths(ws, [18, 16, 16, 16, 10, 9, 9, 10, 10, 10, 8, 8, 9, 16, 10, 38, 70])
    ws.freeze_panes = "D5"
    ws.auto_filter.ref = f"A4:Q{row - 1}"

    # 5. Superficie por cultivo
    ws = wb.create_sheet("Superficie por cultivo")
    row = _title(ws, "Hectáreas de cada cultivo por temporada", "Según el plan actual de todas las parcelas")
    _header(ws, row, ["Temporada", "Cultivo", "Hectáreas", "% de las parcelas"])
    rows = [[ca["label"], c["name"], c["ha"], round(100 * c["ha"] / report["plotsAreaHa"], 1) if report["plotsAreaHa"] else None]
            for ca in report["cropArea"] for c in ca["crops"]]
    _rows(ws, row + 1, rows)
    _widths(ws, [18, 20, 12, 16])

    # 6. Sitio e historial
    ws = wb.create_sheet("Sitio e historial")
    row = _title(ws, "Datos de cada parcela", "Suelo (SoilGrids), CONEAT (MGAP), pendiente (Copernicus) e historial cargado")
    _header(ws, row, ["Parcela", "Superficie (ha)", "Pendiente (%)", "Textura", "pH", "Arcilla (%)",
                      "Carbono orgánico (g/kg)", "Índice CONEAT", "Grupo CONEAT", "Historial", "Notas"])
    rows = [[p["name"], p["areaHa"], p["site"]["slope"], p["site"]["texture"], p["site"]["ph"], p["site"]["clay"],
             p["site"]["organicCarbon"], p["site"]["coneat"], p["site"]["coneatGroup"],
             "; ".join(f"{h['season']}: {h['crop']}" for h in p["history"]) or "Sin historial",
             " ".join(p["site"]["notes"])] for p in report["plots"]]
    _rows(ws, row + 1, rows, wrap=True)
    _widths(ws, [20, 12, 12, 12, 8, 10, 14, 12, 14, 50, 60])

    # 7. Método y fuentes
    ws = wb.create_sheet("Método y fuentes")
    row = _title(ws, "Cómo se calcula", "Método, fuentes y limitaciones")
    for heading, items in (("Método", report["method"]), ("Limitaciones", report["limitations"])):
        ws.cell(row=row, column=1, value=heading).font = Font(bold=True, size=12, color=GREEN)
        row += 1
        for text in items:
            ws.cell(row=row, column=1, value=f"• {text}").alignment = WRAP
            ws.row_dimensions[row].height = 45
            row += 1
        row += 1
    ws.cell(row=row, column=1, value="Fuentes").font = Font(bold=True, size=12, color=GREEN)
    row += 1
    for src in report["sources"]:
        cell = ws.cell(row=row, column=1, value=src["name"])
        if src.get("url"):
            cell.hyperlink, cell.font = src["url"], Font(color="1F5FAA", underline="single")
        row += 1
    _widths(ws, [120])

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
