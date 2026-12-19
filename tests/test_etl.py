"""ETL entegrasyon testleri: sentetik veriyle tam koşu (dosyadan ambara)."""
import json
from decimal import Decimal

import duckdb
import pandas as pd
import pytest

import etl
from src.load import pipeline
from src.load.corrections import correct_rate, decide_conflict
from src.load.pipeline import run_etl

SALES_HEADER = ("siparis_no,satir_no,tarih,sube_kodu,musteri_id,urun_kodu,islem_tipi,adet,"
                "birim_fiyat,para_birimi,indirim_orani,odeme_tipi")


def line(order="S1", row=1, when="2025-06-02 10:00:00", branch="SB01", customer="1",
         product="P1", kind="SATIS", qty=1, price="100.00", currency="TRY", discount="0"):
    return (f"{order},{row},{when},{branch},{customer},{product},{kind},{qty},{price},"
            f"{currency},{discount},NAKIT")


def person(number, name="Ali Veli", mail=None):
    return {"musteri_no": f"MUS-{number:06d}", "ad_soyad": name, "segment": "Bireysel",
            "kayit_tarihi": "2024-01-01", "dogum_yili": 1990, "cinsiyet": "E",
            "iletisim": {"eposta": mail or f"k{number}@ornek.com", "telefon": f"05320000{number:03d}"},
            "adres": {"sehir": "İzmir", "ulke": "TR"}}


class Project:
    def __init__(self, root):
        self.raw, self.db = root / "ham", root / "ambar.duckdb"
        self.raw.mkdir()
        self.root = root
        self.customers("musteriler.jsonl", [person(1), person(2, "Ayşe Kaya")])
        self.products("urunler_subeler.xlsx", ["P1"], branches=["SB01"])
        self.csv("doviz_kurlari.csv", "donem,usd_try_ortalama", ["2025-06,40.0000"])
        self.csv("resmi_tatiller.csv", "tarih,tatil_adi,tur", ["2025-06-06,Bayram,dini"])

    def csv(self, name, header, rows):
        (self.raw / name).write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")

    def sales(self, rows, name="satislar.csv"):
        self.csv(name, SALES_HEADER, rows)

    def customers(self, name, records):
        (self.raw / name).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records),
                                     encoding="utf-8")

    def products(self, name, codes, branches=None):
        with pd.ExcelWriter(self.raw / name) as book:
            pd.DataFrame([{"urun_kodu": c, "urun_adi": f"Ürün {c}", "kategori": "Elektronik",
                           "alt_kategori": "x", "marka": "m", "baz_fiyat_tl": 100,
                           "baz_maliyet_tl": 60, "lansman_tarihi": "2024-01-01",
                           "durum": "aktif"} for c in codes]).to_excel(
                book, sheet_name="Urunler", index=False)
            if branches:
                pd.DataFrame([{"sube_kodu": c, "sube_adi": f"Şube {c}", "sehir": "İzmir",
                               "ilce": "Konak", "bolge": "Ege", "acilis_tarihi": "2020-01-01"}
                              for c in branches]).to_excel(book, sheet_name="Subeler", index=False)

    def run(self):
        return run_etl(self.raw, self.db)

    def query(self, sql):
        con = duckdb.connect(str(self.db), read_only=True)
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()

    def state(self):
        return (self.query("SELECT count(*), sum(net_tutar_tl) FROM fact_satis")[0],
                self.query("SELECT count(*) FROM dim_musteri")[0],
                self.query("SELECT durum, cozum_durumu, count(*) FROM etl_red GROUP BY ALL ORDER BY ALL"),
                self.query("SELECT count(*) FROM etl_cakisma")[0],
                self.query("SELECT count(*) FROM etl_duzeltme")[0])

    def rejected(self):
        return self.query("SELECT siparis_no, kural_id, cozum_durumu FROM etl_red ORDER BY red_key")


@pytest.fixture
def project(tmp_path):
    return Project(tmp_path)


BASE = [line("S1", qty=3), line("S1", row=2, customer="ANONIM", price="50.00"),
        line("S1", kind="IADE", when="2025-06-03 09:00:00"),
        line("S2", customer="2", currency="USD", price="10.00"),
        line("S3", qty=999), line("S1", qty=3)]


def test_first_load_fills_warehouse_and_reconciles(project):
    project.sales(BASE)
    summary = project.run()
    assert summary.added_rows == 4
    row = summary.reconciliation.iloc[0]
    assert (row.okunan, row.kabul, row.tekrar, row.karantina) == (6, 4, 1, 1)
    # 300 + 50 - 100 + 10*40
    assert project.query("SELECT sum(net_tutar_tl) FROM fact_satis") == [(Decimal("650.0000"),)]
    assert project.query("SELECT resmi_tatil, tatil_adi FROM dim_tarih WHERE tarih = '2025-06-06'") == [(True, "Bayram")]
    assert project.query("SELECT count(*) FROM dim_tarih") == [(365,)]


def test_rerun_changes_nothing(project):
    project.sales(BASE)
    project.run()
    before = project.state()
    summary = project.run()
    assert summary.added_rows == 0
    assert project.state() == before
    row = summary.reconciliation.iloc[0]
    assert (row.zaten_yuklu, row.tekrar, row.karantina) == (4, 1, 1)


def test_five_control_views_and_dimension_integrity(project):
    project.sales(BASE)
    project.run()
    month = project.query("SELECT * FROM v_kontrol_aylik")
    assert [float(r[1]) for r in month] == [650.0]
    assert [(r[1], float(r[2])) for r in project.query("SELECT * FROM v_kontrol_sube_ay")] == [("SB01", 650.0)]
    assert sorted((r[1], r[2]) for r in project.query("SELECT * FROM v_kontrol_islem")) == [("IADE", 1), ("SATIS", 3)]
    assert project.query("SELECT urun_kodu FROM v_kontrol_urun") == [("P1",)]
    assert project.query("SELECT musteri_no FROM v_kontrol_musteri ORDER BY 1") == [(1,), (2,)]
    for view in ("v_kalite_boyut", "v_kalite_iade_bagi", "v_kalite_iade_asimi"):
        assert project.query(f"SELECT count(*) FROM {view}") == [(0,)]


def test_e1_return_without_sale_waits_for_sale_file(project):
    project.sales([line("S1"), line("S9", kind="IADE")])
    project.run()
    assert project.rejected() == [("S9", "E1", "bekliyor")]
    project.sales([line("S9", when="2025-06-01 10:00:00")], "satislar_ek.csv")
    summary = project.run()
    assert summary.added_rows == 2 and summary.reprocessed == 0  # iade dosyada da duruyor
    assert project.rejected() == [("S9", "E1", "yuklendi")]


def test_waiting_row_is_reprocessed_after_its_file_is_gone(project):
    project.sales([line("S9", kind="IADE")], "satislar_iade.csv")
    project.run()
    (project.raw / "satislar_iade.csv").unlink()
    project.sales([line("S9", when="2025-06-01 10:00:00")])
    summary = project.run()
    assert summary.reprocessed == 1 and summary.added_rows == 2
    assert project.query("SELECT count(*) FROM fact_satis WHERE orijinal_satis_key IS NOT NULL") == [(1,)]


def test_e1_return_with_other_product_is_rejected(project):
    project.products("urunler_ek.xlsx", ["P2"])
    project.sales([line("S1"), line("S1", kind="IADE", product="P2", when="2025-06-03 09:00:00")])
    project.run()
    assert project.rejected() == [("S1", "E1", "bekliyor")]


def test_e2_counts_returns_already_in_warehouse(project):
    project.sales([line("S1", qty=2), line("S1", kind="IADE", when="2025-06-03 09:00:00")])
    project.run()
    project.sales([line("S1", kind="IADE", when="2025-06-04 09:00:00"),
                   line("S1", kind="IADE", when="2025-06-05 09:00:00")], "satislar_temmuz.csv")
    summary = project.run()
    assert summary.added_rows == 1
    assert project.rejected() == [("S1", "E2", "bekliyor")]
    assert project.query("SELECT sum(adet) FROM fact_satis WHERE islem_tipi = 'IADE'") == [(2,)]


def test_e2_single_return_larger_than_sale(project):
    project.sales([line("S1", qty=1), line("S1", kind="IADE", qty=2, when="2025-06-03 09:00:00")])
    project.run()
    assert project.rejected() == [("S1", "E2", "bekliyor")]


def test_e3_unknown_customer_is_linked_when_crm_record_arrives(project):
    project.sales([line("S1", customer="7"), line("S2", customer="ANONIM")])
    project.run()
    assert project.query("SELECT musteri_key, crm_musteri_no FROM fact_satis ORDER BY satis_key") == [(-2, 7), (-1, None)]
    assert project.query("SELECT kural_id FROM etl_uyari") == [("E3",)]
    project.customers("musteriler_temmuz.jsonl", [person(7, "Yeni Kişi")])
    summary = project.run()
    assert summary.relinked == 1 and summary.added_rows == 0
    assert project.query(
        "SELECT m.kisi_no, f.crm_musteri_no FROM fact_satis f JOIN dim_musteri m USING (musteri_key) "
        "ORDER BY satis_key") == [(7, 7), (None, None)]


@pytest.mark.parametrize("change,rule", [
    ({"qty": 0}, "E4"), ({"qty": -2}, "E4"), ({"discount": "1.5"}, "E5"),
    ({"discount": "-0.1"}, "E5"), ({"kind": "DEGISIM"}, "E6"), ({"customer": "abc"}, "OKUMA"),
    ({"price": "-5"}, "OKUMA")])
def test_e4_e5_e6_invalid_rows_never_reach_fact(project, change, rule):
    project.sales([line("S1"), line("S2", **change)])
    summary = project.run()
    assert summary.added_rows == 1
    assert project.rejected() == [("S2", rule, "bekliyor")]


def test_missing_references_are_reprocessed(project):
    project.sales([line("S1", product="P2"), line("S2", currency="USD", when="2025-07-01 10:00:00")])
    project.run()
    assert [r[1] for r in project.rejected()] == ["REFERANS", "REFERANS"]
    project.products("urunler_temmuz.xlsx", ["P2"])  # Subeler sayfası yok
    project.csv("doviz_kurlari_temmuz.csv", "donem,usd_try_ortalama", ["2025-07,41.0000"])
    summary = project.run()
    assert summary.added_rows == 2
    assert [r[2] for r in project.rejected()] == ["yuklendi", "yuklendi"]


def test_return_of_quarantined_sale_in_later_file_is_quarantined(project):
    project.sales([line("S3", qty=999)])
    project.run()
    project.sales([line("S3", kind="IADE", when="2025-06-04 10:00:00")], "satislar_ek.csv")
    project.run()
    assert project.query("SELECT DISTINCT durum FROM etl_red") == [("karantina",)]


def test_conflict_keeps_original_until_approved(project):
    project.sales([line("S1", qty=2)])
    project.run()
    project.sales([line("S1", qty=5)], "satislar_yeni.csv")
    project.run()
    project.run()
    assert project.query("SELECT adet FROM fact_satis") == [(2,)]
    assert project.query("SELECT farkli_alanlar, durum FROM etl_cakisma") == [("adet", "bekliyor")]
    assert decide_conflict(project.db, 1, True, "kaynak sistemden doğrulandı") == ["adet", "net_tutar_tl", "icerik_ozeti"]
    assert project.query("SELECT adet, net_tutar_tl FROM fact_satis") == [(5, Decimal("500.0000"))]
    assert project.run().added_rows == 0
    assert project.query("SELECT count(*) FROM etl_cakisma") == [(1,)]
    with pytest.raises(ValueError):
        decide_conflict(project.db, 1, False, "tekrar")


def test_rate_file_update_keeps_history_and_controlled_correction_is_audited(project):
    project.sales([line("S2", currency="USD", price="10.00", qty=2, discount="0.1")])
    project.run()
    project.csv("doviz_kurlari.csv", "donem,usd_try_ortalama", ["2025-06,41.0000"])
    summary = project.run()
    assert any("Kur güncellendi" in w for w in summary.warnings)
    assert project.query("SELECT kur, net_tutar_tl FROM fact_satis") == [(Decimal("40.0000"), Decimal("720.0000"))]
    preview = correct_rate(project.db, "2025-06", Decimal("41"), "Merkez Bankası düzeltmesi")
    assert (preview["satir"], preview["yeni_net"], preview["uygulandi"]) == (1, Decimal("738.0000"), False)
    assert project.query("SELECT kur FROM fact_satis") == [(Decimal("40.0000"),)]
    correct_rate(project.db, "2025-06", Decimal("41"), "Merkez Bankası düzeltmesi", apply=True)
    assert project.query("SELECT kur, net_tutar_tl FROM fact_satis") == [(Decimal("41.0000"), Decimal("738.0000"))]
    assert project.query("SELECT alan FROM etl_duzeltme WHERE kural_id = 'K15' ORDER BY alan") == [
        ("birim_fiyat_tl",), ("kur",), ("net_tutar_tl",)]
    assert project.run().added_rows == 0 and project.query("SELECT count(*) FROM etl_cakisma") == [(0,)]


def test_usd_rounding_matches_database(project):
    project.csv("doviz_kurlari.csv", "donem,usd_try_ortalama", ["2025-06,33.3335"])
    project.sales([line("S2", currency="USD", price="0.15", discount="0")])
    project.run()
    assert project.query(
        "SELECT net_tutar_tl = round(adet * birim_fiyat_tl * (1 - indirim_orani), 4), net_tutar_tl "
        "FROM fact_satis") == [(True, Decimal("5.0000"))]


def test_customers_stay_consistent_and_new_duplicate_joins_existing_person(project):
    project.sales([line("S1", customer="1")])
    project.run()
    before = project.query("SELECT musteri_no, musteri_key FROM musteri_esleme ORDER BY 1")
    twin = person(9)
    twin["iletisim"] = person(1)["iletisim"]
    project.customers("musteriler_temmuz.jsonl", [twin])
    project.sales([line("S2", customer="9")], "satislar_temmuz.csv")
    project.run()
    after = dict(project.query("SELECT musteri_no, musteri_key FROM musteri_esleme"))
    assert all(after[number] == key for number, key in before)
    assert after[9] == after[1]
    assert project.query("SELECT count(DISTINCT musteri_key) FROM fact_satis") == [(1,)]


def test_forecast_table_is_never_touched(project):
    project.sales([line()])
    project.run()
    con = duckdb.connect(str(project.db))
    con.execute((pipeline.SQL / "tahmin_schema.sql").read_text(encoding="utf-8"))
    con.execute("INSERT INTO fact_tahmin (ay, tahmin, alt_sinir, ust_sinir, model, egitim_son_ayi, "
                "test_mape) VALUES ('2025-07-01', 1, 0, 2, 'm', '2025-06-01', 1)")
    before = con.execute("SELECT * FROM fact_tahmin").fetchall()
    con.close()
    project.sales([line(), line("S2")])
    project.run()
    assert project.query("SELECT * FROM fact_tahmin") == before


def test_failed_load_leaves_warehouse_unchanged(project, monkeypatch):
    project.sales([line("S1")])
    project.run()
    before = project.state()
    project.sales([line("S2", customer="3")], "satislar_ek.csv")
    project.customers("musteriler_ek.jsonl", [person(3, "Can Er")])

    def boom(*_):
        raise RuntimeError("yarıda kesildi")

    monkeypatch.setattr(pipeline.facts, "store_reconciliation", boom)
    with pytest.raises(RuntimeError):
        project.run()
    assert project.state() == before
    assert project.query("SELECT durum, hata_mesaji LIKE '%yarıda%' FROM etl_calistirma "
                         "ORDER BY calistirma_key DESC LIMIT 1") == [("hatali", True)]
    monkeypatch.undo()
    assert project.run().added_rows == 1


def test_command_line_writes_exports_and_reports_failure(project, tmp_path):
    project.sales(BASE)
    out, logs = tmp_path / "cikti", tmp_path / "gunluk"
    arguments = ["--girdi", str(project.raw), "--ambar", str(project.db),
                 "--cikti", str(out), "--gunluk", str(logs)]
    assert etl.main(arguments) == 0
    assert sorted(p.stem for p in out.glob("*.csv")) == sorted([
        "tablo_satir_sayilari", "aylik_net_satis", "sube_ay_net_satis", "aylik_islem_sayilari",
        "urun_kontrol", "musteri_kontrol", "etl_mutabakat"])
    empty = tmp_path / "bos"
    empty.mkdir()
    assert etl.main(["--girdi", str(empty), "--ambar", str(project.db)]) == 1


def test_folder_with_only_new_sales_uses_references_in_warehouse(project):
    project.sales([line("S1", qty=2)])
    project.run()
    for path in project.raw.iterdir():
        path.unlink()
    project.sales([line("S1", kind="IADE", when="2025-06-07 09:00:00"), line("S2", customer="2")],
                  "satislar_temmuz.csv")
    assert project.run().added_rows == 2
    assert project.rejected() == []
