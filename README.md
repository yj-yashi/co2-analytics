# CO2 Analytics: who emits, and who is decoupling from growth?

An interactive analysis of 75 years of national CO2 emissions, built with pandas and Streamlit. It answers four questions: who emits the most, which countries have cut emissions while their economies grew, what a country's emissions are made of, and where the current trend leads.

**Live demo: [co2-analytics-yj.streamlit.app](https://co2-analytics-yj.streamlit.app)**

**Data:** [Our World in Data CO2 dataset](https://github.com/owid/co2-data) (CC BY 4.0), trimmed to 1950 onward, countries plus the world total. 17,024 rows.

## Findings (full write-up in [FINDINGS.md](FINDINGS.md))

- **Three economies produce over half of national emissions:** China (32.9% of the 2025 total), the United States (13.3%) and India (8.5%). Per person, the US emits 14.5 t, China 8.8 t and India 2.2 t.
- **36 of 114 countries with over 5M people cut CO2 while GDP grew over 2012 to 2022.** The count moves with the window (26 to 43 in the variants I tried), so it is reported as roughly a quarter to a third.
- **Countries that added more renewable electricity cut CO2 more:** Spearman correlation of -0.44 across 114 countries. It is a correlation, not proof of cause.
- **Forecasts are modest:** in a backtest of 210 five-year-ahead forecasts per model, ARIMA, linear trend and naive all miss by about 7 to 11%, and ARIMA is only slightly ahead on average.

## What is in the dashboard

Six tabs: top emitters, decoupling, country profile, forecast (ARIMA or linear, with the backtest table), renewables (the hypothesis test) and SQL (the same analyses as SQLite queries, plus a read-only box for your own).

## Run it

```bash
pip install -r requirements-dev.txt
pytest -q
streamlit run app.py
```

## Design notes

- `analytics/core.py` holds all analysis as pure functions with no UI code. `app.py` only draws charts.
- `latest_year()` picks the newest year where GDP and CO2 are both populated, because the newest emissions year has no GDP yet. Using the raw max year would silently return empty results.
- Decoupling means absolute decoupling: CO2 down and GDP up over the same window, for countries above a population floor so tiny states do not dominate.
- The forecast is a least-squares line over the last 15 years with a residual-based band. It is labelled as a baseline in the app.
- Tests (25) cover the analysis functions, a no-peeking check for the backtest, SQL-versus-pandas parity for each query, the read-only SQL guard, and a headless run of the whole Streamlit app.
- `scripts/refresh_data.py` rebuilds both trimmed CSVs from the Our World in Data sources. A monthly GitHub Action runs it, runs the tests on the new data, and only commits if they pass.
- The SQL layer (`analytics/sql.py`) uses the standard-library `sqlite3`, and each query is tested against its pandas twin.

## Deploy (free)

**Streamlit Community Cloud:** push this repo to GitHub, open share.streamlit.io, choose the repo and `app.py`. **Or Docker anywhere:** `docker build -t co2 . && docker run -p 8501:8501 co2`.

Data attribution: Hannah Ritchie, Pablo Rosado and Max Roser, Our World in Data, CC BY 4.0.
