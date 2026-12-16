"""Kalite tablosundaki sayıların Grup 08 ham verisiyle tutarlılığı."""
from pathlib import Path

import pytest

from src.transform.entity_resolution import build_customer_map
from src.validation.audit import (monthly_audit, quarantine_records, raw_columns,
                                  reconciliation)
from src.validation.dataset import load_dataset
from src.validation.quality_checks import clean_checks
from src.validation.quarantine import accepted

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
pytestmark = pytest.mark.skipif(not (RAW / "satislar.csv").exists(), reason="ham veri yok")


@pytest.fixture(scope="module")
def data():
    return load_dataset(RAW)


def test_every_row_is_parsed(data):
    assert data.sales["_zaman"].notna().all()
    assert data.sales["_sube"].notna().all()


def test_known_problem_counts(data):
    s = data.sales
    assert len(s) == 67030
    assert int(s["_tekrar"].sum()) == 958
    assert int((s["_adet"] == 999).sum()) == 10
    assert int((s["_fiyat_orani"] > 10).sum()) == 9
    assert data.customers["_kisi"].nunique() == 1998
    assert int((s["_fiyat_durumu"] == "duzeltildi").sum()) == 9
    assert int((s["_fiyat_durumu"] == "dogrulanamadi").sum()) == 0


def test_customer_map_keeps_every_crm_number(data):
    mapping = build_customer_map(data.customers)
    assert sorted(mapping["musteri_no"]) == sorted(data.customers["_no"])
    assert (mapping["eslesme_durumu"] == "inceleme").sum() == 0


def test_investigated_checks_are_clean(data):
    assert [c for c in clean_checks(data) if c[1]] == []


def test_reconciliation_and_quarantine(data):
    row = reconciliation(data.sales)[["okunan", "tekrar", "reddedildi", "karantina", "kabul"]].sum()
    assert row.tolist() == [67030, 958, 0, 10, 66062]
    records = quarantine_records(data.sales)
    assert len(records) == 10 and set(records["adet"]) == {"999"}
    assert set(raw_columns(data.sales)) <= set(records.columns)
    monthly = monthly_audit(data.sales)
    assert round(monthly["fark"].sum(), 2) == 8373727.89
    assert round(accepted(data.sales)["_net_duzeltilmis"].sum(), 2) == 237426473.33
