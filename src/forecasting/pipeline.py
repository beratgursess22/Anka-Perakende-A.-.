"""Geçmiş dönem testi, model seçimi, nihai tahmin ve ``fact_tahmin`` yazımı."""
from dataclasses import dataclass
from pathlib import Path
from statistics import NormalDist

import duckdb
import numpy as np
import pandas as pd

from src.forecasting.models import LEVEL, MODELS, Fit
from src.forecasting.series import FORECAST_MONTHS, HORIZON, LAST_MONTH, load_monthly, split

SCHEMA = Path(__file__).resolve().parents[2] / "sql" / "tahmin_schema.sql"
TIE_POINTS = 1.0
SELECTION_RULE = (
    "1) Mevsimselliği temsil edemeyen (Naive, Holt), yakınsamayan ya da pozitif/sonlu tahmin "
    "üretmeyen modeller seçilemez; yalnız kıyas için raporlanır. 2) Kalanlar arasında "
    f"Ocak–Haziran 2025 WAPE değeri en düşük olan seçilir. 3) En iyiye {TIE_POINTS:g} puan içinde "
    "kalanlar eşit sayılır; bunlardan parametre sayısı az olan, o da eşitse MAPE değeri düşük olan seçilir."
)


def metrics(actual: np.ndarray, forecast: np.ndarray) -> dict[str, float]:
    error = np.asarray(forecast, dtype=float) - np.asarray(actual, dtype=float)
    actual = np.asarray(actual, dtype=float)
    return {"mae": float(np.mean(np.abs(error))),
            "rmse": float(np.sqrt(np.mean(error ** 2))),
            "mape": float(100 * np.mean(np.abs(error) / np.abs(actual))),
            "wape": float(100 * np.sum(np.abs(error)) / np.sum(np.abs(actual))),
            "yanlilik": float(100 * np.sum(error) / np.sum(actual))}


@dataclass
class Candidate:
    name: str
    fit: Fit
    scores: dict[str, float]
    eligible: bool


def backtest(series: pd.Series) -> list[Candidate]:
    train, test = split(series)
    candidates = []
    for name, (function, seasonal) in MODELS.items():
        fit = function(train, len(test))
        usable = bool(np.all(np.isfinite(fit.forecast)) and np.all(fit.forecast > 0))
        scores = metrics(test.to_numpy(), fit.forecast)
        candidates.append(Candidate(name, fit, scores, seasonal and fit.converged and usable))
    return candidates


def select(candidates: list[Candidate]) -> Candidate:
    eligible = [c for c in candidates if c.eligible]
    if not eligible:
        raise ValueError("Seçilebilir model yok: hiçbir mevsimsel model güvenilir sonuç üretmedi")
    best = min(c.scores["wape"] for c in eligible)
    close = [c for c in eligible if c.scores["wape"] <= best + TIE_POINTS]
    return min(close, key=lambda c: (c.fit.n_params, c.scores["mape"]))


def final_forecast(series: pd.Series, chosen: Candidate) -> tuple[pd.DataFrame, str, Fit]:
    """Seçilen modeli 30 ayın tamamıyla yeniden kurar."""
    fit = MODELS[chosen.name][0](series, HORIZON)
    if not fit.converged or not np.all(np.isfinite(fit.forecast)) or not np.all(fit.forecast > 0):
        raise ValueError(f"{chosen.name}: 30 aylık yeniden eğitim güvenilir sonuç vermedi: {fit.notes}")
    if fit.lower is None:
        _, test = split(series)
        relative = chosen.fit.forecast / test.to_numpy() - 1
        half = NormalDist().inv_cdf(0.5 + LEVEL / 2) * float(np.sqrt(np.mean(relative ** 2)))
        lower, upper = fit.forecast * max(0.0, 1 - half), fit.forecast * (1 + half)
        method = "geçmiş dönem testinin göreli RMS hatasından (yaklaşık, ampirik)"
    else:
        lower, upper, method = fit.lower, fit.upper, "modelin kendi tahmin aralığı"
    table = pd.DataFrame({"tahmin": fit.forecast, "alt_sinir": lower, "ust_sinir": upper},
                         index=FORECAST_MONTHS)
    return table, method, fit


@dataclass
class Result:
    series: pd.Series
    candidates: list[Candidate]
    chosen: Candidate
    forecast: pd.DataFrame
    interval_method: str
    final_fit: Fit


def run(series: pd.Series) -> Result:
    candidates = backtest(series)
    chosen = select(candidates)
    table, method, fit = final_forecast(series, chosen)
    return Result(series, candidates, chosen, table, method, fit)


def stored(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    return con.execute("SELECT ay, tahmin, alt_sinir, ust_sinir, model FROM fact_tahmin ORDER BY ay").fetchall()


def write_forecast(warehouse: Path | str, overwrite: bool = False) -> tuple[list[tuple], Result | None]:
    """``fact_tahmin``'i yazar. Üç ayın tahmini zaten varsa ``overwrite`` olmadan değiştirmez."""
    if not Path(warehouse).is_file():
        raise FileNotFoundError(f"Ambar bulunamadı: {warehouse}")
    con = duckdb.connect(str(warehouse))
    try:
        con.execute(SCHEMA.read_text(encoding="utf-8"))
        wanted = [m.date() for m in FORECAST_MONTHS]
        present = con.execute("SELECT count(*) FROM fact_tahmin WHERE ay IN (?, ?, ?)", wanted).fetchone()[0]
        if present == HORIZON and not overwrite:
            return stored(con), None
        result = run(load_monthly(con))
        con.begin()
        try:
            con.execute("DELETE FROM fact_tahmin")
            for month, row in result.forecast.iterrows():
                con.execute(
                    "INSERT INTO fact_tahmin (ay, tahmin, alt_sinir, ust_sinir, model, egitim_son_ayi, test_mape) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [month.date(), round(float(row["tahmin"]), 2), round(float(row["alt_sinir"]), 2),
                     round(float(row["ust_sinir"]), 2), result.chosen.name, LAST_MONTH.date(),
                     round(result.chosen.scores["mape"], 4)])
            con.commit()
        except Exception:
            con.rollback()
            raise
        return stored(con), result
    finally:
        con.close()
