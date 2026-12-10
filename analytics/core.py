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
