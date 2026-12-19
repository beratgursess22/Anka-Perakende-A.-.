"""Tahmin serisi: yalnız ``v_kontrol_aylik``, Ocak 2023 – Haziran 2025, kesintisiz 30 ay.

Sınır sabittir: ambara sonradan Temmuz 2025 ve sonrası yüklense de seri değişmez.
"""
import duckdb
import pandas as pd

FIRST_MONTH = pd.Timestamp("2023-01-01")
LAST_MONTH = pd.Timestamp("2025-06-01")
TEST_MONTHS = 6
HORIZON = 3


def months(first: pd.Timestamp, count: int) -> pd.DatetimeIndex:
    return pd.date_range(first, periods=count, freq="MS")


FORECAST_MONTHS = months(LAST_MONTH + pd.offsets.MonthBegin(1), HORIZON)


def check_series(series: pd.Series) -> pd.Series:
    expected = pd.date_range(FIRST_MONTH, LAST_MONTH, freq="MS")
    missing = expected.difference(series.index)
    if len(missing):
        raise ValueError("Seride eksik ay var: " + ", ".join(f"{m:%Y-%m}" for m in missing))
    series = series.reindex(expected)
    if not (series > 0).all():
        raise ValueError("Aylık net satış pozitif olmalı (log dönüşümü kullanılıyor)")
    return series


def load_monthly(con: duckdb.DuckDBPyConnection) -> pd.Series:
    rows = con.execute("SELECT ay, net_satis FROM v_kontrol_aylik WHERE ay BETWEEN ? AND ? ORDER BY ay",
                       [FIRST_MONTH.date(), LAST_MONTH.date()]).fetchall()
    series = pd.Series({pd.Timestamp(month): float(value) for month, value in rows},
                       dtype=float, name="net_satis")
    return check_series(series)


def split(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    """İlk 24 ay eğitim, son 6 ay geçmiş dönem testi."""
    return series.iloc[:-TEST_MONTHS], series.iloc[-TEST_MONTHS:]
