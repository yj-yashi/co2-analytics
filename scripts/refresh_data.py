"""Re-download the Our World in Data CO2 and energy files and write the trimmed
CSVs the app uses. Run monthly by .github/workflows/refresh-data.yml.

    python scripts/refresh_data.py
"""
from __future__ import annotations

import io
import sys
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CO2_URL = "https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv"
ENERGY_URL = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"
CO2_COLS = ["country", "year", "iso_code", "population", "gdp", "co2", "co2_per_capita",
            "coal_co2", "oil_co2", "gas_co2", "cement_co2"]
ENERGY_COLS = ["country", "year", "iso_code", "renewables_share_elec",
               "low_carbon_share_elec", "fossil_share_elec"]


def fetch(url: str) -> pd.DataFrame:
    with urllib.request.urlopen(url, timeout=120) as r:
        return pd.read_csv(io.BytesIO(r.read()))


def trim(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    df = df[df.year >= 1950][cols]
    return df[df.iso_code.notna() | (df.country == "World")]


def main() -> int:
    co2 = trim(fetch(CO2_URL), CO2_COLS)
    energy = trim(fetch(ENERGY_URL), ENERGY_COLS)
    # Sanity checks so a broken upstream file never overwrites good data.
    assert len(co2) > 15000 and co2.year.max() >= 2023, "CO2 file looks wrong"
    assert len(energy) > 10000, "energy file looks wrong"
    co2.to_csv(ROOT / "data" / "co2_1950_latest.csv", index=False)
    energy.to_csv(ROOT / "data" / "energy_1950_latest.csv", index=False)
    print(f"co2 rows={len(co2)} max_year={co2.year.max()}; energy rows={len(energy)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
