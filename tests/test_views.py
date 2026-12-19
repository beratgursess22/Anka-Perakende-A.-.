"""Zorunlu kontrol görünümleri ve altı iş sorusu (sentetik veri; gerçek cevap üretmez)."""
import re
from datetime import date
from decimal import Decimal

import pytest

from tests.warehouse_helpers import insert, sale, script, warehouse

EXPECTED = {
    "v_kontrol_aylik": [("ay", "DATE"), ("net_satis", "DECIMAL(18,4)")],
    "v_kontrol_sube_ay": [("ay", "DATE"), ("sube_kodu", "VARCHAR"), ("net_satis", "DECIMAL(18,4)")],
    "v_kontrol_islem": [("ay", "DATE"), ("islem_tipi", "VARCHAR"), ("satir_sayisi", "BIGINT")],
    "v_kontrol_urun": [("urun_kodu", "VARCHAR")],
    "v_kontrol_musteri": [("musteri_no", "INTEGER")],
}
QUERIES = dict(re.findall(r"-- name: (\w+)\n(.*?);", script("is_sorulari.sql"), flags=re.S))


def rows(con, sql):
    return con.execute(sql).fetchall()


@pytest.mark.parametrize("view", EXPECTED)
def test_control_view_columns_and_types(view):
    described = rows(warehouse(), f"DESCRIBE {view}")
    assert [(r[0], r[1]) for r in described] == EXPECTED[view]


def test_control_views_follow_new_loads_and_subtract_returns():
    con = warehouse()
    key = sale(con, qty=3, day="2024-03-10")
    assert rows(con, "SELECT * FROM v_kontrol_aylik") == [(date(2024, 3, 1), Decimal("300.00"))]
    sale(con, kind="IADE", qty=1, day="2024-04-02", original=key)
    assert rows(con, "SELECT * FROM v_kontrol_aylik ORDER BY ay") == [
        (date(2024, 3, 1), Decimal("300.00")), (date(2024, 4, 1), Decimal("-100.00"))]
    assert rows(con, "SELECT sube_kodu, net_satis FROM v_kontrol_sube_ay WHERE ay = '2024-04-01'") == [
        ("SB01", Decimal("-100.00"))]
    assert rows(con, "SELECT islem_tipi, satir_sayisi FROM v_kontrol_islem ORDER BY ay") == [
        ("SATIS", 1), ("IADE", 1)]


def test_master_data_views_list_every_code_and_original_crm_number():
    con = warehouse()
    assert rows(con, "SELECT urun_kodu FROM v_kontrol_urun ORDER BY 1") == [("P0001",), ("P0002",)]
    assert rows(con, "SELECT musteri_no FROM v_kontrol_musteri ORDER BY 1") == [(10,), (20,), (2050,)]
    assert rows(con, "SELECT count(DISTINCT musteri_key) FROM musteri_esleme") == [(2,)]


def test_q1_best_branch_of_2024():
    con = warehouse()
    sale(con, order="A", branch=1, price="100.00")
    sale(con, order="B", branch=2, price="250.00")
    sale(con, order="C", branch=1, price="900.00", day="2023-03-10")
    assert rows(con, QUERIES["s1"]) == [("SB02", Decimal("250.00"))]


def test_q2_izmir_second_quarter_growth():
    con = warehouse()
    sale(con, order="A", day="2023-05-01", price="100.00")
    sale(con, order="B", day="2024-05-01", price="150.00")
    sale(con, order="C", day="2023-05-01", price="200.00", product=2)
    sale(con, order="D", day="2024-05-01", price="220.00", product=2)
    sale(con, order="E", day="2024-05-01", price="999.00", product=2, branch=2)  # İzmir dışı
    assert rows(con, QUERIES["s2"]) == [("Giyim", 50.0)]


def test_q3_average_student_order_counts_orders_not_lines():
    con = warehouse()
    sale(con, order="A", line=1, price="100.00")
    sale(con, order="A", line=2, price="200.00")
    key = sale(con, order="B", price="100.00")
    sale(con, order="B", kind="IADE", price="100.00", original=key)  # iade ortalamaya girmez
    sale(con, order="C", price="999.00", customer=2, crm=20)
    assert rows(con, QUERIES["s3"]) == [(200.0, 2)]  # (300 + 100) / 2 sipariş


def test_q4_return_ratio_uses_sales_and_returns_separately():
    con = warehouse()
    giyim = sale(con, order="A", qty=10)
    kalem = sale(con, order="B", qty=4, product=2)
    sale(con, order="A", kind="IADE", qty=1, original=giyim)
    sale(con, order="B", kind="IADE", qty=1, product=2, original=kalem)
    assert rows(con, QUERIES["s4"]) == [("Kırtasiye", 25.0)]


def test_q5_holiday_difference_counts_days_without_sales():
    con = warehouse()
    con.execute("UPDATE dim_tarih SET resmi_tatil = TRUE, tatil_sayisi = 1 "
                "WHERE tarih IN ('2024-01-01', '2024-04-23')")
    sale(con, order="A", day="2024-01-01", price="730.00")  # ikinci tatil günü satışsız
    sale(con, order="B", day="2024-02-01", price="364.00")  # 364 normal gün -> ortalama 1
    assert rows(con, QUERIES["s5"])[0][0] == 36400.0


def test_q6_counts_only_verified_people_and_merges_records():
    con = warehouse()
    sale(con, order="A", customer=1, crm=10)
    sale(con, order="B", customer=1, crm=2050)  # aynı kişinin ikinci kaydı
    sale(con, order="C", customer=-1, crm=None)
    sale(con, order="D", customer=-2, crm=777)  # CRM'de yok: doğrulanana kadar sayılmaz (K13)
    sale(con, order="E", customer=2, crm=20, day="2023-01-05")
    assert rows(con, QUERIES["s6"]) == [(1,)]
