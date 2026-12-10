import pandas as pd
import pytest

from analytics import core


@pytest.fixture(scope="module")
def df():
    return core.load()


def test_data_shape(df):
    assert {"country", "year", "co2", "gdp"} <= set(df.columns)
    assert df.year.min() == 1950 and df.year.max() >= 2023


def test_top_emitters_sorted_and_share(df):
    t = core.top_emitters(df, 2022, 5)
    assert len(t) == 5
    assert t.co2.is_monotonic_decreasing
    assert t.iloc[0].country == "China"
    assert 0 < t.share_pct.sum() < 100


def test_cagr():
    assert core.cagr(100, 121, 2) == pytest.approx(0.10)
    assert pd.isna(core.cagr(0, 5, 2))


def test_decoupling_has_no_false_positives(df):
    d = core.decoupling(df, 2022)
    assert not d.empty
    assert (d.co2_change_pct < 0).all() and (d.gdp_change_pct > 0).all()


def test_fuel_mix_sums_to_100(df):
    m = core.fuel_mix(df, "India", 2022)
    assert m.sum() == pytest.approx(100, abs=0.3)
    assert core.fuel_mix(df, "Atlantis", 2022).empty


def test_forecast_on_synthetic_line():
    syn = pd.DataFrame({"country": "X", "year": range(2000, 2020),
                        "co2": [10 + 2 * i for i in range(20)]})
    f = core.forecast(syn, "X", 2025)
    assert list(f.year) == [2020, 2021, 2022, 2023, 2024, 2025]
    assert f.forecast.iloc[0] == pytest.approx(50, abs=1e-6)
    assert (f.lower <= f.forecast).all() and (f.forecast <= f.upper).all()


def test_forecast_too_little_data():
    syn = pd.DataFrame({"country": "X", "year": [2000, 2001], "co2": [1.0, 2.0]})
    with pytest.raises(ValueError):
        core.forecast(syn, "X", 2030)


def test_per_capita_vs_gdp(df):
    d = core.per_capita_vs_gdp(df, 2019)
    assert (d.gdp_per_capita > 0).all() and len(d) > 50
