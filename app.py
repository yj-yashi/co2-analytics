import plotly.express as px
import streamlit as st

from analytics import core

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

tab1, tab2, tab3, tab4 = st.tabs(["Top emitters", "Decoupling", "Country profile", "Forecast"])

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
    hist = df[(df.country == country2)].dropna(subset=["co2"])
    fc = core.forecast(df, country2, horizon)
    fig = px.line(hist, x="year", y="co2", title=f"{country2}: history and linear trend")
    fig.add_scatter(x=fc.year, y=fc.forecast, name="trend")
    fig.add_scatter(x=fc.year, y=fc.upper, name="upper", line=dict(dash="dot"))
    fig.add_scatter(x=fc.year, y=fc.lower, name="lower", line=dict(dash="dot"))
    st.plotly_chart(fig, width="stretch")
    st.info("Baseline linear trend on the last 15 years with a 95% residual band. "
            "It is not a climate model and ignores policy change.")
