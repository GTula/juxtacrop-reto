"""Validación de las fuentes de clima contra estaciones (tarjeta 9.2): funciones puras.

La descarga y el informe están en scripts/validar_estaciones.py.
"""

from calendar import monthrange
from collections import defaultdict
from statistics import mean

MIN_DAYS_SHARE = 0.9  # un mes cuenta solo si tiene al menos el 90 % de los días con dato


def monthly_from_daily(rows: list[dict]) -> dict[str, dict[tuple[int, int], float]]:
    """Totales de lluvia (mm) y temperatura media (°C) por (año, mes) a partir de datos diarios.

    `rows`: [{"date": "AAAA-MM-DD", "prcp": mm | None, "tavg": °C | None}]. Los meses con
    menos del 90 % de los días con dato se descartan (un día faltante no es un día sin lluvia).
    """
    rain, temp = defaultdict(list), defaultdict(list)
    for row in rows:
        key = (int(row["date"][:4]), int(row["date"][5:7]))
        if row.get("prcp") is not None:
            rain[key].append(row["prcp"])
        if row.get("tavg") is not None:
            temp[key].append(row["tavg"])

    def complete(values, key):
        return len(values) >= MIN_DAYS_SHARE * monthrange(*key)[1]

    return {
        "rainfall": {k: sum(v) for k, v in rain.items() if complete(v, k)},
        "temperature": {k: mean(v) for k, v in temp.items() if complete(v, k)},
    }


def pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None
    mx, my = mean(xs), mean(ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    return sxy / (sxx * syy) ** 0.5 if sxx and syy else None


def compare(station: dict[tuple[int, int], float], source: dict[tuple[int, int], float]) -> dict | None:
    """Sesgo (fuente − estación), error medio absoluto y correlación en los meses que tienen las dos."""
    keys = sorted(set(station) & set(source))
    if len(keys) < 12:
        return None
    s, f = [station[k] for k in keys], [source[k] for k in keys]
    return {
        "months": len(keys),
        "bias": mean(b - a for a, b in zip(s, f)),
        "mae": mean(abs(b - a) for a, b in zip(s, f)),
        "correlation": pearson(s, f),
        "stationMean": mean(s),
    }


def season_totals(monthly: dict[tuple[int, int], float], months: list[int]) -> dict[int, float]:
    """Lluvia de una temporada (meses seguidos, que pueden cruzar el año) para cada año completo."""
    out = {}
    for year in sorted({y for y, _ in monthly}):
        total, y, ok = 0.0, year, True
        for i, m in enumerate(months):
            if i and m < months[i - 1]:
                y += 1
            if (y, m) not in monthly:
                ok = False
                break
            total += monthly[(y, m)]
        if ok:
            out[year] = total
    return out


def terciles(values: dict[int, float]) -> dict[int, str]:
    """Clasifica cada año en seco, normal o húmedo según su tercio dentro de la serie."""
    ordered = sorted(values, key=values.get)
    third = len(ordered) / 3
    return {year: "dry" if i < round(third) else "normal" if i < round(2 * third) else "wet"
            for i, year in enumerate(ordered)}


def tercile_agreement(station: dict[int, float], source: dict[int, float]) -> dict | None:
    """En qué proporción de años la fuente y la estación ponen el año en el mismo tercio.

    Los terciles se calculan en los años que tienen las dos series. Al azar, la coincidencia
    esperada es 1/3; el error grave es confundir un año seco con uno húmedo (o al revés).
    """
    years = sorted(set(station) & set(source))
    if len(years) < 9:
        return None
    a = terciles({y: station[y] for y in years})
    b = terciles({y: source[y] for y in years})
    return {
        "years": len(years),
        "agreement": sum(a[y] == b[y] for y in years) / len(years),
        "dryHits": sum(a[y] == b[y] == "dry" for y in years) / max(1, sum(a[y] == "dry" for y in years)),
        "opposite": sum({a[y], b[y]} == {"dry", "wet"} for y in years) / len(years),
        "correlation": pearson([station[y] for y in years], [source[y] for y in years]),
    }


def monthly_tercile_agreement(station: dict[tuple[int, int], float], source: dict[tuple[int, int], float],
                              min_years: int = 6) -> dict | None:
    """Coincidencia de tercios mes a mes: cada mes calendario (enero, febrero…) se clasifica en
    seco, normal o húmedo contra sus propios años, por separado en la estación y en la fuente.

    Sirve cuando la estación no tiene temporadas completas: alcanza con meses completos sueltos.
    Solo cuenta los meses calendario con al menos `min_years` años en común.
    """
    same = opposite = dry = dry_hits = total = 0
    for month in range(1, 13):
        years = sorted(y for (y, m) in set(station) & set(source) if m == month)
        if len(years) < min_years:
            continue
        a = terciles({y: station[(y, month)] for y in years})
        b = terciles({y: source[(y, month)] for y in years})
        total += len(years)
        same += sum(a[y] == b[y] for y in years)
        opposite += sum({a[y], b[y]} == {"dry", "wet"} for y in years)
        dry += sum(a[y] == "dry" for y in years)
        dry_hits += sum(a[y] == b[y] == "dry" for y in years)
    if not total:
        return None
    return {"months": total, "agreement": same / total, "opposite": opposite / total,
            "dryHits": dry_hits / dry if dry else None}
