"""Bellek içi ambar ve sentetik kayıtlar (yalnız testler)."""
import hashlib
from decimal import Decimal
from pathlib import Path

import duckdb

SQL = Path(__file__).resolve().parents[1] / "sql"


def script(name: str) -> str:
    return (SQL / name).read_text(encoding="utf-8")


def insert(con, table: str, **values) -> None:
    columns = ", ".join(values)
    marks = ", ".join("?" * len(values))
    con.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", list(values.values()))


def empty_warehouse():
    con = duckdb.connect()
    con.execute(script("schema.sql"))
    con.execute(script("views.sql"))
    return con


def warehouse():
    """Takvim, iki şube, iki ürün, üç CRM kaydı (ikisi aynı kişi) içeren ambar; fact boş."""
    con = empty_warehouse()
    con.execute("INSERT INTO dim_tarih (tarih_key, tarih, yil, ceyrek, ay, ay_baslangic, ay_adi, "
                "gun, haftanin_gunu, hafta_sonu) "
                "SELECT * FROM takvim('2023-01-01', '2025-12-31')")
    insert(con, "dim_sube", sube_key=1, sube_kodu="SB01", sube_adi="Konak", sehir="İzmir")
    insert(con, "dim_sube", sube_key=2, sube_kodu="SB02", sube_adi="Kızılay", sehir="Ankara")
    insert(con, "dim_urun", urun_key=1, urun_kodu="P0001", urun_adi="Mont", kategori="Giyim")
    insert(con, "dim_urun", urun_key=2, urun_kodu="P0002", urun_adi="Kalem", kategori="Kırtasiye")
    insert(con, "dim_musteri", musteri_key=1, kisi_no=10, uye_turu="KAYITLI", segment="Öğrenci")
    insert(con, "dim_musteri", musteri_key=2, kisi_no=20, uye_turu="KAYITLI", segment="Bireysel")
    for number, key in [(10, 1), (2050, 1), (20, 2)]:
        insert(con, "musteri_esleme", musteri_no=number, musteri_key=key, eslesme_durumu="tekil")
    insert(con, "etl_calistirma", calistirma_key=1, girdi_klasoru="girdi")
    insert(con, "etl_kaynak_dosya", dosya_key=1, calistirma_key=1, kaynak_turu="satislar",
           dosya_adi="satislar.csv", sha256="0" * 64, boyut_bayt=1)
    return con


def sale(con, order="A", line=1, kind="SATIS", day="2024-03-10", qty=1, price="100.00",
         discount="0.00", product=1, branch=1, customer=1, crm=10, original=None, **extra):
    """Geçerli bir fact satırı ekler ve satis_key döndürür."""
    sign = 1 if kind == "SATIS" else -1
    unit = Decimal(price)
    row = dict(
        siparis_no=order, satir_no=line, islem_tipi=kind,
        satis_satiri=f"{order}|{line}" if kind == "SATIS" else None,
        orijinal_satis_key=original, tarih_key=int(day.replace("-", "")),
        islem_zamani=f"{day} 10:00:00", saat_biliniyor=True, sube_key=branch, urun_key=product,
        musteri_key=customer, crm_musteri_no=crm, adet=qty, birim_fiyat_ham=unit,
        birim_fiyat=unit, para_birimi="TRY", kur=Decimal(1), birim_fiyat_tl=unit,
        indirim_orani=Decimal(discount),
        net_tutar_tl=(sign * qty * unit * (1 - Decimal(discount))).quantize(Decimal("0.0001")),
        icerik_ozeti=hashlib.sha256(f"{order}{line}{kind}{day}{qty}{price}".encode()).hexdigest(),
        dosya_key=1, kaynak_satir=2)
    row.update(extra)
    insert(con, "fact_satis", **row)
    return con.execute("SELECT max(satis_key) FROM fact_satis").fetchone()[0]
