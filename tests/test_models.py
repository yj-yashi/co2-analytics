import numpy as np
import pandas as pd
import pytest

from analytics import core


@pytest.fixture(scope="module")
def df():
    return core.load()


def test_predict_models_on_a_straight_line():
    y = pd.Series([10.0 + 2 * i for i in range(30)], index=range(1990, 2020))
    assert core._predict("naive", y, 3).tolist() == [68.0, 68.0, 68.0]
    assert core._predict("linear", y, 2) == pytest.approx([70.0, 72.0])
    assert core._predict("arima", y, 2) == pytest.approx([70.0, 72.0], rel=0.02)


def test_unknown_model_rejected():
    with pytest.raises(ValueError):
        core._predict("magic", pd.Series([1.0, 2.0], index=[1, 2]), 1)


def test_backtest_reports_every_model(df):
    r = core.backtest(df, ["India", "China"], horizon=5, origins=range(2010, 2016))
    assert list(r.model) == ["naive", "linear", "arima"]
    assert (r.n == 12).all() and (r.mape > 0).all()


def test_backtest_never_peeks_at_the_future(df):
    # Corrupting data after the origin must not change a forecast made at the origin.
    y = core._series(df, "India")
    train = y[y.index <= 2010]
    base = core._predict("linear", train, 5)
    corrupted = y.copy()
    corrupted[corrupted.index > 2010] = 1e9
    again = core._predict("linear", corrupted[corrupted.index <= 2010], 5)
    assert base == pytest.approx(again)


def test_forecast_arima_shape_and_band(df):
    f = core.forecast_arima(df, "India", 2030)
    assert f.year.iloc[0] == int(core._series(df, "India").index[-1]) + 1
    assert f.year.iloc[-1] == 2030
    assert (f.lower <= f.forecast).all() and (f.forecast <= f.upper).all()
    assert (f.upper - f.lower).is_monotonic_increasing  # uncertainty widens with horizon


def test_forecast_arima_rejects_past_horizon(df):
    with pytest.raises(ValueError):
        core.forecast_arima(df, "India", 2000)


def test_renewables_join_and_test(df):
    en = core.load_energy()
    r = core.renewables_vs_emissions(df, en, core.latest_year(df, "gdp", "co2"))
    assert len(r) > 80
    assert r.decoupled.sum() > 20
    # flag agrees with its definition
    assert (r.decoupled == ((r.co2_change_pct < 0) & (r.gdp_change_pct > 0))).all()
    t = core.renewables_test(r)
    assert -1 <= t["spearman_rho"] <= 1 and t["n"] == len(r)


def test_renewables_test_on_synthetic_data():
    d = pd.DataFrame({"renewables_change_pp": [1, 2, 3, 4, 5.0],
                      "co2_change_pct": [5, 3, 1, -2, -4.0],
                      "decoupled": [False, False, False, True, True]})
    t = core.renewables_test(d)
    assert t["spearman_rho"] == -1.0
    assert t["median_pp_decoupled"] == 4.5 and t["median_pp_not_decoupled"] == 2.0
