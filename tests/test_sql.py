import pytest

from analytics import core, sql


@pytest.fixture(scope="module")
def df():
    return core.load()


@pytest.fixture(scope="module")
def con(df):
    return sql.connect(df)


def test_top_emitters_matches_pandas(df, con):
    a = sql.run(con, sql.TOP_EMITTERS, year=2022, n=8)
    b = core.top_emitters(df, 2022, 8)
    assert list(a.country) == list(b.country)
    assert a.share_pct.tolist() == pytest.approx(b.share_pct.tolist())


def test_decoupling_matches_pandas(df, con):
    a = sql.run(con, sql.DECOUPLING, end_year=2022, window=10, min_pop=5e6)
    b = core.decoupling(df, 2022)
    assert set(a.country) == set(b.country)
    m = a.merge(b, on="country", suffixes=("_sql", "_pd"))
    assert m.co2_change_pct_sql.tolist() == pytest.approx(m.co2_change_pct_pd.tolist(), abs=0.11)


def test_fuel_mix_by_decade_sums_to_about_100(con):
    r = sql.run(con, sql.FUEL_SHARE_BY_DECADE, country="India")
    assert (r.coal_pct + r.oil_pct + r.gas_pct).between(60, 100).all()  # cement is the remainder


@pytest.mark.parametrize("bad", ["DROP TABLE co2", "select 1; select 2", "delete from co2",
                                 "update co2 set co2 = 0"])
def test_readonly_box_rejects_writes(con, bad):
    with pytest.raises(ValueError):
        sql.run_readonly(con, bad)


def test_readonly_box_runs_select(con):
    r = sql.run_readonly(con, "SELECT country, MAX(co2) AS peak FROM co2 GROUP BY country", limit=5)
    assert len(r) == 5


def test_connection_usable_from_another_thread(df):
    # Regression: Streamlit shares a cached connection across session threads.
    import threading
    con = sql.connect(df)  # created in this thread
    out, errs = [], []

    def work():
        try:
            out.append(sql.run(con, sql.TOP_EMITTERS, year=2022, n=3))
            out.append(sql.run_readonly(con, "SELECT 1 AS x"))
        except Exception as e:  # noqa: BLE001
            errs.append(e)

    ts = [threading.Thread(target=work) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errs and len(out) == 8
