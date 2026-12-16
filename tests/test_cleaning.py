"""Temizleme fonksiyonları ve 23 kalite sorununun gerçek veride doğrulanması."""
import importlib
from pathlib import Path

import pandas as pd
import pytest

from src.transform import cleaning
from src.validation.control import CONTROLS
from src.validation.export_cleaned import clean_all, net_total, reconciliation, write

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
real = pytest.mark.skipif(not (RAW / "satislar.csv").exists(), reason="ham veri yok")
REFERENCE = cleaning.load_reference()


@pytest.fixture(scope="module")
def result():
    return clean_all(RAW)


def _control(number: int, result) -> None:
    assert CONTROLS[number - 1].residual(result) == 0


@real
def test_dq01(result):
    _control(1, result)
    assert len(result.excluded["tekrar"]) == 958


@real
def test_dq02(result):
    _control(2, result)
    sales = result.tables["satislar_cleaned"]
    month_name = sales["duzeltmeler"].str.contains("tarih") & (sales["saat"] == "")
    assert month_name.sum() > 0  # saati olmayan satıra 00:00 uydurulmaz


@real
def test_dq03(result):
    _control(3, result)


@real
def test_dq04(result):
    _control(4, result)
    sales = result.tables["satislar_cleaned"]
    fixed = sales[sales["duzeltme_gerekcesi"] != ""]
    assert len(fixed) == 9 and (fixed["birim_fiyat"] != fixed["birim_fiyat_ham"]).all()


@real
def test_dq05(result):
    _control(5, result)
    assert len(result.excluded["karantina"]) == 10


@real
def test_dq06(result):
    _control(6, result)


@real
def test_dq07(result):
    _control(7, result)


@real
def test_dq08(result):
    _control(8, result)
    mapping = result.tables["musteri_esleme"]
    assert mapping["kisi_no"].nunique() == 1998
    assert len(mapping) == 2049 and mapping["musteri_no"].is_unique


@real
def test_dq09(result):
    _control(9, result)
    assert result.tables["musteriler_cleaned"]["sehir"].nunique() == 14


@real
def test_dq10(result):
    _control(10, result)


@real
def test_dq11(result):
    _control(11, result)
    # Büyük harfli kaydın düzeltilmiş adı, aynı kişinin diğer kaydındaki yazımla aynı olmalı.
    joined = result.tables["musteriler_cleaned"].merge(result.tables["musteri_esleme"], on="musteri_no")
    assert (joined.groupby("kisi_no")["ad_soyad"].nunique() == 1).all()


@real
def test_dq12(result):
    _control(12, result)


@real
def test_dq13(result):
    _control(13, result)
    assert (result.tables["musteriler_cleaned"]["telefon"] == "").sum() == 69


@real
def test_dq14(result):
    _control(14, result)


@real
def test_dq15(result):
    _control(15, result)
    assert result.tables["musteriler_cleaned"]["dogum_yili"].isna().sum() == 268


@real
def test_dq16(result):
    _control(16, result)
    assert set(result.tables["urunler_cleaned"]["kategori"]) == set(REFERENCE["kategoriler"])


@real
def test_dq17(result):
    _control(17, result)
    assert result.tables["urunler_cleaned"]["baz_maliyet_tl"].isna().sum() == 4


@real
def test_dq18(result):
    _control(18, result)


@real
def test_dq19(result):
    _control(19, result)


@real
def test_dq20(result):
    _control(20, result)
    holidays = result.tables["resmi_tatiller_cleaned"]
    day = holidays[holidays["tarih"] == "2023-04-23"].iloc[0]
    assert "Ramazan" in day["tatil_adi"] and "Egemenlik" in day["tatil_adi"]
    assert day["tatil_sayisi"] == 2 and holidays["tatil_sayisi"].sum() == 39


@real
def test_dq21(result):
    _control(21, result)


@real
def test_dq22(result):
    _control(22, result)
    branches = result.tables["subeler_cleaned"]
    assert branches.loc[branches["donem_icinde_acildi"], "sube_kodu"].tolist() == ["SB08"]


@real
def test_dq23(result):
    _control(23, result)


@real
def test_reconciliation_has_no_unexplained_rows(result):
    frame = reconciliation(result).set_index("kaynak")
    assert (frame["aciklanamayan"] == 0).all()
    assert len(result.tables["satislar_cleaned"]) == 66062
    assert str(net_total(result).quantize(cleaning.FOUR_PLACES)) == "237426473.3300"


@real
def test_export_is_reproducible_and_leaves_raw_files_untouched(result, tmp_path):
    before = {p.name: p.read_bytes() for p in RAW.iterdir() if p.is_file()}
    first = write(result, tmp_path / "a", tmp_path / "a_red")
    second = write(clean_all(RAW), tmp_path / "b", tmp_path / "b_red")
    assert [p.read_bytes() for p in first] == [p.read_bytes() for p in second]
    assert before == {p.name: p.read_bytes() for p in RAW.iterdir() if p.is_file()}


def test_every_control_points_to_an_existing_function():
    for control in CONTROLS:
        module, name = control.function.rsplit(".", 1)
        assert callable(getattr(importlib.import_module(f"src.{module}"), name))


@pytest.mark.parametrize("raw, expected", [
    ("IŞIL İNCE", "Işıl İnce"), ("GÜNEY İNŞAAT A.Ş.", "Güney İnşaat A.Ş.")])
def test_turkish_title(raw, expected):
    assert cleaning.turkish_title(raw) == expected


def test_unknown_values_are_not_guessed():
    assert cleaning.canonical("Izmir", REFERENCE["sehirler"]) == "İzmir"
    assert cleaning.canonical("Atlantis", REFERENCE["sehirler"]) is None
    assert cleaning.canonical("Ev ve Yaşam", REFERENCE["kategoriler"]) == "Ev & Yaşam"


def test_foreign_currency_is_converted_and_missing_rate_is_rejected():
    base = {"siparis_no": "A", "satir_no": "1", "islem_tipi": "SATIS", "para_birimi": "USD",
            "musteri_id": "ANONIM", "urun_kodu": "P0001", "indirim_orani": "0.10",
            "odeme_tipi": "Nakit", "birim_fiyat": "10.00", "sube_kodu": "SB01",
            "tarih": "2025-06-01 10:00:00", "_durum": "kabul", "_sube": "SB01", "_adet": 2,
            "_fiyat_duzeltilmis": 10.0, "_bicim": "iso_saatli", "_fiyat_durumu": "gecerli",
            "_seviye": "normal", "_inceleme_notu": "", "_duzeltme_gerekcesi": "",
            "_kaynak_dosya": "x.csv", "_kaynak_satir": 2}
    sales = pd.DataFrame([{**base, "_zaman": pd.Timestamp("2025-06-01")},
                          {**base, "siparis_no": "B", "_zaman": pd.Timestamp("2025-07-01")}])
    rates = pd.DataFrame({"donem": ["2025-06"], "usd_try_ortalama": ["39.2136"]})
    mapping = pd.DataFrame({"musteri_no": [], "kisi_no": []})
    kept, rejected = cleaning.clean_sales(sales, rates, mapping)
    assert str(kept.loc[0, "net_tutar_tl"]) == "705.8448"
    assert rejected["siparis_no"].tolist() == ["B"]


def test_same_day_holidays_from_updated_files_are_not_duplicated():
    frame = pd.DataFrame({"tarih": ["2025-05-01", "2025-05-01"],
                          "tatil_adi": ["Emek", "Emek"], "tur": ["Ulusal", "Ulusal"]})
    assert cleaning.clean_holidays(frame)["tatil_sayisi"].tolist() == [1]
