# Findings: who emits CO2, and who is decoupling from growth?

*Live dashboard: [co2-analytics-yj.streamlit.app](https://co2-analytics-yj.streamlit.app). All numbers below come from the code in this repo (`analytics/core.py`), and every function has a test.*

## The question

Global emissions keep rising, but some economies have grown while emitting less. I wanted to know how common that is, whether a cleaner electricity grid explains it, and how far a simple forecast can be trusted.

## Data

- **Emissions:** [Our World in Data CO2 dataset](https://github.com/owid/co2-data), 1950 to 2025, 17,024 country-year rows (CC BY 4.0).
- **Electricity mix:** [Our World in Data energy dataset](https://github.com/owid/energy-data), used for the renewable share of electricity.
- GDP is only available up to 2022, so growth comparisons end in 2022 while emissions run to 2025. The code picks the latest year where both exist (`latest_year`), because using the raw latest year silently returns nothing.

## What I found

**1. Three economies are over half of national emissions.** In 2025 China emitted 32.9% of the total, the United States 13.3% and India 8.5%. Per person the order flips: the US 14.5 t, China 8.8 t, India 2.2 t. Global CO2 was 38,995 Mt in 2025, up 0.9% on 2024.

**2. Decoupling is real, but not the norm.** I counted a country as decoupled if its CO2 fell while its GDP rose over the same window, for countries with at least 5M people. From 2012 to 2022 that was **36 of 114 countries (32%)**. The deepest cuts were Greece (-37%), the UK (-36%), Finland (-29%) and Denmark (-26%), each with GDP up over the period. Large economies are in the group too: the US (CO2 -4.9%, GDP +23%) and Germany (-17.8%, +12.3%).

How sensitive is that count to the window? 26 countries for 2009 to 2019, 43 for the five years to 2022, and 32 for the fifteen years to 2022. The number moves with the window, so I would quote "about a quarter to a third" rather than a single figure. Part of the 2022 result is the shadow of the 2020 recession.

**3. Countries that added more renewable electricity cut emissions more.** Across the 114 countries, the change in renewable share of electricity and the change in CO2 have a Spearman correlation of **-0.44**. Countries that decoupled gained a median of 9.3 percentage points of renewable share, against 2.0 points for the rest. The result holds when I move the window to 2009 to 2019 (rho -0.45). This is a correlation, not proof of cause: coal-to-gas switching, deindustrialisation and recessions also cut emissions, and some countries (Lebanon, for example) gained a lot of renewables while emissions fell for other reasons.

**4. India is the biggest open question.** 67% of its CO2 comes from coal. Its emissions are 3,203 Mt in 2025. An ARIMA model puts 2030 at about 3,550 Mt (95% interval roughly 3,200 to 3,900), and a plain linear trend gives about 3,660 Mt. Both assume no policy change.

## How far to trust the forecasts

I backtested three models on the 15 largest emitters. For every origin year from 2005 to 2018, each model forecast 5 years ahead using only earlier data, then I compared the result with what actually happened (210 forecasts per model).

| Model | Mean abs % error | Median abs % error |
|---|---|---|
| Naive (repeat last value) | 10.6 | 8.9 |
| Linear trend (last 15 years) | 9.6 | 7.3 |
| ARIMA(1,1,1) with drift | 8.7 | 7.6 |

ARIMA has the lowest average error, but the linear trend wins on the median, and all three miss by around 7 to 11% five years out. The honest reading is that the models beat "no change" by a modest margin and the gap between them is small. The test also checks that a forecast never uses data after its origin year.

## Limits

- Territorial emissions only. A country that imports its manufacturing looks cleaner than it is.
- The decoupling test is binary and endpoint-based, so a country that fell during a recession year can be counted.
- The forecast models know nothing about policy, prices or technology.
- 114 countries is a small sample for the renewables test, and it does not control for anything.

## Next steps I would take

Control for GDP growth and coal share in a regression, use consumption-based emissions, and test whether the renewables effect differs between rich and middle-income countries.
