"""The same analyses expressed in SQL (SQLite, standard library only).

Each query is checked against its pandas twin in tests/test_sql.py, so the two
implementations keep each other honest.
"""
from __future__ import annotations

import sqlite3
import threading

import pandas as pd

TOP_EMITTERS = """
WITH y AS (
  SELECT country, co2, co2_per_capita, population
  FROM co2 WHERE year = :year AND co2 IS NOT NULL AND country <> 'World'
)
SELECT country, co2, co2_per_capita, population,
       ROUND(100.0 * co2 / (SELECT SUM(co2) FROM y), 1) AS share_pct
FROM y ORDER BY co2 DESC LIMIT :n
"""

DECOUPLING = """
SELECT a.country,
       ROUND((b.co2 / a.co2 - 1) * 100, 1) AS co2_change_pct,
       ROUND((b.gdp / a.gdp - 1) * 100, 1) AS gdp_change_pct
FROM co2 a JOIN co2 b ON a.country = b.country
WHERE a.year = :end_year - :window AND b.year = :end_year
  AND a.country <> 'World' AND a.population >= :min_pop AND b.population >= :min_pop
  AND a.co2 > 0 AND a.gdp > 0 AND b.co2 IS NOT NULL AND b.gdp IS NOT NULL
  AND b.co2 < a.co2 AND b.gdp > a.gdp
ORDER BY co2_change_pct
"""

FUEL_SHARE_BY_DECADE = """
SELECT (year / 10) * 10 AS decade,
       ROUND(100.0 * SUM(coal_co2) / SUM(coal_co2 + oil_co2 + gas_co2 + cement_co2), 1) AS coal_pct,
       ROUND(100.0 * SUM(oil_co2)  / SUM(coal_co2 + oil_co2 + gas_co2 + cement_co2), 1) AS oil_pct,
       ROUND(100.0 * SUM(gas_co2)  / SUM(coal_co2 + oil_co2 + gas_co2 + cement_co2), 1) AS gas_pct
FROM co2
WHERE country = :country AND coal_co2 IS NOT NULL AND oil_co2 IS NOT NULL
  AND gas_co2 IS NOT NULL AND cement_co2 IS NOT NULL
GROUP BY decade ORDER BY decade
"""

QUERIES = {"Top emitters": TOP_EMITTERS, "Decoupling": DECOUPLING,
           "Fuel mix by decade": FUEL_SHARE_BY_DECADE}


# Streamlit runs each session's script in its own thread but shares cached
# objects, so the connection must be usable across threads. SQLite then needs
# access serialised, which this lock does.
_LOCK = threading.Lock()


def connect(df: pd.DataFrame) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:", check_same_thread=False)
    df.to_sql("co2", con, index=False)
    return con


def run(con: sqlite3.Connection, sql: str, **params) -> pd.DataFrame:
    with _LOCK:
        return pd.read_sql_query(sql, con, params=params)


def run_readonly(con: sqlite3.Connection, sql: str, limit: int = 500) -> pd.DataFrame:
    """For the 'try your own query' box: a single SELECT only."""
    s = sql.strip().rstrip(";")
    if ";" in s or not s.lower().startswith(("select", "with")):
        raise ValueError("only a single SELECT query is allowed")
    with _LOCK:
        con.execute("PRAGMA query_only = ON")
        return pd.read_sql_query(f"SELECT * FROM ({s}) LIMIT {int(limit)}", con)
