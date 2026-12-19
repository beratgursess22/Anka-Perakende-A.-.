"""cevaplar.json üretimi: şablon yapısı, tek kaynak ve gerçek veriyle tutarlılık."""
import json
from pathlib import Path

import duckdb
import pytest

from src.analytics import answers
from src.load.pipeline import run_etl
from tests.warehouse_helpers import sale, warehouse

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


def shape(value):
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    return type(value).__name__


def filled():
    con = warehouse()
    con.execute("UPDATE dim_tarih SET resmi_tatil = TRUE, tatil_sayisi = 1 WHERE tarih = '2024-01-01'")
    sale(con, order="A", day="2023-05-01", price="100.00")
    first = sale(con, order="B", day="2024-05-01", price="150.00", qty=2)
    sale(con, order="B", kind="IADE", day="2024-05-02", price="150.00", original=first)
    sale(con, order="C", day="2024-01-01", price="80.00", customer=2, crm=20)
    return con


def test_output_has_the_template_structure():
    result = answers.compute(filled())
    assert list(result) == ["grup", "s1", "s2", "s3", "s4", "s5", "s6"]
    assert result["grup"] == 8 and result["s2"] == {"kategori": "Giyim", "artis_yuzde": 50.0}
    template = RAW / "cevaplar_sablon.json"
    if template.exists():
        assert shape(result) == shape(json.loads(template.read_text(encoding="utf-8")))


def test_values_follow_the_data_and_empty_warehouse_is_an_error():
    con = filled()
    before = answers.compute(con)
    sale(con, order="D", day="2024-06-01", price="500.00", branch=2)
    assert answers.compute(con)["s1"] != before["s1"]
    with pytest.raises(ValueError):
        answers.compute(warehouse())


def test_document_shows_both_measures_for_question_two():
    con = filled()
    text = answers.document(con, answers.compute(con))
    assert "Alternatif ölçüt (TL artışı)" in text and "artis_tl" in text


@pytest.mark.skipif(not (RAW / "satislar.csv").exists(), reason="ham veri yok")
def test_committed_answers_match_a_fresh_warehouse_from_raw_data(tmp_path):
    run_etl(RAW, tmp_path / "a.duckdb")
    con = duckdb.connect(str(tmp_path / "a.duckdb"), read_only=True)
    result = answers.compute(con)
    con.close()
    assert result == json.loads((ROOT / "cevaplar.json").read_text(encoding="utf-8"))
