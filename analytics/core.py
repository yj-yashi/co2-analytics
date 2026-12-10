"""Analysis functions. Pure pandas, no UI code, so they are easy to test."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data" / "co2_1950_latest.csv"
FUELS = ["coal_co2", "oil_co2", "gas_co2", "cement_co2"]


def load(path: Path | str = DATA) -> pd.DataFrame:
    df = pd.read_csv(path)
    return df.sort_values(["country", "year"]).reset_index(drop=True)


def countries_only(df: pd.DataFrame) -> pd.DataFrame:
    return df[df.country != "World"]


def top_emitters(df: pd.DataFrame, year: int, n: int = 10) -> pd.DataFrame:
    d = countries_only(df)
    d = d[d.year == year].dropna(subset=["co2"])
    total = d.co2.sum()
    out = d.nlargest(n, "co2")[["country", "co2", "co2_per_capita", "population"]].copy()
    out["share_pct"] = (out.co2 / total * 100).round(1)
    return out.reset_index(drop=True)


def cagr(start: float, end: float, years: int) -> float:
    if start <= 0 or end <= 0 or years <= 0:
        return float("nan")
    return (end / start) ** (1 / years) - 1


def decoupling(df: pd.DataFrame, end_year: int, window: int = 10,
               min_pop: float = 5e6) -> pd.DataFrame:
    """Countries whose CO2 fell while GDP grew over the window (absolute decoupling)."""
    a, b = end_year - window, end_year
    d = countries_only(df)
    d = d[(d.population >= min_pop) & d.year.isin([a, b])]
    p = d.pivot(index="country", columns="year", values=["co2", "gdp"]).dropna()
    if p.empty:
        return pd.DataFrame(columns=["country", "co2_change_pct", "gdp_change_pct"])
    res = pd.DataFrame({
        "co2_change_pct": (p[("co2", b)] / p[("co2", a)] - 1) * 100,
        "gdp_change_pct": (p[("gdp", b)] / p[("gdp", a)] - 1) * 100})
    res = res[(res.co2_change_pct < 0) & (res.gdp_change_pct > 0)]
    return res.round(1).sort_values("co2_change_pct").reset_index()


def fuel_mix(df: pd.DataFrame, country: str, year: int) -> pd.Series:
    row = df[(df.country == country) & (df.year == year)]
    if row.empty:
        return pd.Series(dtype=float)
    s = row[FUELS].iloc[0].fillna(0)
    return (s / s.sum() * 100).round(1) if s.sum() else s


def forecast(df: pd.DataFrame, country: str, horizon_year: int, fit_years: int = 15) -> pd.DataFrame:
    """Linear trend on the last `fit_years` observations with a residual-based
    +/-1.96 sigma band. A baseline projection, not a climate model."""
    d = df[(df.country == country)].dropna(subset=["co2"]).tail(fit_years)
    if len(d) < 5:
        raise ValueError("not enough data to fit a trend")
    x, y = d.year.to_numpy(float), d.co2.to_numpy(float)
    slope, intercept = np.polyfit(x, y, 1)
    sigma = float(np.std(y - (slope * x + intercept), ddof=2))
    years = np.arange(int(x.max()) + 1, horizon_year + 1)
    yhat = slope * years + intercept
    return pd.DataFrame({"year": years, "forecast": yhat,
                         "lower": np.maximum(yhat - 1.96 * sigma, 0),
                         "upper": yhat + 1.96 * sigma})


def per_capita_vs_gdp(df: pd.DataFrame, year: int, min_pop: float = 1e6) -> pd.DataFrame:
    d = countries_only(df)
    d = d[(d.year == year) & (d.population >= min_pop)].dropna(subset=["gdp", "co2_per_capita"])
    d = d.assign(gdp_per_capita=d.gdp / d.population)
    return d[["country", "gdp_per_capita", "co2_per_capita", "population"]].reset_index(drop=True)


def latest_year(df: pd.DataFrame, *cols: str, min_countries: int = 100) -> int:
    """Latest year in which every column in `cols` is populated for enough countries."""
    d = countries_only(df).dropna(subset=list(cols))
    counts = d.groupby("year").size()
    return int(counts[counts >= min_countries].index.max())


# ---------------------------------------------------------------------------
# Forecast models and backtesting
# ---------------------------------------------------------------------------
ENERGY = Path(__file__).resolve().parent.parent / "data" / "energy_1950_latest.csv"


def _series(df: pd.DataFrame, country: str) -> pd.Series:
    d = df[df.country == country].dropna(subset=["co2"])
    return pd.Series(d.co2.to_numpy(float), index=d.year.to_numpy(int))


def _predict(model: str, y: pd.Series, h: int) -> np.ndarray:
    """Point forecast h steps ahead from series y (indexed by year)."""
    if model == "naive":
        return np.repeat(y.iloc[-1], h)
    if model == "linear":
        tail = y.tail(15)
        slope, icpt = np.polyfit(tail.index.to_numpy(float), tail.to_numpy(float), 1)
        yrs = np.arange(y.index[-1] + 1, y.index[-1] + 1 + h)
        return slope * yrs + icpt
    if model == "arima":
        import warnings

        from statsmodels.tsa.arima.model import ARIMA
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = ARIMA(y.tail(40).to_numpy(float), order=(1, 1, 1), trend="t").fit()
        return np.asarray(fit.forecast(h))
    raise ValueError(f"unknown model {model!r}")


MODELS = ("naive", "linear", "arima")


def backtest(df: pd.DataFrame, countries: list[str], horizon: int = 5,
             origins: range = range(2005, 2019)) -> pd.DataFrame:
    """Rolling-origin backtest. For every origin year, fit on data up to the
    origin and compare the forecast with what actually happened `horizon` years
    later. Returns mean absolute percentage error per model."""
    rows = []
    for c in countries:
        y = _series(df, c)
        for o in origins:
            train = y[y.index <= o]
            actual = y[y.index == o + horizon]
            if len(train) < 20 or actual.empty:
                continue
            for m in MODELS:
                pred = _predict(m, train, horizon)[-1]
                rows.append({"country": c, "origin": o, "model": m,
                             "ape": abs(pred - actual.iloc[0]) / actual.iloc[0] * 100})
    r = pd.DataFrame(rows)
    out = r.groupby("model").ape.agg(mape="mean", median_ape="median", n="count").round(2)
    return out.loc[list(MODELS)].reset_index()


def forecast_arima(df: pd.DataFrame, country: str, horizon_year: int) -> pd.DataFrame:
    """ARIMA(1,1,1) with drift; 95% interval from the model."""
    import warnings

    from statsmodels.tsa.arima.model import ARIMA
    y = _series(df, country)
    if len(y) < 20:
        raise ValueError("not enough data to fit ARIMA")
    h = horizon_year - int(y.index[-1])
    if h < 1:
        raise ValueError("horizon must be after the last observation")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = ARIMA(y.tail(40).to_numpy(float), order=(1, 1, 1), trend="t").fit()
    f = fit.get_forecast(h)
    ci = f.conf_int(alpha=0.05)
    return pd.DataFrame({"year": np.arange(int(y.index[-1]) + 1, horizon_year + 1),
                         "forecast": np.asarray(f.predicted_mean),
                         "lower": np.maximum(ci[:, 0], 0), "upper": ci[:, 1]})


# ---------------------------------------------------------------------------
# Energy data join: does a cleaner grid explain decoupling?
# ---------------------------------------------------------------------------
def load_energy(path: Path | str = ENERGY) -> pd.DataFrame:
    return pd.read_csv(path)


def renewables_vs_emissions(co2: pd.DataFrame, energy: pd.DataFrame, end_year: int,
                            window: int = 10, min_pop: float = 5e6) -> pd.DataFrame:
    """One row per country: change in renewable share of electricity (percentage
    points) against % change in CO2 and GDP over the window."""
    a, b = end_year - window, end_year
    c = countries_only(co2)
    c = c[(c.population >= min_pop) & c.year.isin([a, b])]
    p = c.pivot(index="country", columns="year", values=["co2", "gdp"]).dropna()
    e = energy[energy.year.isin([a, b])].pivot(index="country", columns="year",
                                               values="renewables_share_elec")
    e = e.reindex(p.index).dropna()
    p = p.loc[e.index]
    out = pd.DataFrame({
        "co2_change_pct": (p[("co2", b)] / p[("co2", a)] - 1) * 100,
        "gdp_change_pct": (p[("gdp", b)] / p[("gdp", a)] - 1) * 100,
        "renewables_change_pp": e[b] - e[a]})
    out["decoupled"] = (out.co2_change_pct < 0) & (out.gdp_change_pct > 0)
    return out.round(2).reset_index()


def renewables_test(df: pd.DataFrame) -> dict:
    """Spearman correlation plus a median comparison of decouplers vs the rest."""
    rho = df.renewables_change_pp.corr(df.co2_change_pct, method="spearman")
    g = df.groupby("decoupled").renewables_change_pp.median()
    return {"n": int(len(df)), "spearman_rho": round(float(rho), 3),
            "median_pp_decoupled": float(g.get(True, np.nan)),
            "median_pp_not_decoupled": float(g.get(False, np.nan)),
            "n_decoupled": int(df.decoupled.sum())}
