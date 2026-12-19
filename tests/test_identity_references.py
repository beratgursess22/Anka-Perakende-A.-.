"""K10 (tekrar/çakışma) ve K11 (referans sırası, yeniden işleme) koşulları; sentetik veri."""
import json

import pandas as pd
from openpyxl import Workbook

from src.transform import cleaning
from src.validation.dataset import load_dataset, pending_rows

HEADER = ("siparis_no,satir_no,tarih,sube_kodu,musteri_id,urun_kodu,islem_tipi,adet,"
          "birim_fiyat,para_birimi,indirim_orani,odeme_tipi")


def line(order="A", row=1, when="2025-06-01 10:00:00", kind="SATIS", qty=5, price="10.00",
         currency="TRY", product="P0001", branch="SB01"):
    return (f"{order},{row},{when},{branch},ANONIM,{product},{kind},{qty},{price},"
            f"{currency},0.00,Nakit")


def folder(path, lines, products=("P0001",), branches=("SB01",), rates=None):
    path.mkdir(exist_ok=True)
    (path / "satislar.csv").write_text("\n".join([HEADER, *lines]) + "\n", encoding="utf-8")
    customer = {"musteri_no": "MUS-000001", "ad_soyad": "Deneme Kişi", "segment": "Bireysel",
                "adres": {"sehir": "İzmir", "ulke": "Türkiye"}, "kayit_tarihi": "2023-01-01",
                "iletisim": {"eposta": "a@ornek.test", "telefon": ""}, "dogum_yili": 1990,
                "cinsiyet": "K"}
    (path / "musteriler.json").write_text(json.dumps([customer]), encoding="utf-8")
    book = Workbook()
    sheet = book.active
    sheet.title = "Urunler"
    sheet.append(["urun_kodu", "urun_adi", "kategori", "baz_maliyet_tl", "lansman_tarihi"])
    for code in products:
        sheet.append([code, "Ürün", "Giyim", 1, "2023-01-01"])
    if branches:
        other = book.create_sheet("Subeler")
        other.append(["sube_kodu", "sube_adi", "sehir", "ilce", "bolge", "acilis_tarihi"])
        for code in branches:
            other.append([code, f"Deneme {code}", "İzmir", "Konak", "Ege", "2023-01-01"])
    book.save(path / "urunler.xlsx")
    if rates:
        rows = "".join(f"{month},{rate}\n" for month, rate in rates.items())
        (path / "doviz_kurlari.csv").write_text("donem,usd_try_ortalama\n" + rows, encoding="utf-8")
    return path


def states(tmp_path, lines, **kwargs):
    return load_dataset(folder(tmp_path / "g", lines, **kwargs)).sales["_durum"].tolist()


def test_same_line_written_differently_is_a_repeat(tmp_path):
    lines = [line(), line(when="01.06.2025 10:00"), line(when="1 Haziran 2025")]
    assert states(tmp_path, lines) == ["kabul", "tekrar", "tekrar"]


def test_other_order_line_or_type_is_never_a_repeat(tmp_path):
    lines = [line(), line(order="B"), line(row=2), line(kind="IADE")]
    assert states(tmp_path, lines) == ["kabul"] * 4


def test_same_id_with_different_content_is_reported_as_conflict(tmp_path):
    lines = [line(), line(qty=4), line(when="2025-06-02 10:00:00")]
    assert states(tmp_path, lines) == ["kabul", "cakisma", "cakisma"]


def test_several_returns_of_one_sale_are_all_valid_up_to_sold_quantity(tmp_path):
    lines = [line(),
             line(kind="IADE", qty=2, when="2025-06-05 09:00:00"),
             line(kind="IADE", qty=2, when="2025-06-05 15:00:00"),
             line(kind="IADE", qty=2, when="2025-06-09 09:00:00")]
    assert states(tmp_path, lines) == ["kabul", "kabul", "kabul", "reddedildi"]  # E2


def test_try_sales_do_not_need_exchange_rates(tmp_path):
    assert states(tmp_path, [line()], rates=None) == ["kabul"]


def test_usd_without_rate_and_unknown_references_are_rejected_not_deleted(tmp_path):
    lines = [line(currency="USD"), line(order="B", product="P0002"),
             line(order="C", branch="SB09")]
    data = load_dataset(folder(tmp_path / "g", lines))
    assert data.sales["_durum"].tolist() == ["reddedildi"] * 3
    assert len(pending_rows(data.sales)) == 3


def test_rejected_rows_are_reprocessed_when_references_arrive(tmp_path):
    lines = [line(currency="USD"), line(order="B", product="P0002")]
    first = load_dataset(folder(tmp_path / "a", lines))
    later = folder(tmp_path / "b", [], products=("P0002",), rates={"2025-06": "40.0000"})
    known = {"urunler": first.products, "subeler": first.branches}
    second = load_dataset(later, known=known, pending=pending_rows(first.sales))
    assert second.sales["_durum"].tolist() == ["kabul", "kabul"]
    sales = cleaning.clean_sales(second.sales, second.rates,
                                 pd.DataFrame({"musteri_no": [1], "kisi_no": [1]}))
    assert str(sales.loc[0, "net_tutar_tl"]) == "2000.0000"


def test_warehouse_references_are_used_when_new_files_lack_them(tmp_path):
    first = load_dataset(folder(tmp_path / "a", [line()]))
    later = folder(tmp_path / "b", [line(order="Z")], products=(), branches=())
    second = load_dataset(later, known={"urunler": first.products, "subeler": first.branches})
    assert second.sales["_durum"].tolist() == ["kabul"]
