"""Şema: kurulum, yeniden çalıştırma, anahtarlar, kısıtlar (sentetik veri, bellek içi)."""
import re
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

from tests.warehouse_helpers import empty_warehouse, insert, sale, script, warehouse

TABLES = {"fact_satis", "dim_tarih", "dim_urun", "dim_musteri", "dim_sube", "musteri_esleme",
          "ref_kur", "ref_tatil", "etl_calistirma", "etl_kaynak_dosya", "etl_mutabakat",
          "etl_red", "etl_cakisma", "etl_duzeltme", "etl_uyari"}


def count(con, table):
    return con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_schema_creates_expected_tables_and_no_forecast_table():
    con = empty_warehouse()
    names = {r[0] for r in con.execute("SELECT table_name FROM duckdb_tables()").fetchall()}
    assert names == TABLES
    assert count(con, "dim_musteri") == 2  # anonim ve bilinmeyen


def test_rerunning_scripts_keeps_data_and_forecasts():
    con = warehouse()
    sale(con)
    con.execute(script("tahmin_schema.sql"))
    insert(con, "fact_tahmin", ay="2025-07-01", tahmin=Decimal("5.00"), model="deneme",
           egitim_son_ayi="2025-06-01")
    before = {t: count(con, t) for t in TABLES | {"fact_tahmin"}}
    for name in ("schema.sql", "views.sql", "schema.sql", "views.sql"):
        con.execute(script(name))
    assert before == {t: count(con, t) for t in before}


def test_etl_scripts_never_mention_the_forecast_table_or_destroy_data():
    for name in ("schema.sql", "views.sql"):
        code = re.sub(r"--.*", "", script(name)).lower()
        assert "fact_tahmin" not in code
        assert not re.search(r"\b(drop|truncate|delete)\b|replace table", code)


def test_primary_key_and_natural_key_are_unique():
    con = warehouse()
    with pytest.raises(duckdb.ConstraintException):
        insert(con, "dim_urun", urun_key=9, urun_kodu="P0001", urun_adi="x", kategori="Giyim")
    with pytest.raises(duckdb.ConstraintException):
        insert(con, "musteri_esleme", musteri_no=10, musteri_key=2, eslesme_durumu="tekil")


@pytest.mark.parametrize("column", ["urun_key", "sube_key", "musteri_key", "dosya_key", "tarih_key"])
def test_fact_foreign_keys_are_enforced(column):
    con = warehouse()
    sale(con)
    with pytest.raises(duckdb.ConstraintException):
        con.execute(f"UPDATE fact_satis SET {column} = 999")


def test_one_sale_per_line_but_several_partial_returns():
    con = warehouse()
    key = sale(con, qty=5)
    with pytest.raises(duckdb.ConstraintException):
        sale(con, qty=4)
    for _ in range(2):  # aynı anda, aynı adet: veri tabanı kısıtı engellemez
        sale(con, kind="IADE", qty=2, original=key)
    assert count(con, "fact_satis") == 3
    total = con.execute("SELECT sum(net_tutar_tl) FROM fact_satis").fetchone()[0]
    assert total == Decimal("100.0000")
    assert count(con, "v_kalite_iade_bagi") == 0 and count(con, "v_kalite_iade_asimi") == 0


def test_returns_must_be_negative_and_linked():
    con = warehouse()
    key = sale(con)
    for bad in [dict(original=None), dict(original=key, net_tutar_tl=Decimal("100.0000"))]:
        with pytest.raises(duckdb.ConstraintException):
            sale(con, kind="IADE", **bad)


@pytest.mark.parametrize("bad", [
    dict(qty=0), dict(qty=-1), dict(discount="1.50"), dict(kind="XYZ", original=1),
    dict(crm=None), dict(customer=-1), dict(net_tutar_tl=Decimal("999.0000")),
    dict(kur=Decimal("2"))])
def test_invalid_rows_are_refused(bad):
    with pytest.raises(duckdb.ConstraintException):
        sale(warehouse(), **bad)


def test_anonymous_and_unknown_customers_stay_apart():
    con = warehouse()
    sale(con, order="A", customer=-1, crm=None)
    sale(con, order="B", customer=-2, crm=999999)
    kinds = con.execute("SELECT uye_turu FROM fact_satis JOIN dim_musteri USING (musteri_key) "
                        "ORDER BY siparis_no").fetchall()
    assert kinds == [("ANONIM",), ("BILINMEYEN",)]


def test_late_customer_can_be_relinked_even_when_the_sale_has_a_return():
    con = warehouse()
    key = sale(con, customer=-2, crm=30)
    sale(con, kind="IADE", customer=-2, crm=30, original=key)
    insert(con, "dim_musteri", musteri_key=3, kisi_no=30, uye_turu="KAYITLI")
    con.execute("UPDATE fact_satis SET musteri_key = 3 WHERE crm_musteri_no = 30")
    assert con.execute("SELECT count(*) FROM fact_satis WHERE musteri_key = 3").fetchone()[0] == 2


def test_dimension_updates_work_while_facts_reference_them():
    con = warehouse()
    sale(con)
    con.execute("UPDATE dim_urun SET urun_adi = 'Yeni ad', kategori = 'Kozmetik' WHERE urun_key = 1")
    con.execute("INSERT INTO dim_sube (sube_kodu, sube_adi, sehir) VALUES ('SB01', 'Alsancak', 'İzmir') "
                "ON CONFLICT (sube_kodu) DO UPDATE SET sube_adi = excluded.sube_adi")
    assert con.execute("SELECT sube_adi FROM dim_sube WHERE sube_key = 1").fetchone() == ("Alsancak",)


def test_money_keeps_four_decimals():
    con = warehouse()
    for n in range(3):
        sale(con, order=f"O{n}", qty=3, price="36.90", discount="0.05")
    total = con.execute("SELECT sum(net_tutar_tl) FROM fact_satis").fetchone()[0]
    assert total == Decimal("315.4950")


def test_audit_tables_reject_silent_loss_and_duplicate_records():
    con = warehouse()
    with pytest.raises(duckdb.ConstraintException):
        insert(con, "etl_mutabakat", calistirma_key=1, dosya_key=1, okunan=5, kabul=3,
               zaten_yuklu=0, tekrar=0, cakisma=0, reddedilen=0, karantina=1)
    red = dict(durum="reddedildi", kural_id="E1", gerekce="satış yok", icerik_ozeti="x",
               dosya_key=1, kaynak_satir=2)
    insert(con, "etl_red", **red)
    conflict = dict(satis_key=1, orijinal_kayit='{"adet": 1}', yeni_kayit='{"adet": 2}',
                    farkli_alanlar="adet", orijinal_dosya_key=1, orijinal_satir=2,
                    yeni_dosya_key=1, yeni_satir=3, yeni_icerik_ozeti="y", gerekce="farklı adet")
    insert(con, "etl_cakisma", **conflict)
    for table, row in [("etl_red", red), ("etl_cakisma", conflict)]:
        with pytest.raises(duckdb.ConstraintException):
            insert(con, table, **row)


def test_accepted_fact_can_be_corrected_while_a_conflict_points_to_it():
    con = warehouse()
    key = sale(con, qty=2)
    insert(con, "etl_cakisma", satis_key=key, orijinal_kayit="{}", yeni_kayit="{}",
           farkli_alanlar="adet", orijinal_dosya_key=1, orijinal_satir=2, yeni_dosya_key=1,
           yeni_satir=3, yeni_icerik_ozeti="y", gerekce="farklı adet")
    con.execute("UPDATE fact_satis SET adet = 3, net_tutar_tl = 300 WHERE satis_key = ?", [key])
    con.execute("UPDATE etl_cakisma SET durum = 'uygulandi'")


def test_calendar_is_continuous_and_double_holiday_does_not_duplicate_sales():
    con = warehouse()
    days, first, last = con.execute(
        "SELECT count(*), min(tarih), max(tarih) FROM dim_tarih").fetchone()
    assert days == (last - first).days + 1
    for name, kind in [("Bayram", "Dini"), ("Çocuk Bayramı", "Ulusal")]:
        insert(con, "ref_tatil", tarih="2024-04-23", tatil_adi=name, tur=kind)
    con.execute("UPDATE dim_tarih SET resmi_tatil = TRUE, tatil_adi = v.tatil_adi, "
                "tatil_turu = v.tatil_turu, tatil_sayisi = v.tatil_sayisi "
                "FROM v_tatil_gunluk v WHERE dim_tarih.tarih = v.tarih")
    sale(con, day="2024-04-23")
    joined = con.execute("SELECT count(*), max(tatil_sayisi) FROM fact_satis "
                         "JOIN dim_tarih USING (tarih_key)").fetchone()
    assert joined == (1, 2)


def test_every_column_is_documented():
    model = (Path(__file__).resolve().parents[1] / "docs" / "data_model.md").read_text("utf-8")
    con = empty_warehouse()
    con.execute(script("tahmin_schema.sql"))
    for table, column in con.execute(
            "SELECT c.table_name, c.column_name FROM duckdb_columns() c "
            "JOIN duckdb_tables() t USING (table_name)").fetchall():
        section = model.split(f"### `{table}`")[1].split("\n### ")[0]
        assert f"| `{column}` |" in section, f"{table}.{column}"
