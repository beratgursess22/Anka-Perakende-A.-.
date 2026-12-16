"""Sütun düzeyinde profil çıkarır."""
import pandas as pd

from src.transform.masking import mask_email, mask_phone
from src.transform.normalize import parse_date

# Örnek değeri depoya giren sözlükte maskelenen sütunlar.
MASKS = {"iletisim.eposta": mask_email, "iletisim.telefon": mask_phone,
         "ad_soyad": lambda _: "(gizlendi)"}


def _missing(series: pd.Series) -> int:
    return int((series.isna() | (series.astype(str).str.strip() == "")).sum())


def _logical_type(values: pd.Series) -> str:
    if values.empty:
        return "boş"
    text = values.astype(str)
    if pd.api.types.is_datetime64_any_dtype(values):
        return "tarih"
    if text.str.fullmatch(r"-?\d+").all():
        return "tamsayı"
    if pd.to_numeric(text, errors="coerce").notna().all():
        return "ondalık"
    if text.map(lambda v: parse_date(v) is not None).all():
        return "tarih (metin)"
    return "metin"


def _date_range(values: pd.Series) -> str:
    if pd.api.types.is_datetime64_any_dtype(values):
        dates = list(values)
    else:
        parsed = [parse_date(str(v)) for v in values]
        if not parsed or any(p is None for p in parsed):
            return ""
        dates = [p[0] for p in parsed]
    return f"{min(dates):%Y-%m-%d} → {max(dates):%Y-%m-%d}" if dates else ""


def profile(frame: pd.DataFrame) -> list[dict]:
    """``_`` ile başlayan yardımcı sütunlar profile alınmaz."""
    rows = []
    for column in (c for c in frame.columns if not str(c).startswith("_")):
        series = frame[column]
        present = series[series.notna() & (series.astype(str).str.strip() != "")]
        rows.append({
            "column": column,
            "type": _logical_type(present),
            "missing": _missing(series),
            "unique": int(present.astype(str).nunique()),
            "date_range": _date_range(present),
            "example": MASKS.get(column, str)(str(present.iloc[0])) if len(present) else "",
        })
    return rows
