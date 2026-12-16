"""23 kalite sorunu için çözüm, fonksiyon, doğrulama ve test eşlemesi.

``residual`` temizlik sonrası kalan ihlal sayısını gerçek veriden hesaplar (0 beklenir).
"""
from collections.abc import Callable
from dataclasses import dataclass

from src.validation.export_cleaned import Cleaned

FIXED, KEPT, OPEN = "Giderildi", "Korunuyor (bilinçli)", "Açık risk (sonraki aşama)"


@dataclass
class Control:
    solution: str
    function: str   # src. altında modül.fonksiyon
    test: str       # tests/test_cleaning.py içindeki test
    residual: Callable[[Cleaned], int]
    state: str
    decision: str


def _t(result: Cleaned, name: str):
    return result.tables[name]


def _sales(r: Cleaned):
    return _t(r, "satislar_cleaned")


def _crm(r: Cleaned):
    return _t(r, "musteriler_cleaned")


def _nines(r: Cleaned) -> int:
    return int((_sales(r)["adet"] == 999).sum())


def _scaled_prices(r: Cleaned) -> int:
    """Temiz veride ürün-ay-para birimi en düşüğünün 10 katını aşan satış fiyatı."""
    s = _sales(r)[_sales(r)["islem_tipi"] == "SATIS"]
    price = s["birim_fiyat"].astype(float)
    lowest = price.groupby([s["urun_kodu"], s["tarih"].str[:7], s["para_birimi"]]).transform("min")
    return int((price > 10 * lowest).sum())


def _linked_returns(r: Cleaned) -> int:
    s = _sales(r)
    keys = ["siparis_no", "satir_no"]
    m = s[s["islem_tipi"] == "IADE"].merge(s[s["islem_tipi"] == "SATIS"][keys], on=keys,
                                           how="left", indicator=True)
    return int((m["_merge"] != "both").sum())


DATE = r"\d{4}-\d{2}-\d{2}"
CONTROLS: list[Control] = [
    Control("Birebir ve farklı yazımlı kopya bir kez sayılır", "validation.quarantine.classify",
            "test_dq01", lambda r: int(_sales(r).duplicated(["siparis_no", "satir_no", "islem_tipi"]).sum()),
            FIXED, "STANDARTLAR"),
    Control("Tarih ISO; bilinmeyen saat boş", "transform.normalize.parse_date", "test_dq02",
            lambda r: int((~_sales(r)["tarih"].str.fullmatch(DATE)).sum()), FIXED, "Aşama 1"),
    Control("SB0x koduna eşlendi", "transform.normalize.normalize_branch", "test_dq03",
            lambda r: int((~_sales(r)["sube_kodu"].isin(_t(r, "subeler_cleaned")["sube_kodu"])).sum()),
            FIXED, "Aşama 1"),
    Control("100'e bölündü; ham fiyat ve gerekçe saklandı", "transform.price_correction.correct_prices",
            "test_dq04", _scaled_prices,
            FIXED, "K2"),
    Control("Karantina (data/rejected/karantina.csv)", "validation.quarantine.classify", "test_dq05",
            _nines, FIXED, "K1"),
    Control("Tamsayı müşteri no; CRM ile eşleşme", "transform.cleaning.clean_sales", "test_dq06",
            lambda r: int((~_sales(r)["musteri_no"].dropna().isin(_crm(r)["musteri_no"])).sum()),
            FIXED, "Aşama 1"),
    Control("anonim=True; müşteri no boş, ciroya dahil", "transform.cleaning.clean_sales", "test_dq07",
            lambda r: int((_sales(r)["anonim"] != _sales(r)["musteri_no"].isna()).sum()), KEPT, "BENIOKU"),
    Control("Çelişkisiz adaylar tek kişi; kayıtlar korunur",
            "transform.entity_resolution.build_customer_map", "test_dq08",
            lambda r: abs(len(_t(r, "musteri_esleme")) - len(_crm(r))), FIXED, "K3"),
    Control("Referans il listesine eşlendi", "transform.cleaning.clean_customers", "test_dq09",
            lambda r: int(_crm(r)["taninmayan"].str.contains("sehir").sum()), FIXED, "Aşama 1.1"),
    Control("Üç segmente eşlendi", "transform.cleaning.clean_customers", "test_dq10",
            lambda r: int((~_crm(r)["segment"].isin(["Bireysel", "Öğrenci", "Kurumsal"])).sum()),
            FIXED, "Aşama 1.1"),
    Control("Türkçe İ/I kuralıyla baş harf büyük", "transform.cleaning.turkish_title", "test_dq11",
            lambda r: int((_crm(r)["ad_soyad"] == _crm(r)["ad_soyad"].str.upper()).sum()),
            FIXED, "Aşama 1.1"),
    Control("Küçük harf", "transform.normalize.normalize_email", "test_dq12",
            lambda r: int((_crm(r)["eposta"] != _crm(r)["eposta"].str.lower()).sum()), FIXED, "Aşama 1"),
    Control("10 hane; boşlar boş kaldı", "transform.normalize.normalize_phone", "test_dq13",
            lambda r: int((~_crm(r)["telefon"].str.fullmatch(r"(\d{10})?")).sum()), FIXED, "Aşama 1"),
    Control("ISO tarih", "transform.cleaning.clean_customers", "test_dq14",
            lambda r: int((~_crm(r)["kayit_tarihi"].str.fullmatch(DATE)).sum()), FIXED, "Aşama 1"),
    Control("Doldurulmadı (tamamı Kurumsal)", "transform.cleaning.clean_customers", "test_dq15",
            lambda r: abs(int(_crm(r)["dogum_yili"].isna().sum() - r.data.customers["dogum_yili"].isna().sum())),
            KEPT, "Aşama 1.1"),
    Control("6 standart kategori", "transform.cleaning.clean_products", "test_dq16",
            lambda r: int((_t(r, "urunler_cleaned")["taninmayan"] != "").sum()), FIXED, "Aşama 1.1"),
    Control("Boş bırakıldı", "transform.cleaning.clean_products", "test_dq17",
            lambda r: abs(int(_t(r, "urunler_cleaned")["baz_maliyet_tl"].isna().sum()
                              - r.data.products["baz_maliyet_tl"].isna().sum())), KEPT,
            "Aşama 1.1"),
    Control("Başlık satırı sütun adıyla bulunur", "extract.readers.read_sheet", "test_dq18",
            lambda r: abs(len(_t(r, "urunler_cleaned")) - r.data.products["urun_kodu"].nunique()),
            FIXED, "Aşama 1"),
    Control("UTF-8, olmazsa cp1254; çıktılar UTF-8", "extract.readers.detect_encoding", "test_dq19",
            lambda r: int((~_sales(r)["odeme_tipi"].isin(
                ["Kredi Kartı", "Mobil Ödeme", "Nakit", "Havale/EFT"])).sum()), FIXED, "Aşama 1"),
    Control("Gün başına tek satır; iki ad da korunur", "transform.cleaning.clean_holidays", "test_dq20",
            lambda r: int(_t(r, "resmi_tatiller_cleaned")["tarih"].duplicated().sum()), FIXED, "Aşama 1.1"),
    Control("Veri eklenmedi; tahmin aşamasında değerlendirilecek", "transform.cleaning.clean_holidays",
            "test_dq21", lambda r: int((_t(r, "resmi_tatiller_cleaned")["tarih"] > "2025-06-30").sum()),
            OPEN, "K4"),
    Control("donem_icinde_acildi bayrağı", "transform.cleaning.clean_branches", "test_dq22",
            lambda r: abs(len(_t(r, "subeler_cleaned")) - r.data.branches["sube_kodu"].nunique()), OPEN,
            "Aşama 1"),
    Control("İade kendi tarihinde; satış bağı doğrulandı", "transform.cleaning.clean_sales", "test_dq23",
            _linked_returns, OPEN, "BENIOKU"),
]
