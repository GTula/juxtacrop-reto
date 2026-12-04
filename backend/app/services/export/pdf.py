"""Informe en PDF (reportlab): resumen del campo, una sección por parcela y método."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (CondPageBreak, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

from app.domain import aptitud
from app.domain.informe import CROP_COLORS

GREEN = colors.HexColor("#2F5D3A")
DARK = colors.HexColor("#1D3A26")
INK = colors.HexColor("#183222")
MUTED = colors.HexColor("#6B7A6B")
LINE = colors.HexColor("#DDE5D8")
SOFT = colors.HexColor("#EEF4EA")
PAPER = colors.HexColor("#FBFCF8")
GOOD, MID, BAD = colors.HexColor("#B9DDA6"), colors.HexColor("#FBE7A1"), colors.HexColor("#F4B6A8")

BASE = ParagraphStyle("base", fontName="Helvetica", fontSize=9, leading=12, textColor=INK)
SMALL = ParagraphStyle("small", parent=BASE, fontSize=7.5, leading=9.5, textColor=MUTED)
CELL = ParagraphStyle("cell", parent=BASE, fontSize=7.5, leading=9)
CELL_C = ParagraphStyle("cellc", parent=CELL, alignment=TA_CENTER)
CROP = ParagraphStyle("crop", parent=CELL_C, fontName="Helvetica-Bold", textColor=colors.white)
H1 = ParagraphStyle("h1", parent=BASE, fontName="Helvetica-Bold", fontSize=18, leading=22, textColor=GREEN, spaceAfter=4)
H2 = ParagraphStyle("h2", parent=BASE, fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=GREEN,
                    spaceBefore=10, spaceAfter=5)
H3 = ParagraphStyle("h3", parent=BASE, fontName="Helvetica-Bold", fontSize=9.5, leading=12, spaceBefore=6, spaceAfter=3)

# Helvetica (WinAnsi) no tiene algunos símbolos
_SAFE = str.maketrans({"→": "›", "Δ": "Dif.", "≥": ">=", "≤": "<=", "—": "–"})


def P(text, style=BASE) -> Paragraph:
    return Paragraph(escape(str(text if text is not None else "–")).translate(_SAFE), style)


def _score_color(value):
    if value is None:
        return colors.white
    lights = aptitud.load_config()["lights"]
    return GOOD if value >= lights["green"] else MID if value >= lights["yellow"] else BAD


def _fmt(value, suffix=""):
    return "–" if value is None else f"{value}{suffix}"


def _join(items):
    """Une frases sin puntos dobles."""
    return "; ".join(i.rstrip(". ") for i in items)


def _signed(value):
    return "–" if value is None else f"{value:+d}"


def _table(data, widths, header=True, extra=()):
    table = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
             ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), GREEN), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    table.setStyle(TableStyle(style + list(extra)))
    return table


def _head(cells):
    return [P(c, ParagraphStyle("hd", parent=CELL_C, fontName="Helvetica-Bold", textColor=colors.white)) for c in cells]


def _kpis(items, width):
    """Fila de indicadores: [(título, valor, color de fondo)]; los valores con texto van más chicos."""
    def value_style(v):
        big = len(str(v)) <= 8
        return ParagraphStyle("kv", parent=BASE, fontName="Helvetica-Bold", fontSize=15 if big else 10.5,
                              leading=18 if big else 13, alignment=TA_CENTER)
    cells = [[P(t, ParagraphStyle("kt", parent=SMALL, alignment=TA_CENTER)) for t, _, _ in items],
             [P(v, value_style(v)) for _, v, _ in items]]
    table = Table(cells, colWidths=[width / len(items)] * len(items))
    style = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 5),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]
    for i, (_, _, bg) in enumerate(items):
        style += [("BACKGROUND", (i, 0), (i, -1), bg), ("BOX", (i, 0), (i, -1), 2, colors.white)]
    table.setStyle(TableStyle(style))
    return table


def _crop_row(crops, names):
    cells = [P(n, CROP if c else CELL_C) for c, n in zip(crops, names)]
    style = [("BACKGROUND", (i + 1, 0), (i + 1, 0), colors.HexColor("#" + CROP_COLORS.get(c, "9AA89A")))
             for i, c in enumerate(crops) if c]
    return cells, style


def _area_chart(report, width):
    """Barras apiladas: hectáreas de cada cultivo por temporada."""
    crops = []
    for season in report["cropArea"]:
        for c in season["crops"]:
            if c["crop"] not in crops:
                crops.append(c["crop"])
    if not crops:
        return None
    height = 150
    drawing = Drawing(width, height + 40)
    chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 30, 40, width - 150, height - 20
    chart.data = [[next((c["ha"] for c in s["crops"] if c["crop"] == crop), 0) for s in report["cropArea"]]
                  for crop in crops]
    chart.categoryAxis.categoryNames = [s["label"].replace("Invierno", "Inv.").replace("Verano", "Ver.")
                                        for s in report["cropArea"]]
    chart.categoryAxis.style = "stacked"
    chart.categoryAxis.labels.fontSize = 7
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.valueAxis.valueMin = 0
    chart.valueAxis.labels.fontSize = 7
    chart.valueAxis.strokeColor = chart.categoryAxis.strokeColor = LINE
    chart.valueAxis.gridStrokeColor = LINE
    chart.valueAxis.visibleGrid = True
    chart.barWidth = 18
    chart.groupSpacing = 14
    for i, crop in enumerate(crops):
        chart.bars[i].fillColor = colors.HexColor("#" + CROP_COLORS.get(crop, "9AA89A"))
        chart.bars[i].strokeColor = colors.white
    drawing.add(chart)
    drawing.add(String(30, height + 28, "Hectáreas por cultivo en cada temporada", fontName="Helvetica-Bold",
                       fontSize=8, fillColor=INK))
    names = {c["crop"]: c["name"] for s in report["cropArea"] for c in s["crops"]}
    for i, crop in enumerate(crops):
        y = height + 5 - i * 13
        drawing.add(Rect(width - 110, y, 8, 8, fillColor=colors.HexColor("#" + CROP_COLORS.get(crop, "9AA89A")),
                         strokeColor=None))
        drawing.add(String(width - 98, y + 1, names[crop].translate(_SAFE)[:22], fontName="Helvetica", fontSize=7,
                           fillColor=INK))
    return drawing


def build_pdf(report: dict) -> bytes:
    buffer = BytesIO()
    margin = 15 * mm
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=margin, rightMargin=margin, topMargin=18 * mm,
                            bottomMargin=16 * mm, title="Plan de rotación – JuxtaCrop", author="JuxtaCrop")
    width = A4[0] - 2 * margin
    seasons = [s["label"] for s in report["seasons"]]
    short = [s.replace("Invierno ", "Inv. ").replace("Verano ", "Ver. ") for s in seasons]

    def decorate(canvas, document):
        canvas.saveState()
        canvas.setFillColor(PAPER)
        canvas.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
        canvas.setFillColor(GREEN)
        canvas.rect(0, A4[1] - 8 * mm, A4[0], 8 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(margin, A4[1] - 5.5 * mm, "juxtacrop")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(A4[0] - margin, A4[1] - 5.5 * mm,
                               f"Plan de rotación · {report['place']}".translate(_SAFE))
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(margin, 9 * mm, f"Generado el {report['generatedAt']} · Orientación basada en datos públicos; "
                                          "revisar con un agrónomo.")
        canvas.drawRightString(A4[0] - margin, 9 * mm, f"Página {document.page}")
        canvas.restoreState()

    story = []
    # ---------- Portada y resumen ----------
    story += [P("Plan de rotación del campo", H1),
              P(f"{report['place']} · {report['fieldAreaHa']} ha · {len(report['plots'])} parcelas · "
                f"{seasons[0]} a {seasons[-1]}", ParagraphStyle("sub", parent=BASE, textColor=MUTED, fontSize=10)),
              Spacer(1, 8)]
    field = report["field"]
    story.append(_kpis([
        ("Año seco", _fmt(field["dry"]), _score_color(field["dry"])),
        ("Año normal", _fmt(field["normal"]), _score_color(field["normal"])),
        ("Año húmedo", _fmt(field["wet"]), _score_color(field["wet"])),
        ("Parcelas cambiadas por el productor", f"{report['edited']} de {len(report['plots'])}", SOFT),
    ], width))
    prefs = report["preferences"]
    story += [Spacer(1, 4), P("Puntaje del campo de 0 a 100, promedio de las parcelas ponderado por superficie. "
                              f"Riego: {'sí' if prefs['irrigation'] else 'no'}. Cultivos excluidos: "
                              f"{', '.join(prefs['excluded']) or 'ninguno'}.", SMALL)]

    story.append(P("El campo, temporada por temporada", H2))
    data = [_head(["Parcela"] + short + ["Puntaje"])]
    extra = []
    for r, p in enumerate(report["plots"], start=1):
        crops = [s["crop"] for s in p["current"]["seasons"]]
        cells, style = _crop_row(crops, [s["name"] for s in p["current"]["seasons"]])
        data.append([P(p["name"], ParagraphStyle("bold", parent=CELL, fontName="Helvetica-Bold"))] + cells
                    + [P(_fmt(p["current"]["score"]), CELL_C)])
        extra += [(cmd, (c, r), (c2, r), color) for cmd, (c, _), (c2, _), color in style]
        extra.append(("BACKGROUND", (len(seasons) + 1, r), (len(seasons) + 1, r), _score_color(p["current"]["score"])))
    col = (width - 30 * mm - 16 * mm) / len(seasons)
    story.append(_table(data, [30 * mm] + [col] * len(seasons) + [16 * mm],
                        extra=extra + [("LINEBELOW", (1, 1), (-2, -1), 2, PAPER), ("LINEAFTER", (1, 1), (-2, -1), 2, PAPER)]))

    chart = _area_chart(report, width)
    if chart:
        story += [Spacer(1, 10), chart]

    story.append(CondPageBreak(60 * mm))
    story.append(P("Resumen por parcela", H2))
    data = [_head(["Parcela", "ha", "Plan", "Seco", "Normal", "Húmedo", "Dif. con la recomendada"])]
    extra = []
    for r, p in enumerate(report["plots"], start=1):
        cur, comp, sc = p["current"], p["comparison"], p["current"]["scenarios"] or {}
        diff = "Es la recomendada" if not comp else (
            f"{len(comp['changes'])} temporada(s) cambiada(s), {_signed(comp['delta']['normal'])} puntos en año normal"
            if comp["changes"] else f"Eligió la {cur['source'].lower()}, {_signed(comp['delta']['normal'])} puntos")
        data.append([P(p["name"], CELL), P(p["areaHa"], CELL_C), P(cur["source"], CELL_C), P(_fmt(sc.get("dry")), CELL_C),
                     P(_fmt(cur["score"]), CELL_C), P(_fmt(sc.get("wet")), CELL_C), P(diff, CELL)])
        for c, v in ((3, sc.get("dry")), (4, cur["score"]), (5, sc.get("wet"))):
            extra.append(("BACKGROUND", (c, r), (c, r), _score_color(v)))
    story.append(_table(data, [32 * mm, 13 * mm, 24 * mm, 14 * mm, 14 * mm, 14 * mm, width - 111 * mm], extra=extra))

    # ---------- Una sección por parcela ----------
    for p in report["plots"]:
        story.append(PageBreak())
        cur, comp, site = p["current"], p["comparison"], p["site"]
        sc = cur["scenarios"] or {}
        story += [P(p["name"], H1),
                  P(f"{p['areaHa']} ha · plan: {cur['source']}" + (" (modificado por el productor)" if cur["edited"] else ""),
                    ParagraphStyle("sub2", parent=BASE, textColor=MUTED, fontSize=10)), Spacer(1, 6)]
        story.append(_kpis([
            ("Año seco", _fmt(sc.get("dry")), _score_color(sc.get("dry"))),
            ("Año normal", _fmt(cur["score"]), _score_color(cur["score"])),
            ("Año húmedo", _fmt(sc.get("wet")), _score_color(sc.get("wet"))),
            ("Suelo", f"{site['texture'] or '–'} · pH {_fmt(site['ph'])}", SOFT),
            ("Pendiente · CONEAT", f"{_fmt(site['slope'], ' %')} · {_fmt(site['coneat'])}", SOFT),
        ], width))
        history = "; ".join(f"{h['season']}: {h['crop']}" for h in p["history"]) or "sin historial cargado"
        story += [Spacer(1, 3), P(f"Historial: {history}.", SMALL)]

        story.append(P("Plan actual", H2))
        crops = [s["crop"] for s in cur["seasons"]]
        cells, style = _crop_row(crops, [s["name"] for s in cur["seasons"]])
        rows = [_head([""] + short), [P("Cultivo", CELL)] + cells]
        extra = [(cmd, (c, 1), (c2, 1), color) for cmd, (c, _), (c2, _), color in style]
        for r, (title, key) in enumerate((("Año seco", "dry"), ("Año normal", "score"), ("Año húmedo", "wet")), start=2):
            rows.append([P(title, CELL)] + [P(_fmt(s.get(key)), CELL_C) for s in cur["seasons"]])
            extra += [("BACKGROUND", (i + 1, r), (i + 1, r), _score_color(s.get(key))) for i, s in enumerate(cur["seasons"])]
        rows.append([P("Siembra", CELL)] + [P(s.get("planting") or "–", CELL_C) for s in cur["seasons"]])
        col = (width - 24 * mm) / len(seasons)
        story.append(_table(rows, [24 * mm] + [col] * len(seasons),
                            extra=extra + [("LINEAFTER", (1, 1), (-2, 1), 2, PAPER)]))

        if comp:
            story.append(P(f"Comparación con la {comp['against'].lower()}", H2))
            d = comp["delta"]
            lines = [f"Diferencia de puntaje: año seco {_signed(d['dry'])}, año normal {_signed(d['normal'])}, "
                     f"año húmedo {_signed(d['wet'])}."]
            if comp["changes"]:
                lines.append("Cambios: " + _join(f"{c['season']}: {c['from']} › {c['to']}" for c in comp["changes"]) + ".")
            if comp["newRisks"]:
                lines.append("Riesgos que aparecen: " + _join(comp["newRisks"]) + ".")
            if comp["lostBenefits"]:
                lines.append("Beneficios que se pierden: " + _join(comp["lostBenefits"]) + ".")
            tone = GOOD if (d["normal"] or 0) >= 0 else MID if (d["normal"] or 0) > -10 else BAD
            box = Table([[P(" ".join(lines), CELL)]], colWidths=[width])
            box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SOFT), ("LINEBEFORE", (0, 0), (0, -1), 4, tone),
                                     ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                                     ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
            story.append(box)

        story.append(P("Alternativas", H2))
        rows = [_head(["Plan", "Seco", "Normal", "Húmedo"] + short)]
        extra = []
        plans = ([("Plan propio (actual)", None, cur["score"], sc, crops, [s["name"] for s in cur["seasons"]])]
                 if cur["edited"] else [])
        plans += [(a["label"] + (" (actual)" if a["label"] == cur["source"] else ""), a, a["score"], a["scenarios"] or {},
                   a["crops"], a["names"]) for a in p["alternatives"]]
        for r, (title, _, score, s, cs, ns) in enumerate(plans, start=1):
            cells, style = _crop_row(cs, ns)
            rows.append([P(title, CELL), P(_fmt(s.get("dry")), CELL_C), P(_fmt(score), CELL_C), P(_fmt(s.get("wet")), CELL_C)]
                        + cells)
            extra += [(cmd, (c + 3, r), (c2 + 3, r), color) for cmd, (c, _), (c2, _), color in style]
            extra += [("BACKGROUND", (c, r), (c, r), _score_color(v)) for c, v in ((1, s.get("dry")), (2, score), (3, s.get("wet")))]
        col = (width - 26 * mm - 3 * 14 * mm) / len(seasons)
        story.append(_table(rows, [26 * mm] + [14 * mm] * 3 + [col] * len(seasons),
                            extra=extra + [("LINEAFTER", (4, 1), (-2, -1), 2, PAPER)]))
        notes = []
        for a in p["alternatives"]:
            parts = []
            if a["benefits"]:
                parts.append("a favor: " + _join(a["benefits"]))
            if a["risks"]:
                parts.append("en contra: " + _join(a["risks"]))
            if parts:
                notes.append(f"<b>{escape(a['label'])}</b> – " + escape(" · ".join(parts)).translate(_SAFE))
        for n in notes:
            story.append(Paragraph(n, SMALL))

        story.append(CondPageBreak(50 * mm))
        story.append(P("Detalle por temporada", H2))
        rows = [_head(["Temporada", "Cultivo", "Normal", "Seco", "Húmedo", "Lluvia (mm) seco / normal / húmedo",
                       "Clima", "Suelo", "Rotación", "Mejor alternativa"])]
        extra = []
        for r, s in enumerate(cur["seasons"], start=1):
            rain = (f"{_fmt(s.get('rainDry'))} / {_fmt(s.get('rainNormal'))} / {_fmt(s.get('rainWet'))}"
                    if s.get("rainNormal") is not None else "–")
            best = f"{s['best']} ({_fmt(s['bestScore'])})" if s["best"] else "lo elegido es lo mejor"
            rows.append([P(s["label"], CELL), P(s["name"], CELL), P(_fmt(s.get("score")), CELL_C), P(_fmt(s.get("dry")), CELL_C),
                         P(_fmt(s.get("wet")), CELL_C), P(rain, CELL_C), P(_fmt(s.get("climate")), CELL_C),
                         P(_fmt(s.get("soil")), CELL_C), P(_fmt(s.get("rotation")), CELL_C),
                         P(best, CELL)])
            extra += [("BACKGROUND", (c, r), (c, r), _score_color(s.get(k)))
                      for c, k in ((2, "score"), (3, "dry"), (4, "wet"), (6, "climate"), (7, "soil"), (8, "rotation"))]
        story.append(_table(rows, [22 * mm, 22 * mm, 13 * mm, 12 * mm, 14 * mm, 28 * mm, 12 * mm, 12 * mm, 15 * mm,
                                   width - 150 * mm], extra=extra))
        whys = []
        for s in cur["seasons"]:
            items = s["findings"] + s["reasons"]
            if items:
                whys.append(KeepTogether([P(f"{s['label']} · {s['name']}", H3)]
                                         + [P(f"• {t}", SMALL) for t in items]))
        if whys:
            story.append(P("Por qué", H2))
            story += whys
        if cur["benefits"] or cur["risks"]:
            story.append(P("En resumen", H3))
            story += [P(f"+ {b}", CELL) for b in cur["benefits"]] + [P(f"! {r}", CELL) for r in cur["risks"]]

    # ---------- Método ----------
    story.append(PageBreak())
    story.append(P("Cómo se calcula", H1))
    for heading, items in (("Método", report["method"]), ("Limitaciones", report["limitations"])):
        story.append(P(heading, H2))
        story += [P(f"• {t}", BASE) for t in items]
    story.append(P("Fuentes", H2))
    for src in report["sources"]:
        text = escape(src["name"]).translate(_SAFE)
        if src.get("url"):
            text += f' – <link href="{escape(src["url"])}" color="#1F5FAA">{escape(src["url"])}</link>'
        story.append(Paragraph(text, SMALL))

    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return buffer.getvalue()
