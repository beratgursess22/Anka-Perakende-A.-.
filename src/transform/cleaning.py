"""Kaynak başına temizleme fonksiyonları (tablo girer, tablo çıkar; dosya yazmaz).

Nihai ETL de ham veriyi okuyup bu fonksiyonları kullanacaktır. Eksik değer
doldurulmaz; tanınmayan değer tahmin edilmez, olduğu gibi bırakılıp işaretlenir.
Her çıktı satırındaki ``duzeltmeler`` sütunu yazımı veya değeri değişen alanları listeler.
"""
import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

from src.transform.identity import RAW_COLUMNS
from src.transform.normalize import match_key, parse_date, turkish_lower

REFERENCE_FILE = Path(__file__).resolve().parents[2] / "config" / "referans.json"
FOUR_PLACES = Decimal("0.0001")


def load_reference(path: Path | None = None) -> dict[str, list[str]]:
    return json.loads((path or REFERENCE_FILE).read_text(encoding="utf-8"))


def canonical(value: str, allowed: list[str]) -> str | None:
    """Yazım farkını giderir ('EV ve YAŞAM' -> 'Ev & Yaşam'); tanınmazsa ``None``."""
    keys = {match_key(name): name for name in allowed}
    key = match_key(value)
    return keys.get(key) or keys.get(key.replace(" ve ", " & "))


def turkish_title(name: str) -> str:
    """Tamamı büyük harfli adı Türkçe İ/I kurallarıyla baş harfi büyük yazıma çevirir."""
    def part(text: str) -> str:
        first = text[:1].replace("i", "İ").replace("ı", "I").upper()
        return first + turkish_lower(text[1:])

    return " ".join(".".join(part(piece) for piece in word.split("."))
                    for word in name.split())


def _fixes(flags: dict[str, pd.Series], index: pd.Index) -> list[str]:
    table = pd.DataFrame(flags, index=index)
    return [", ".join(c for c in table.columns if row[c]) for row in table.to_dict("records")]


def iso_date(value: str) -> str:
    parsed = parse_date(value)
    return f"{parsed[0]:%Y-%m-%d}" if parsed else ""


def whole_year(values: pd.Series) -> pd.Series:
    """Geçersiz doğum yılı boş bırakılır."""
    number = pd.to_numeric(values, errors="coerce")
    return number.where(number.between(1900, 2100) & (number % 1 == 0)).astype("Int64")


def clean_customers(customers: pd.DataFrame, reference: dict) -> pd.DataFrame:
    """Her CRM kaydı bir satır kalır; birleştirme eşleme tablosundadır.

    ``customers``: ``load_dataset`` çıktısı. Aynı kayıt numarası tekrar gelirse son gelen geçerlidir.
    """
    c = customers.drop_duplicates("_no", keep="last").sort_values("_no")
    city = c["adres.sehir"].map(lambda v: canonical(v, reference["sehirler"]))
    segment = c["segment"].map(lambda v: canonical(v, reference["segmentler"]))
    shouting = c["ad_soyad"] == c["ad_soyad"].str.upper()
    name = c["ad_soyad"].where(~shouting, c["ad_soyad"].map(turkish_title))
    registered = c["kayit_tarihi"].map(iso_date)
    phone_raw = c["iletisim.telefon"].fillna("")
    unrecognised = _fixes({"sehir": city.isna(), "segment": segment.isna(),
                           "kayit_tarihi": registered == ""}, c.index)

    out = pd.DataFrame({
        "musteri_no": c["_no"],
        "ad_soyad": name,
        "segment": segment.fillna(c["segment"]),
        "sehir": city.fillna(c["adres.sehir"]),
        "ulke": c["adres.ulke"],
        "eposta": c["_eposta"],
        "telefon": c["_telefon"],
        "kayit_tarihi": registered,
        "dogum_yili": whole_year(c["dogum_yili"]),
        "cinsiyet": c["cinsiyet"],
        "taninmayan": unrecognised,
        "ad_soyad_ham": c["ad_soyad"],
        "segment_ham": c["segment"],
        "sehir_ham": c["adres.sehir"],
        "eposta_ham": c["iletisim.eposta"],
        "telefon_ham": phone_raw,
        "kayit_tarihi_ham": c["kayit_tarihi"],
    })
    out["duzeltmeler"] = _fixes({
        "ad_soyad": out["ad_soyad"] != c["ad_soyad"],
        "segment": out["segment"] != c["segment"],
        "sehir": out["sehir"] != c["adres.sehir"],
        "eposta": out["eposta"] != c["iletisim.eposta"],
        "telefon": out["telefon"] != phone_raw,
        "kayit_tarihi": out["kayit_tarihi"] != c["kayit_tarihi"],
    }, c.index)
    return out.reset_index(drop=True)


def clean_products(products: pd.DataFrame, reference: dict) -> pd.DataFrame:
    """Kategori yazımını standartlaştırır; boş maliyet boş kalır. Son gelen kod geçerlidir."""
    p = products.drop_duplicates("urun_kodu", keep="last").sort_values("urun_kodu")
    category = p["kategori"].map(lambda v: canonical(v, reference["kategoriler"]))
    out = p.copy()
    out["kategori"] = category.fillna(p["kategori"])
    out["kategori_ham"] = p["kategori"]
    out["lansman_tarihi"] = pd.to_datetime(out["lansman_tarihi"], errors="coerce").dt.strftime("%Y-%m-%d")
    out["taninmayan"] = _fixes({"kategori": category.isna()}, p.index)
    out["duzeltmeler"] = _fixes({"kategori": out["kategori"] != p["kategori"]}, p.index)
    return out.reset_index(drop=True)


def clean_branches(branches: pd.DataFrame, period_start: str) -> pd.DataFrame:
    """Metin boşluklarını kırpar ve veri dönemi içinde açılan şubeyi işaretler."""
    b = branches.drop_duplicates("sube_kodu", keep="last").sort_values("sube_kodu")
    out = b.copy()
    text = ["sube_kodu", "sube_adi", "sehir", "ilce", "bolge"]
    for column in text:
        out[column] = out[column].str.strip()
    opened = pd.to_datetime(out["acilis_tarihi"], errors="coerce")
    out["acilis_tarihi"] = opened.dt.strftime("%Y-%m-%d")
    out["donem_icinde_acildi"] = opened >= pd.Timestamp(period_start)
    out["duzeltmeler"] = _fixes({c: out[c] != b[c] for c in text}, b.index)
    return out.reset_index(drop=True)


def clean_holidays(holidays: pd.DataFrame) -> pd.DataFrame:
    """Gün başına tek satır; aynı gündeki farklı tatil adları ve türleri korunur."""
    h = holidays.assign(tarih=holidays["tarih"].map(iso_date),
                        tatil_adi=holidays["tatil_adi"].str.strip())
    h = h.drop_duplicates(["tarih", "tatil_adi"], keep="last")
    join = lambda values: "; ".join(dict.fromkeys(values))
    return h.groupby("tarih", as_index=False).agg(
        tatil_adi=("tatil_adi", join), tur=("tur", join), tatil_sayisi=("tatil_adi", "size"))


def clean_rates(rates: pd.DataFrame) -> pd.DataFrame:
    """Dönem başına tek kur; güncellenmiş dosya gelirse son gelen geçerlidir."""
    r = rates.drop_duplicates("donem", keep="last").sort_values("donem")
    return r.reset_index(drop=True)


def clean_sales(sales: pd.DataFrame, rates: pd.DataFrame,
                customer_map: pd.DataFrame) -> pd.DataFrame:
    """Kabul edilen temiz satırlar; ham değerler ``*_ham`` sütunlarında korunur.

    ``sales``: ``load_dataset`` çıktısı. Tekrar, çakışma, karantina ve reddedilen (kuru
    olmayan dahil) satırlar ``_durum`` ile ayrılmıştır. Tutarlar DECIMAL hesaplanır.
    """
    s = sales[sales["_durum"] == "kabul"]
    month = s["_zaman"].dt.strftime("%Y-%m")
    by_month = dict(zip(rates["donem"], rates["usd_try_ortalama"]))
    rate = pd.Series("1", index=s.index, dtype=object)
    usd = s["para_birimi"] == "USD"
    rate[usd] = month[usd].map(by_month)

    numbers = pd.to_numeric(s["_musteri"], errors="coerce").astype("Int64")
    raw = pd.DataFrame(s["_ham"].tolist(), columns=RAW_COLUMNS, index=s.index)
    person = dict(zip(customer_map["musteri_no"], customer_map["kisi_no"]))
    price = s["_fiyat_duzeltilmis"].map("{:.2f}".format)
    price_tl = [Decimal(p) * Decimal(r) for p, r in zip(price, rate)]
    net = [((1 if kind == "SATIS" else -1) * int(qty) * unit * (1 - Decimal(discount)))
           .quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)
           for kind, qty, unit, discount in zip(
               s["islem_tipi"], s["_adet"], price_tl, s["indirim_orani"])]
    clock = s["tarih"].str.extract(r"(\d{2}:\d{2}(?::\d{2})?)$", expand=False).fillna("")

    out = pd.DataFrame({
        "siparis_no": s["siparis_no"],
        "satir_no": s["satir_no"].astype(int),
        "islem_tipi": s["islem_tipi"],
        "tarih": s["_zaman"].dt.strftime("%Y-%m-%d"),
        "tarih_ham": s["tarih"],
        "saat": clock,  # Türkçe ay adlı satırlarda saat kaynakta yok; uydurulmaz.
        "sube_kodu": s["_sube"],
        "sube_kodu_ham": s["sube_kodu"],
        "musteri_no": numbers,
        "anonim": s["_musteri"] == "ANONIM",
        "kisi_no": numbers.map(person).astype("Int64"),
        "crm_kaydi_yok": numbers.notna() & ~numbers.isin(customer_map["musteri_no"]),
        "urun_kodu": s["urun_kodu"],
        "adet": s["_adet"].astype(int),
        "birim_fiyat_ham": s["birim_fiyat"],
        "birim_fiyat": price,
        "para_birimi": s["para_birimi"],
        "kur": rate,
        "birim_fiyat_tl": [str(v) for v in price_tl],
        "indirim_orani": s["indirim_orani"],
        "odeme_tipi": s["odeme_tipi"],
        "net_tutar_tl": net,
        "uyari_seviyesi": s["_seviye"],
        "inceleme_notu": s["_inceleme_notu"],
        "duzeltme_gerekcesi": s["_duzeltme_gerekcesi"],
        "kaynak_dosya": s["_kaynak_dosya"],
        "kaynak_satir": s["_kaynak_satir"],
    })
    out["duzeltmeler"] = _fixes({
        "tarih": ~s["_bicim"].isin(["iso_saatli", "iso"]),
        "sube_kodu": s["sube_kodu"] != s["_sube"],
        "birim_fiyat": s["_fiyat_durumu"] == "duzeltildi",
        "musteri_id": raw["musteri_id"] != s["_musteri"],
        "satir_no": raw["satir_no"].astype(str) != s["satir_no"].astype(str),
    }, s.index)
    return out.reset_index(drop=True)
