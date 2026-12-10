# CO2 Analytics: who emits, and who is decoupling from growth?

An interactive analysis of 75 years of national CO2 emissions, built with pandas and Streamlit. It answers four questions: who emits the most, which countries have cut emissions while their economies grew, what a country's emissions are made of, and where the current trend leads.

**Live demo: [co2-analytics-yj.streamlit.app](https://co2-analytics-yj.streamlit.app)**

**Data:** [Our World in Data CO2 dataset](https://github.com/owid/co2-data) (CC BY 4.0), trimmed to 1950 onward, countries plus the world total. 17,024 rows.

## Findings (2022 GDP data, 2025 emissions data)

- **Three economies produce over half of the CO2 from countries**: China (32.9% of the 2025 total), the United States (13.3%) and India (8.5%). Per person, the US emits 14.5 t, China 8.8 t and India 2.2 t.
- **36 countries with over 5M people cut CO2 while GDP grew over 2012 to 2022.** The largest cuts were Greece (-37%), the UK (-36%), Finland (-29%) and Denmark (-26%). The UK's GDP rose 16% in the same period. Large economies such as the US (-4.9% CO2, +23% GDP) and Germany (-17.8%, +12.3%) are in the group too.
- **India's CO2 is 67% coal**, and a plain 15-year linear trend puts it near 3,660 Mt by 2030 (95% band roughly 3,460 to 3,850), against 3,203 Mt in 2025. That is a baseline, not a forecast of policy.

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
- Tests cover the analysis functions, including a synthetic line for the forecast, plus a headless run of the whole Streamlit app.

## Deploy (free)

**Streamlit Community Cloud:** push this repo to GitHub, open share.streamlit.io, choose the repo and `app.py`. **Or Docker anywhere:** `docker build -t co2 . && docker run -p 8501:8501 co2`.

Data attribution: Hannah Ritchie, Pablo Rosado and Max Roser, Our World in Data, CC BY 4.0.
