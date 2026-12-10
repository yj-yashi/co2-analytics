import plotly.express as px
import streamlit as st

from analytics import core, sql

st.set_page_config(page_title="CO2 Analytics", layout="wide")


@st.cache_data
def data():
    return core.load()


df = data()
year_all = core.latest_year(df, "co2")
year_gdp = core.latest_year(df, "gdp", "co2")

st.title("Who emits CO2, and is anyone decoupling from growth?")
st.caption("Data: Our World in Data CO2 dataset (CC BY 4.0), 1950 to latest. "
           f"Emissions are complete through {year_all}; GDP through {year_gdp}.")

TOP15 = ["China", "United States", "India", "Russia", "Japan", "Germany", "Iran", "South Korea",
         "Saudi Arabia", "Indonesia", "Canada", "Mexico", "Brazil", "Turkey", "South Africa"]


@st.cache_data
def energy():
    return core.load_energy()


@st.cache_data
def backtest_table():
    return core.backtest(df, TOP15, horizon=5)


def sql_con():
    # A fresh in-memory connection per rerun: loading 17K rows takes well under a
    # second, and it avoids sharing one SQLite connection across Streamlit threads.
    return sql.connect(df)


tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    ["Top emitters", "Decoupling", "Country profile", "Forecast", "Renewables", "SQL"])

with tab1:
    year = st.slider("Year", 1990, year_all, year_all)
    top = core.top_emitters(df, year, 10)
    c1, c2 = st.columns(2)
    c1.plotly_chart(px.bar(top, x="country", y="co2", title="Total CO2 (Mt)"), width="stretch")
    c2.plotly_chart(px.bar(top, x="country", y="co2_per_capita", title="CO2 per person (t)"),
                    width="stretch")
    st.dataframe(top, hide_index=True)

with tab2:
    window = st.slider("Window (years)", 5, 20, 10)
    dec = core.decoupling(df, year_gdp, window)
    st.write(f"**{len(dec)} countries with over 5M people cut CO2 while their economy grew** "
             f"between {year_gdp - window} and {year_gdp}.")
    st.plotly_chart(px.scatter(dec, x="gdp_change_pct", y="co2_change_pct", hover_name="country",
                               labels={"gdp_change_pct": "GDP change %", "co2_change_pct": "CO2 change %"}),
                    width="stretch")
    st.dataframe(dec, hide_index=True)

with tab3:
    country = st.selectbox("Country", sorted(core.countries_only(df).country.unique()),
                           index=sorted(core.countries_only(df).country.unique()).index("India"))
    d = df[df.country == country]
    st.plotly_chart(px.line(d, x="year", y=core.FUELS, title=f"{country}: CO2 by source (Mt)"),
                    width="stretch")
    mix = core.fuel_mix(df, country, year_gdp)
    if not mix.empty:
        st.plotly_chart(px.pie(values=mix.values, names=mix.index,
                               title=f"Fuel mix in {year_gdp} (%)"), width="stretch")
    sc = core.per_capita_vs_gdp(df, year_gdp)
    sc["selected"] = sc.country == country
    st.plotly_chart(px.scatter(sc, x="gdp_per_capita", y="co2_per_capita", size="population",
                               color="selected", hover_name="country", log_x=True,
                               title="CO2 per person vs GDP per person"), width="stretch")

with tab4:
    country2 = st.selectbox("Forecast country", ["World", "India", "China", "United States"])
    horizon = st.slider("Forecast to", year_all + 1, 2035, 2030)
    model = st.radio("Model", ["ARIMA(1,1,1) with drift", "Linear trend (last 15 years)"], horizontal=True)
    hist = df[(df.country == country2)].dropna(subset=["co2"])
    fc = (core.forecast_arima(df, country2, horizon) if model.startswith("ARIMA")
          else core.forecast(df, country2, horizon))
    fig = px.line(hist, x="year", y="co2", title=f"{country2}: history and forecast")
    fig.add_scatter(x=fc.year, y=fc.forecast, name="forecast")
    fig.add_scatter(x=fc.year, y=fc.upper, name="upper 95%", line=dict(dash="dot"))
    fig.add_scatter(x=fc.year, y=fc.lower, name="lower 95%", line=dict(dash="dot"))
    st.plotly_chart(fig, width="stretch")
    st.subheader("How good are these models? A backtest")
    st.write("For each of the 15 largest emitters and each origin year 2005 to 2018, every model "
             "forecast 5 years ahead using only data up to the origin. Error is the average "
             "percentage miss against what happened.")
    st.dataframe(backtest_table().rename(columns={"mape": "mean abs % error", "median_ape": "median abs % error",
                                                  "n": "forecasts"}), hide_index=True)
    st.info("All three models miss by roughly 9 to 11% five years out, and the gap between them is "
            "small. Treat the bands as indicative, and remember none of these models know about policy.")

with tab5:
    st.write("Does a cleaner electricity grid explain which countries decoupled? Each dot is a country "
             "with over 5M people, comparing the change in the renewable share of electricity with the "
             f"change in CO2 between {year_gdp - 10} and {year_gdp}.")
    rv = core.renewables_vs_emissions(df, energy(), year_gdp)
    t = core.renewables_test(rv)
    c1, c2, c3 = st.columns(3)
    c1.metric("Countries", t["n"])
    c2.metric("Spearman correlation", t["spearman_rho"])
    c3.metric("Median renewables gain (pp)", f'{t["median_pp_decoupled"]:.1f} vs {t["median_pp_not_decoupled"]:.1f}',
              help="Countries that decoupled vs the rest")
    st.plotly_chart(px.scatter(rv, x="renewables_change_pp", y="co2_change_pct", color="decoupled",
                               hover_name="country",
                               labels={"renewables_change_pp": "Change in renewable share of electricity (pp)",
                                       "co2_change_pct": "CO2 change %"}), width="stretch")
    st.caption("Correlation, not proof of cause: countries also decoupled by shifting from coal to gas, "
               "deindustrialising or having a recession. Energy data: Our World in Data.")

with tab6:
    st.write("The same analyses written in SQL (SQLite). Each is tested against its pandas equivalent.")
    name = st.selectbox("Query", list(sql.QUERIES))
    q = sql.QUERIES[name]
    params = {"Top emitters": dict(year=year_all, n=10),
              "Decoupling": dict(end_year=year_gdp, window=10, min_pop=5e6),
              "Fuel mix by decade": dict(country="India")}[name]
    st.code(q.strip(), language="sql")
    st.dataframe(sql.run(sql_con(), q, **params), hide_index=True)
    st.subheader("Try your own")
    user_q = st.text_area("SELECT from table `co2` (columns: country, year, iso_code, population, gdp, "
                          "co2, co2_per_capita, coal_co2, oil_co2, gas_co2, cement_co2)",
                          "SELECT country, ROUND(MAX(co2)) AS peak_co2 FROM co2 WHERE country <> 'World' "
                          "GROUP BY country ORDER BY peak_co2 DESC")
    try:
        st.dataframe(sql.run_readonly(sql_con(), user_q), hide_index=True)
    except Exception as e:  # noqa: BLE001 - show the message to the user
        st.error(str(e))
