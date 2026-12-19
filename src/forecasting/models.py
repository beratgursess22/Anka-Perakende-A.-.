"""Aday modeller. Her işlev yalnız kendisine verilen eğitim serisini görür.

Yapılar test dönemi sonuçlarına bakılmadan, tek sürüm olarak sabitlenmiştir.
"""
import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

SEASON = 12
LEVEL = 0.80  # tahmin aralığı düzeyi; bu kadar kısa seride %95 anlamlı değildir


@dataclass
class Fit:
    forecast: np.ndarray
    n_params: int
    lower: np.ndarray | None = None  # modelin kendi aralığı (varsa)
    upper: np.ndarray | None = None
    converged: bool = True
    notes: list[str] = field(default_factory=list)


def _messages(caught) -> list[str]:
    return sorted({f"{w.category.__name__}: {str(w.message).splitlines()[0]}" for w in caught
                   if "frequency" not in str(w.message)})


def naive(train: pd.Series, horizon: int) -> Fit:
    return Fit(np.repeat(train.iloc[-1], horizon), 0)


def seasonal_naive(train: pd.Series, horizon: int) -> Fit:
    return Fit(np.array([train.iloc[-SEASON + h % SEASON] for h in range(horizon)]), 0)


def growth_seasonal_naive(train: pd.Series, horizon: int) -> Fit:
    """Geçen yılın aynı ayı × (son 12 ay toplamı / önceki 12 ay toplamı)."""
    growth = train.iloc[-SEASON:].sum() / train.iloc[-2 * SEASON:-SEASON].sum()
    return Fit(seasonal_naive(train, horizon).forecast * growth, 1,
               notes=[f"yıllık büyüme katsayısı {growth:.4f}"])


def _smoothing(train: pd.Series, horizon: int, seasonal: str | None, n_params: int) -> Fit:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = ExponentialSmoothing(
            train, trend="add", seasonal=seasonal, seasonal_periods=SEASON if seasonal else None,
            initialization_method="estimated").fit()
        values = np.asarray(result.forecast(horizon), dtype=float)
    converged = bool(getattr(result.mle_retvals, "success", True))
    p = result.params
    notes = [f"alpha={p['smoothing_level']:.3f}, beta={p['smoothing_trend']:.3f}"
             + (f", gamma={p['smoothing_seasonal']:.3f}" if seasonal else "")]
    return Fit(values, n_params, converged=converged, notes=notes + _messages(caught))


def holt(train: pd.Series, horizon: int) -> Fit:
    return _smoothing(train, horizon, None, 4)


def holt_winters(train: pd.Series, horizon: int) -> Fit:
    """Toplamsal eğilim, çarpımsal mevsim (ETS(M/A,A,M) ailesi)."""
    return _smoothing(train, horizon, "mul", 4 + SEASON + 1)


def sarima(train: pd.Series, horizon: int) -> Fit:
    """log seri, (p,0,q)(0,1,0)12 + sabit; p,q ∈ {0,1} yalnız eğitim verisinde AICc ile seçilir."""
    best = None
    for p, q in [(0, 0), (1, 0), (0, 1), (1, 1)]:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = SARIMAX(np.log(train), order=(p, 0, q), seasonal_order=(0, 1, 0, SEASON),
                             trend="c").fit(disp=False, maxiter=500)
        converged = bool(result.mle_retvals.get("converged", False))
        rank = (not converged, result.aicc)
        if best is None or rank < best[0]:
            best = (rank, p, q, result, converged, _messages(caught))
    _, p, q, result, converged, messages = best
    prediction = result.get_forecast(horizon)
    bounds = np.exp(np.asarray(prediction.conf_int(alpha=1 - LEVEL)))
    notes = [f"SARIMA({p},0,{q})(0,1,0)12, mevsimsel fark sonrası {len(train) - SEASON} gözlem"]
    return Fit(np.exp(np.asarray(prediction.predicted_mean)), p + q + 2, bounds[:, 0], bounds[:, 1],
               converged, notes + messages)


def _design(positions: np.ndarray, month_numbers: np.ndarray) -> np.ndarray:
    dummies = np.array([[float(m == k) for k in range(2, SEASON + 1)] for m in month_numbers])
    return np.column_stack([np.ones(len(positions)), positions, dummies])


def regression(train: pd.Series, horizon: int) -> Fit:
    """log(net satış) = sabit + doğrusal eğilim + 11 ay kuklası (OLS)."""
    positions = np.arange(len(train), dtype=float)
    result = sm.OLS(np.log(train.to_numpy()), _design(positions, train.index.month.to_numpy())).fit()
    future = pd.date_range(train.index[-1], periods=horizon + 1, freq="MS")[1:]
    frame = result.get_prediction(
        _design(positions[-1] + np.arange(1, horizon + 1), future.month.to_numpy())
    ).summary_frame(alpha=1 - LEVEL)
    note = (f"aylık eğilim %{100 * (np.exp(result.params[1]) - 1):.2f}, R²={result.rsquared:.3f}, "
            f"artık serbestlik derecesi {int(result.df_resid)}")
    return Fit(np.exp(frame["mean"].to_numpy()), SEASON + 1, np.exp(frame["obs_ci_lower"].to_numpy()),
               np.exp(frame["obs_ci_upper"].to_numpy()), notes=[note])


# ad -> (işlev, mevsimselliği temsil edebiliyor mu)
MODELS = {
    "Naive": (naive, False),
    "Seasonal Naive": (seasonal_naive, True),
    "Büyümeli Seasonal Naive": (growth_seasonal_naive, True),
    "Holt": (holt, False),
    "Holt-Winters": (holt_winters, True),
    "SARIMA": (sarima, True),
    "Regresyon (eğilim + ay)": (regression, True),
}
