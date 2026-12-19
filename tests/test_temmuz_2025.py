"""Temmuz 2025 artımlı yükleme ve bağımsız denetim bulguları. Her test ayrı geçici ambar kullanır."""
import shutil
from decimal import Decimal
from pathlib import Path

import duckdb
import pytest

import etl
from src.load import pipeline
from src.load.corrections import close_rejected, decide_conflict
from src.load.pipeline import run_etl, verify
from tests.test_etl import Project, line, person

REAL = Path(__file__).resolve().parents[1] / "data" / "raw"
JUNE = [line("H1", qty=5, when="2025-06-02 10:00:00"),
        line("H2", customer="2", when="2025-06-10 11:00:00", price="200.00"),
        line("H3", customer="ANONIM", when="2025-06-20 12:00:00", price="30.00")]
JULY = [line("T1", customer="7", product="P9", when="2025-07-02 10:00:00", price="80.00", qty=2),
        line("T2", when="2025-07-03 10:00:00"),
        line("H1", kind="IADE", qty=2, when="2025-07-04 09:00:00"),
        line("H1", kind="IADE", qty=3, when="2025-07-05 09:00:00")]
JUNE_NET, JULY_NET = Decimal("730"), Decimal("-240")  # 500+200+30 ; 160+100-200-300


@pytest.fixture
def project(tmp_path):
    p = Project(tmp_path)
    p.sales(JUNE)
    p.run()
    return p


def july_references(p):
    p.products("urunler_2025_07.xlsx", ["P9"])  # Subeler sayfası yok
    p.customers("musteriler_2025_07.jsonl", [person(7, "Yeni Üye")])
    p.csv("doviz_kurlari_2025_07.csv", "donem,usd_try_ortalama", ["2025-06,40.0000", "2025-07,41.0000"])
    p.csv("resmi_tatiller_2025_07.csv", "tarih,tatil_adi,tur",
          ["2025-06-06,Bayram,dini", "2025-07-15,Demokrasi,resmi"])


def net(p):
    return p.query("SELECT sum(net_tutar_tl) FROM fact_satis")[0][0]


def remove_all(p):
    for path in p.raw.iterdir():
        path.unlink()


@pytest.mark.parametrize("keep_old_files", [True, False])
def test_july_load_with_and_without_old_files(project, keep_old_files):
    if not keep_old_files:
        remove_all(project)
    july_references(project)
    project.sales(JULY, "satislar_2025_07.csv")
    assert project.run().added_rows == 4
    assert net(project) == JUNE_NET + JULY_NET
    assert project.rejected() == []
    assert project.query("SELECT count(*) FROM dim_sube") == [(1,)]
    assert project.query("SELECT resmi_tatil FROM dim_tarih WHERE tarih = '2025-07-15'") == [(True,)]
    assert project.query("SELECT v.net_satis FROM v_kontrol_aylik v WHERE ay = '2025-07-01'") == [(Decimal("-240.0000"),)]


def test_same_data_again_and_under_other_names_adds_nothing(project):
    july_references(project)
    project.sales(JULY, "satislar_2025_07.csv")
    project.run()
    before = project.state()
    assert project.run().added_rows == 0
    (project.raw / "satislar_2025_07.csv").rename(project.raw / "satislar-yeniden.csv")
    shutil.copy(project.raw / "satislar.csv", project.raw / "satislar_kopya.csv")
    (project.raw / "urunler_2025_07.xlsx").rename(project.raw / "urunler-temmuz-v2.xlsx")
    summary = project.run()
    assert summary.added_rows == 0 and project.state() == before
    assert int(summary.reconciliation.kabul.sum()) == 0


@pytest.mark.parametrize("name", ["musteriler_2025_07.jsonl", "musteriler-guncel.jsonl"])
def test_customer_update_wins_over_base_file_and_keeps_keys(project, name):
    keys = project.query("SELECT musteri_no, musteri_key FROM musteri_esleme ORDER BY 1")
    changed = person(1)
    changed["segment"], changed["adres"] = "Kurumsal", {"sehir": "Ankara", "ulke": "TR"}
    project.customers(name, [changed])  # temel musteriler.jsonl klasörde duruyor
    project.run()
    assert project.query("SELECT m.segment, m.sehir FROM dim_musteri m JOIN musteri_esleme e "
                         "USING (musteri_key) WHERE e.musteri_no = 1") == [("Kurumsal", "Ankara")]
    assert project.query("SELECT musteri_no, musteri_key FROM musteri_esleme ORDER BY 1") == keys


def test_missing_reference_completed_later(project):
    project.sales(JULY, "satislar_2025_07.csv")  # P9 henüz yok
    project.run()
    assert [(r[0], r[1]) for r in project.rejected()] == [("T1", "REFERANS")]
    july_references(project)
    assert project.run().added_rows == 1
    assert project.rejected() == [("T1", "REFERANS", "yuklendi")]
    assert net(project) == JUNE_NET + JULY_NET


def test_rate_update_conflict_and_quarantine_leave_history(project):
    project.sales([line("U1", currency="USD", price="10.00", when="2025-06-15 10:00:00")],
                  "satislar_usd.csv")
    project.run()
    project.csv("doviz_kurlari_2025_07.csv", "donem,usd_try_ortalama", ["2025-06,45.0000"])
    project.sales([line("H2", customer="2", when="2025-06-10 11:00:00", price="250.00"),
                   line("T8", qty=999, when="2025-07-08 10:00:00")], "satislar_2025_07.csv")
    project.run()
    project.run()
    assert net(project) == JUNE_NET + Decimal("400")
    assert project.query("SELECT count(*) FROM etl_cakisma") == [(1,)]
    assert project.query("SELECT durum, count(*) FROM etl_red GROUP BY 1") == [("karantina", 1)]


def test_failure_during_july_load_rolls_back(project, monkeypatch):
    before = project.state()
    july_references(project)
    project.sales(JULY, "satislar_2025_07.csv")

    def boom(*_):
        raise RuntimeError("kesildi")

    monkeypatch.setattr(pipeline.facts, "store_changes", boom)
    with pytest.raises(RuntimeError):
        project.run()
    assert project.state() == before
    assert project.query("SELECT count(*) FROM dim_urun") == [(1,)]
    monkeypatch.undo()
    assert project.run().added_rows == 4


def test_forecast_table_survives_july(project):
    con = duckdb.connect(str(project.db))
    con.execute((pipeline.SQL / "tahmin_schema.sql").read_text(encoding="utf-8"))
    con.execute("INSERT INTO fact_tahmin (ay, tahmin, alt_sinir, ust_sinir, model, egitim_son_ayi, "
                "test_mape) VALUES ('2025-07-01', 123.45, 1, 200, 'm', '2025-06-01', 2)")
    before = con.execute("SELECT * FROM fact_tahmin").fetchall()
    con.close()
    july_references(project)
    project.sales(JULY, "satislar_2025_07.csv")
    project.run()
    project.run()
    assert project.query("SELECT * FROM fact_tahmin") == before


# --- İade tutarlılığı ---

def returning(**change):
    values = {"order": "H2", "customer": "2", "price": "200.00", "kind": "IADE",
              "when": "2025-07-01 10:00:00"}
    return line(**{**values, **change})


@pytest.mark.parametrize("change,rule", [
    ({"when": "2025-06-10 10:59:00"}, "E7"),
    ({"when": "2025-06-09"}, "E7"),
    ({"customer": "1"}, "E8"),
    ({"price": "300.00"}, "E9"),
    ({"currency": "USD"}, "E10"),
])
def test_inconsistent_return_is_held_unchanged(project, change, rule):
    project.csv("doviz_kurlari_2025_07.csv", "donem,usd_try_ortalama", ["2025-07,41.0000"])
    project.sales([returning(**change)], "satislar_2025_07.csv")
    assert project.run().added_rows == 0
    assert project.rejected() == [("H2", rule, "bekliyor")]
    assert net(project) == JUNE_NET


def test_higher_refund_than_discounted_sale_is_held(project):
    project.sales([line("D1", price="100.00", discount="0.2", when="2025-07-01 10:00:00"),
                   line("D1", kind="IADE", price="100.00", when="2025-07-02 10:00:00")],
                  "satislar_2025_07.csv")
    project.run()
    assert project.rejected() == [("D1", "E9", "bekliyor")]


@pytest.mark.parametrize("change", [
    {"when": "2025-06-10"},            # saat kaynakta yok: aynı gün geçerli
    {"price": "150.00"},               # düşük iade tutarı: kabul, incelemede
    {"customer": "ANONIM"},            # anonim iade: kabul, incelemede
])
def test_plausible_return_is_loaded(project, change):
    project.sales([returning(**change)], "satislar_2025_07.csv")
    assert project.run().added_rows == 1
    expected = [] if "when" in change else [("inceleme", "IADE")]
    assert project.query("SELECT seviye, kural_id FROM etl_uyari") == expected


def test_return_by_second_record_of_same_person_is_loaded(project):
    twin = person(9)
    twin["iletisim"] = person(2)["iletisim"]
    twin["ad_soyad"] = "Ayşe Kaya"
    project.customers("musteriler_2025_07.jsonl", [twin])
    project.sales([returning(customer="9")], "satislar_2025_07.csv")
    assert project.run().added_rows == 1


def test_corrected_return_replaces_a_held_one(project):
    project.sales([returning(price="300.00")], "satislar_2025_07.csv")
    project.run()
    project.sales([returning()], "satislar_2025_07.csv")
    assert project.run().added_rows == 1
    assert project.query("SELECT count(*) FROM etl_cakisma") == [(0,)]


# --- Kimlik ve sayısal değerler ---

def test_leading_zeros_are_the_same_identity_and_originals_are_kept(project):
    before = project.state()
    project.sales([line("H1", row="01", qty=5, customer="001", when="2025-06-02 10:00:00")],
                  "satislar_2025_07.csv")
    summary = project.run()
    assert summary.added_rows == 0 and project.state() == before
    project.sales([line("T5", row="01", customer="002", when="2025-07-02 10:00:00")],
                  "satislar_2025_07.csv")
    project.run()
    assert project.query("SELECT crm_musteri_no, satir_no FROM fact_satis WHERE siparis_no = 'T5'") == [(2, 1)]
    assert project.query("SELECT alan, eski_deger, yeni_deger FROM etl_duzeltme WHERE kural_id = 'K17' "
                         "ORDER BY alan") == [("musteri_id", "002", "2"), ("satir_no", "01", "1")]


def test_rejected_row_with_leading_zeros_is_stored_raw_once(project):
    project.sales([line("T6", row="01", customer="001", product="P9")], "satislar_2025_07.csv")
    project.run()
    project.run()
    assert project.query("SELECT satir_no, musteri_id FROM etl_red") == [("01", "001")]


@pytest.mark.parametrize("change", [
    {"qty": "inf"}, {"qty": "-inf"}, {"qty": "NaN"}, {"qty": "1e400"}, {"qty": "3000000000"},
    {"qty": "1,5"}, {"price": "inf"}, {"price": "1e12"}, {"discount": "nan"}, {"row": "inf"},
    {"row": "1e30"}, {"customer": "inf"}, {"customer": "99999999999"},
])
def test_bad_number_is_stored_and_other_rows_continue(project, change):
    project.sales([line("B1", **change), line("T2", when="2025-07-03 10:00:00")],
                  "satislar_2025_07.csv")
    assert project.run().added_rows == 1
    assert project.query("SELECT count(*), count(gerekce) FROM etl_red") == [(1, 1)]


def test_bad_reference_numbers_warn_and_do_not_stop_the_load(project):
    project.csv("doviz_kurlari_2025_07.csv", "donem,usd_try_ortalama", ["2025-07,inf", "2025-08,abc"])
    bad = person(8)
    bad["dogum_yili"], bad["musteri_no"] = "inf", "MUS-000008"
    project.customers("musteriler_2025_07.jsonl", [bad, {**person(3), "musteri_no": "YOK"}])
    project.sales([line("T2", when="2025-07-03 10:00:00", currency="USD")], "satislar_2025_07.csv")
    summary = project.run()
    assert len([w for w in summary.warnings if "atlandı" in w]) == 3
    assert [r[1] for r in project.rejected()] == ["REFERANS"]
    assert project.query("SELECT dogum_yili FROM musteri_esleme WHERE musteri_no = 8") == [(None,)]


# --- Denetim ve çıktı hataları ---

def test_removed_table_checks_are_enforced_before_commit(project):
    con = duckdb.connect(str(project.db))
    con.execute("UPDATE dim_tarih SET resmi_tatil = TRUE WHERE tarih = '2025-01-02'")
    with pytest.raises(AssertionError, match="v_kalite_boyut"):
        verify(con)
    con.close()


def test_output_failure_after_commit_is_reported_as_written(project, tmp_path, monkeypatch, capsys):
    project.sales([line("T2", when="2025-07-03 10:00:00")], "satislar_2025_07.csv")

    def boom(*_):
        raise PermissionError("salt okunur")

    monkeypatch.setattr(etl, "export_csv", boom)
    code = etl.main(["--girdi", str(project.raw), "--ambar", str(project.db),
                     "--cikti", str(tmp_path / "c"), "--gunluk", str(tmp_path / "g")])
    message = capsys.readouterr().err
    assert code == 2 and "YAZILDI" in message and "veri yazılmadı" not in message
    assert project.query("SELECT count(*) FROM fact_satis") == [(4,)]


@pytest.mark.skipif(not (REAL / "satislar.csv").exists(), reason="ham veri yok")
def test_july_files_on_a_temporary_copy_of_real_data(tmp_path):
    warehouse = tmp_path / "gercek.duckdb"
    run_etl(REAL, warehouse)
    con = duckdb.connect(str(warehouse), read_only=True)
    rows, total = con.execute("SELECT count(*), sum(net_tutar_tl) FROM fact_satis").fetchone()
    branch, product = con.execute("SELECT (SELECT min(sube_kodu) FROM dim_sube), "
                                  "(SELECT min(urun_kodu) FROM dim_urun)").fetchone()
    monthly = con.execute("SELECT * FROM v_kontrol_aylik ORDER BY ay").fetchall()
    con.close()
    assert (rows, total) == (66062, Decimal("237426473.3300"))
    assert sum(r[1] for r in monthly) == total

    july = Project(tmp_path)
    remove_all(july)
    july.sales([line("TMZ1", branch=branch, product=product, customer="ANONIM",
                     when="2025-07-01 10:00:00", price="125.50")], "satislar_2025_07.csv")
    for _ in range(2):
        run_etl(july.raw, warehouse)
    con = duckdb.connect(str(warehouse), read_only=True)
    assert con.execute("SELECT count(*), sum(net_tutar_tl) FROM fact_satis").fetchone() == (
        rows + 1, total + Decimal("125.50"))
    assert con.execute("SELECT * FROM v_kontrol_aylik WHERE ay < '2025-07-01' ORDER BY ay").fetchall() == monthly
    con.close()


# --- Onaylı düzeltmede bağlı iadeler ---

@pytest.mark.parametrize("change,rule", [
    ({"price": "50.00"}, "E9"),
    ({"customer": "1"}, "E8"),
    ({"when": "2025-07-09 10:00:00"}, "E7"),
    ({"currency": "USD"}, "E10"),
])
def test_approved_sale_correction_rolls_back_when_it_breaks_a_return(project, change, rule):
    project.csv("doviz_kurlari_2025_07.csv", "donem,usd_try_ortalama", ["2025-07,41.0000"])
    project.sales([returning()], "satislar_2025_07.csv")
    project.run()
    values = {"order": "H2", "customer": "2", "price": "200.00", "when": "2025-06-10 11:00:00"}
    project.sales([line(**{**values, **change})], "satislar_duzeltme.csv")
    project.run()
    before = project.query("SELECT * FROM fact_satis ORDER BY satis_key")
    with pytest.raises(ValueError, match=rule):
        decide_conflict(project.db, 1, True, "kaynakta görüldü")
    assert project.query("SELECT * FROM fact_satis ORDER BY satis_key") == before
    assert project.query("SELECT durum FROM etl_cakisma") == [("bekliyor",)]
    assert project.query("SELECT count(*) FROM etl_duzeltme WHERE kural_id = 'K12'") == [(0,)]


def test_approved_correction_that_keeps_returns_valid_is_applied(project):
    project.sales([returning()], "satislar_2025_07.csv")
    project.run()
    project.sales([line("H2", customer="2", price="250.00", when="2025-06-10 11:00:00")],
                  "satislar_duzeltme.csv")
    project.run()
    decide_conflict(project.db, 1, True, "fatura görüldü")
    assert project.query("SELECT birim_fiyat FROM fact_satis WHERE siparis_no = 'H2' "
                         "AND islem_tipi = 'SATIS'") == [(Decimal("250.00"),)]


# --- Düzeltilmiş kayıt yeni dosyayla gelir, hatalı satır eskisinde durur ---

def pending(p):
    return p.query("SELECT siparis_no, kural_id, cozum_durumu FROM etl_red ORDER BY red_key")


@pytest.mark.parametrize("bad,good,rule", [
    (returning(price="300.00"), returning(), "E9"),
    (returning(customer="1"), returning(), "E8"),
    (returning(qty=5), returning(), "E2"),
    (line("T2", qty=0, when="2025-07-03 10:00:00"), line("T2", when="2025-07-03 10:00:00"), "E4"),
    (line("T2", discount="2", when="2025-07-03 10:00:00"), line("T2", when="2025-07-03 10:00:00"), "E5"),
    (line("T2", qty=999, when="2025-07-03 10:00:00"), line("T2", when="2025-07-03 10:00:00"), "K1"),
])
@pytest.mark.parametrize("same_run", [False, True])
def test_corrected_row_in_a_new_file_loads_and_closes_the_old_record(project, bad, good, rule, same_run):
    project.sales([bad], "satislar_2025_07.csv")
    if not same_run:
        assert project.run().added_rows == 0
    project.sales([good], "satislar_duzeltme.csv")
    assert project.run().added_rows == 1
    order = good.split(",")[0]
    assert pending(project) == [(order, rule, "kapatildi")]
    state = project.state()
    summary = project.run()
    assert summary.added_rows == 0 and project.state() == state
    assert project.query("SELECT count(*) FROM etl_cakisma") == [(0,)]
    assert project.query("SELECT count(*) FROM etl_duzeltme WHERE kural_id = 'K20'") == [(1,)]


def test_corrected_quarantined_sale_releases_its_return(project):
    project.sales([line("T2", qty=999, when="2025-07-03 10:00:00"),
                   line("T2", kind="IADE", when="2025-07-04 10:00:00")], "satislar_2025_07.csv")
    project.run()
    project.sales([line("T2", qty=2, when="2025-07-03 10:00:00")], "satislar_duzeltme.csv")
    assert project.run().added_rows == 2
    assert {r[2] for r in pending(project)} <= {"kapatildi", "yuklendi"}
    assert project.run().added_rows == 0


def test_different_partial_returns_are_not_merged(project):
    held = line("H1", kind="IADE", qty=9, when="2025-07-04 09:00:00")
    project.sales([held], "satislar_2025_07.csv")
    project.run()
    project.sales([line("H1", kind="IADE", qty=2, when="2025-07-05 09:00:00"),
                   line("H1", kind="IADE", qty=2, when="2025-07-06 09:00:00")], "satislar_duzeltme.csv")
    assert project.run().added_rows == 2
    assert pending(project) == [("H1", "E2", "bekliyor")]  # başka zamanlı iade: açık kalır
    close_rejected(project.db, 1, "kasa fişiyle düzeltildiği doğrulandı")
    assert pending(project) == [("H1", "E2", "kapatildi")]
    assert project.query("SELECT sum(adet) FROM fact_satis WHERE islem_tipi = 'IADE'") == [(4,)]
    with pytest.raises(ValueError):
        close_rejected(project.db, 1, "tekrar")
