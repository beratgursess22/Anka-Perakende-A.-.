"""Keşifsel analiz: eğilim, mevsim, aykırı değer, durağanlık, yeni şube ve karantina etkisi."""
import json
import tempfile
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import seasonal_decompose
from statsmodels.tsa.stattools import acf, adfuller, kpss

from src.forecasting.models import _design
from src.forecasting.series import FIRST_MONTH, LAST_MONTH, load_monthly
from src.load.pipeline import run_etl
from src.validation.quarantine import DEFAULT_RULES

OUTLIER_Z = 3.5


def yearly(series: pd.Series) -> pd.DataFrame:
    """Yıl toplamları ve aynı aylara göre yıllık büyüme."""
    rows = []
    for year in sorted(set(series.index.year)):
        current = series[series.index.year == year]
        previous = series[(series.index.year == year - 1) & series.index.month.isin(current.index.month)]
        rows.append({"yil": year, "ay_sayisi": len(current), "toplam": current.sum(),
                     "buyume_yuzde": 100 * (current.sum() / previous.sum() - 1) if len(previous) else None})
    return pd.DataFrame(rows)


def seasonal_indices(series: pd.Series) -> pd.Series:
    """Çarpımsal ayrıştırmanın ay katsayıları (1 = ortalama ay)."""
    parts = seasonal_decompose(series, model="multiplicative", period=12)
    return parts.seasonal.groupby(parts.seasonal.index.month).first()


def outliers(series: pd.Series) -> pd.DataFrame:
    """log eğilim + ay kuklası regresyonunun artıklarında sağlam (MAD) z puanı."""
    design = _design(np.arange(len(series), dtype=float), series.index.month.to_numpy())
    log = np.log(series.to_numpy())
    residual = log - design @ np.linalg.lstsq(design, log, rcond=None)[0]
    centred = residual - np.median(residual)
    score = 0.6745 * centred / np.median(np.abs(centred))
    return pd.DataFrame({"artik_yuzde": 100 * (np.exp(residual) - 1), "z": score}, index=series.index)


def stationarity(series: pd.Series) -> pd.DataFrame:
    log = np.log(series)
    forms = {"log düzey": log, "log birinci fark": log.diff(), "log mevsimsel fark (12)": log.diff(12)}
    rows = []
    for name, values in forms.items():
        values = values.dropna()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # KPSS tablo sınırı uyarısı
            rows.append({"seri": name, "gozlem": len(values), "adf_p": adfuller(values, maxlag=3)[1],
                         "kpss_p": kpss(values, regression="c", nlags="auto")[1]})
    return pd.DataFrame(rows)


def autocorrelation(series: pd.Series, lags: int = 13) -> np.ndarray:
    return acf(np.log(series), nlags=lags)[1:]


def branches(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Ay × şube net satış (tahmin döneminin sınırları içinde)."""
    frame = con.execute("SELECT ay, sube_kodu, net_satis FROM v_kontrol_sube_ay WHERE ay BETWEEN ? AND ?",
                        [FIRST_MONTH.date(), LAST_MONTH.date()]).df()
    frame["ay"] = pd.to_datetime(frame["ay"])
    return frame.pivot(index="ay", columns="sube_kodu", values="net_satis").astype(float).sort_index()


def openings(con: duckdb.DuckDBPyConnection) -> dict[str, pd.Timestamp]:
    rows = con.execute("SELECT sube_kodu, acilis_tarihi FROM dim_sube").fetchall()
    return {code: pd.Timestamp(date) for code, date in rows if date is not None}


def new_branches(by_branch: pd.DataFrame, opened: dict[str, pd.Timestamp]) -> list[str]:
    """Seri başladıktan sonra açılan şubeler."""
    return [code for code in by_branch.columns if code in opened and opened[code] > FIRST_MONTH]


def quarantine_included(input_dir: Path) -> pd.Series:
    """Karantinadaki satırlar kabul edilseydi aylık seri (K1; geçici ambarda)."""
    rules = json.loads(DEFAULT_RULES.read_text(encoding="utf-8"))
    rules["miktar"]["karantina"]["eylem"] = "kabul"
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "kural.json"
        path.write_text(json.dumps(rules, ensure_ascii=False), encoding="utf-8")
        warehouse = Path(folder) / "karantina_dahil.duckdb"
        run_etl(input_dir, warehouse, path)
        con = duckdb.connect(str(warehouse), read_only=True)
        try:
            return load_monthly(con)
        finally:
            con.close()
