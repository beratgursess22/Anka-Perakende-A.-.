"""Tahmin: veri sızıntısı, tarih ayrımı, hesaplamalar, fact_tahmin ve artımlı ETL koruması."""
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pytest

import tahmin
from src.forecasting.models import MODELS, Fit
from src.forecasting.pipeline import (Candidate, backtest, metrics, run, select, stored,
                                      write_forecast)
from src.forecasting.series import FORECAST_MONTHS, load_monthly, months, split
from src.load.pipeline import run_etl
from tests.test_etl import SALES_HEADER, line

REAL = Path(__file__).resolve().parents[1] / "data" / "raw"


def synthetic(count=30) -> pd.Series:
    """Eğilim × mevsim × küçük, tekrarlanabilir gürültü."""
    index = months(pd.Timestamp("2023-01-01"), count)
    noise = np.random.default_rng(8).normal(0, 0.03, count)
    season = 1 + 0.2 * np.sin(2 * np.pi * (index.month - 1) / 12)
    return pd.Series(1000 * 1.02 ** np.arange(count) * season * np.exp(noise), index=index)


def build(path: Path, series: pd.Series) -> Path:
    con = duckdb.connect(str(path))
    con.execute("CREATE OR REPLACE TABLE kaynak (ay DATE, net_satis DECIMAL(18,4))")
    con.executemany("INSERT INTO kaynak VALUES (?, ?)",
                    [[m.date(), round(float(v), 4)] for m, v in series.items()])
    con.execute("CREATE OR REPLACE VIEW v_kontrol_aylik AS SELECT * FROM kaynak")
    con.close()
    return path


def read(path: Path):
    con = duckdb.connect(str(path), read_only=True)
    try:
        return stored(con)
    finally:
        con.close()


def test_series_is_thirty_months_split_24_and_6(tmp_path):
    later = synthetic(34)  # Temmuz–Ekim 2025 de ambarda
    con = duckdb.connect(str(build(tmp_path / "a.duckdb", later)))
    series = load_monthly(con)
    train, test = split(series)
    assert (len(series), len(train), len(test)) == (30, 24, 6)
    assert train.index[-1] == pd.Timestamp("2024-12-01")
    assert (test.index[0], test.index[-1]) == (pd.Timestamp("2025-01-01"), pd.Timestamp("2025-06-01"))
    assert list(FORECAST_MONTHS.strftime("%Y-%m")) == ["2025-07", "2025-08", "2025-09"]


def test_missing_month_is_an_error(tmp_path):
    con = duckdb.connect(str(build(tmp_path / "a.duckdb", synthetic().drop(pd.Timestamp("2024-05-01")))))
    with pytest.raises(ValueError, match="2024-05"):
        load_monthly(con)


def test_test_months_never_reach_training():
    series = synthetic()
    changed = series.copy()
    changed.iloc[-6:] *= 7
    for before, after in zip(backtest(series), backtest(changed)):
        np.testing.assert_allclose(before.fit.forecast, after.fit.forecast, err_msg=before.name)


def test_metrics_by_hand():
    result = metrics(np.array([100.0, 300.0]), np.array([110.0, 270.0]))
    assert result["mae"] == 20 and result["rmse"] == pytest.approx(np.sqrt(500))
    assert result["mape"] == pytest.approx(10) and result["wape"] == pytest.approx(10)
    assert result["yanlilik"] == pytest.approx(-5)


def test_growth_seasonal_naive_by_hand():
    train = pd.Series([100.0] * 12 + [150.0] * 12, index=months(pd.Timestamp("2023-01-01"), 24))
    fit = MODELS["Büyümeli Seasonal Naive"][0](train, 3)
    np.testing.assert_allclose(fit.forecast, [225.0] * 3)


def candidate(name, wape, params, eligible=True):
    scores = {"wape": wape, "mape": wape}
    return Candidate(name, Fit(np.ones(6), params), scores, eligible)


def test_selection_rule():
    assert select([candidate("mevsimsiz", 1, 0, False), candidate("a", 10, 5), candidate("b", 12, 1)]).name == "a"
    assert select([candidate("a", 10, 5), candidate("b", 10.9, 1)]).name == "b"  # 1 puan içinde: sade olan
    with pytest.raises(ValueError):
        select([candidate("x", 1, 0, False)])


def test_forecast_is_written_once_and_ignores_later_months(tmp_path):
    path = build(tmp_path / "a.duckdb", synthetic())
    assert tahmin.main(["--ambar", str(path)]) == 0
    first = read(path)
    assert [r[0] for r in first] == [date(2025, 7, 1), date(2025, 8, 1), date(2025, 9, 1)]
    assert all(low <= value <= high for _, value, low, high, _ in first)
    con = duckdb.connect(str(path), read_only=True)
    meta = con.execute("SELECT DISTINCT egitim_son_ayi, test_mape FROM fact_tahmin").fetchall()
    con.close()
    expected = run(synthetic()).chosen.scores["mape"]
    assert meta[0][0] == date(2025, 6, 1) and float(meta[0][1]) == pytest.approx(expected, abs=1e-3)

    later = synthetic(34)
    later.iloc[30:] *= 5  # Temmuz gerçekleşeni sonradan geldi
    con = duckdb.connect(str(path))
    con.execute("DELETE FROM kaynak")
    con.close()
    build(path, later)
    assert tahmin.main(["--ambar", str(path)]) == 0 and read(path) == first
    assert tahmin.main(["--ambar", str(path), "--yeniden"]) == 0 and read(path) == first


def test_failure_leaves_the_table_unchanged(tmp_path, capsys):
    path = build(tmp_path / "a.duckdb", synthetic())
    write_forecast(path)
    first = read(path)
    build(path, synthetic().iloc[1:])  # eksik ay
    assert tahmin.main(["--ambar", str(path), "--yeniden"]) == 1
    assert read(path) == first
    assert tahmin.main(["--ambar", str(tmp_path / "yok.duckdb")]) == 1
    assert not (tmp_path / "yok.duckdb").exists()


@pytest.mark.skipif(not (REAL / "satislar.csv").exists(), reason="ham veri yok")
def test_real_forecast_survives_incremental_july_load(tmp_path):
    warehouse = tmp_path / "ambar.duckdb"
    run_etl(REAL, warehouse)
    write_forecast(warehouse)
    first = read(warehouse)
    con = duckdb.connect(str(warehouse), read_only=True)
    branch, product = con.execute("SELECT (SELECT min(sube_kodu) FROM dim_sube), "
                                  "(SELECT min(urun_kodu) FROM dim_urun)").fetchone()
    con.close()
    july = tmp_path / "temmuz"
    july.mkdir()
    sale = line("TEMMUZ1", branch=branch, product=product, customer="ANONIM", qty=2, price="5000.00",
                when="2025-07-05 10:00:00")
    (july / "satislar_2025_07.csv").write_text(f"{SALES_HEADER}\n{sale}\n", encoding="utf-8")
    assert run_etl(july, warehouse).added_rows == 1
    assert read(warehouse) == first
    write_forecast(warehouse)
    assert read(warehouse) == first
    write_forecast(warehouse, overwrite=True)
    assert read(warehouse) == first
