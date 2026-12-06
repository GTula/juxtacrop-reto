from app.domain.validacion import compare, monthly_from_daily, season_totals, tercile_agreement, terciles


def _days(year, month, n, prcp=1.0, tavg=20.0):
    return [{"date": f"{year}-{month:02d}-{d:02d}", "prcp": prcp, "tavg": tavg} for d in range(1, n + 1)]


def test_only_months_with_90_percent_of_days_count():
    rows = _days(2020, 1, 31) + _days(2020, 2, 20) + _days(2020, 4, 27)  # febrero: 20 de 29 días
    monthly = monthly_from_daily(rows)
    assert monthly["rainfall"] == {(2020, 1): 31.0, (2020, 4): 27.0}
    assert monthly["temperature"][(2020, 1)] == 20.0


def test_compare_reports_bias_error_and_correlation():
    station = {(2020, m): float(m * 10) for m in range(1, 13)}
    source = {k: v + 5 for k, v in station.items()}
    result = compare(station, source)
    assert result["months"] == 12 and result["bias"] == 5 and result["mae"] == 5
    assert round(result["correlation"], 6) == 1.0
    assert compare(station, {(2020, 1): 1.0}) is None  # menos de un año en común


def test_season_totals_cross_the_year():
    monthly = {(y, m): 10.0 for y in (2020, 2021) for m in range(1, 13)}
    assert season_totals(monthly, [11, 12, 1, 2]) == {2020: 40.0}  # 2021 no tiene el enero siguiente
    assert season_totals(monthly, [6, 7]) == {2020: 20.0, 2021: 20.0}


def test_tercile_agreement():
    station = {2000 + i: float(i) for i in range(12)}
    assert terciles(station)[2000] == "dry" and terciles(station)[2011] == "wet"
    same = tercile_agreement(station, {y: v * 2 for y, v in station.items()})
    assert same["agreement"] == 1 and same["opposite"] == 0 and same["dryHits"] == 1
    reversed_ = tercile_agreement(station, {y: -v for y, v in station.items()})
    assert reversed_["opposite"] > 0.6
    assert tercile_agreement({2000: 1.0}, {2000: 1.0}) is None


def test_monthly_tercile_agreement_uses_each_calendar_month():
    from app.domain.validacion import monthly_tercile_agreement
    station = {(2000 + i, m): float(i * m) for i in range(8) for m in (1, 7)}
    perfect = monthly_tercile_agreement(station, {k: v + 3 for k, v in station.items()})
    assert perfect["months"] == 16 and perfect["agreement"] == 1 and perfect["opposite"] == 0
    assert monthly_tercile_agreement({(2000, 1): 1.0}, {(2000, 1): 1.0}) is None
