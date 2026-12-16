"""Parasal alanlar için önerilen DECIMAL tiplerinin DuckDB'de sınanması."""
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from src.validation.dataset import load_dataset
from src.validation.quarantine import accepted

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def test_duckdb_rounds_decimal_half_away_from_zero():
    row = duckdb.sql("SELECT round(2.345::DECIMAL(18,6), 2), round(-2.345::DECIMAL(18,6), 2)")
    assert row.fetchone() == (Decimal("2.35"), Decimal("-2.35"))


@pytest.mark.skipif(not (RAW / "satislar.csv").exists(), reason="ham veri yok")
def test_exact_decimal_total_matches_reported_total():
    rows = accepted(load_dataset(RAW).sales)
    lines = rows.assign(
        isaret=rows["islem_tipi"].map({"SATIS": 1, "IADE": -1}),
        fiyat=rows["_fiyat_duzeltilmis"].map("{:.2f}".format),
    )[["isaret", "adet", "fiyat", "indirim_orani"]]
    connection = duckdb.connect()
    connection.register("satir", lines)
    total, kind = connection.execute("""
        SELECT sum(t), typeof(sum(t)) FROM (
            SELECT (isaret * adet::INTEGER * fiyat::DECIMAL(18,6)
                    * (1 - indirim_orani::DECIMAL(5,4)))::DECIMAL(18,4) AS t
            FROM satir)""").fetchone()
    assert kind == "DECIMAL(38,4)"
    assert total.quantize(Decimal("0.01")) == Decimal("237426473.33")
