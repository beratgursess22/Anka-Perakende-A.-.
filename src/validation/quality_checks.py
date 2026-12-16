"""Veri kalitesi kontrolleri. Tüm satır sayıları verilen veriden hesaplanır."""
from dataclasses import dataclass

import pandas as pd

from src.transform.masking import mask_email, mask_phone
from src.transform.price_correction import CORRECTED
from src.validation.dataset import SALES_KEY, Dataset

SALES_FILE, CRM_FILE = "satislar.csv", "musteriler.jsonl"
XLSX_FILE, HOLIDAY_FILE = "urunler_subeler.xlsx", "resmi_tatiller.csv"
SENTINEL_QUANTITY = 999


@dataclass
class Issue:
    """Kalite tablosunun bir satırı."""

    kind: str          # Hata | Biçim | Yapısal | Analitik risk
    source: str
    column: str
    description: str
    count: int
    unit: str
    examples: str
    solution: str
    rationale: str
    risk: str
    needs_approval: bool = False


def _examples(frame: pd.DataFrame, columns: list[str], limit: int = 3) -> str:
    return "\n".join(
        " | ".join(f"{c}={row[c]}" for c in columns)
        for _, row in frame.head(limit).iterrows())


def _money(value: float) -> str:
    return f"{value:,.2f} TL"


def sales_issues(data: Dataset) -> list[Issue]:
    s = data.sales
    cols = ["siparis_no", "satir_no", "islem_tipi"]
    dup = s[s["_tekrar"]]
    non_iso = s[~s["_bicim"].isin(["iso_saatli", "iso"])]
    month_name = s[s["_bicim"] == "turkce_ay"]
    branch = s[s["sube_kodu"] != s["_sube"]]
    price = s[s["_fiyat_durumu"] == CORRECTED]
    quantity = s[s["_adet"] == SENTINEL_QUANTITY]
    numeric_id = s[s["musteri_id"] != "ANONIM"]
    anonymous = s[s["musteri_id"] == "ANONIM"]
    return [
        Issue("Hata", SALES_FILE, "tüm sütunlar",
              "Birebir tekrar eden satır (her tekrar grubunda 2 kopya). "
              f"Fazla kopyaların net etkisi {_money(dup['_net'].sum())}.",
              len(dup), "fazla satır", _examples(dup, cols + ["tarih", "urun_kodu"]),
              "Birebir kopyayı bir kez say; atılan kopyayı red tablosuna nedeniyle yaz.",
              "STANDARTLAR.md: birebir tekrar eden kaynak satırlar sayılmaz.",
              "Tekilleştirme biçim dönüşümünden sonra iş anahtarıyla da yapılmalı; "
              "yeni dosyada aynı satır farklı yazımla gelebilir."),
        Issue("Biçim", SALES_FILE, "tarih",
              f"3 tarih biçimi: ISO, gg.aa.yyyy ss:dd ve Türkçe ay adı "
              f"({len(month_name)} satırda saat bilgisi yok). Tanınamayan: "
              f"{int((s['_bicim'] == 'taninmadi').sum())}.",
              len(non_iso), "ISO dışı satır", _examples(non_iso, cols + ["tarih"]),
              "Biçim başına katı ayrıştırma (gün önce); tanınmayan tarih reddedilir.",
              "Noktalı biçimde gün değeri 31'e kadar çıkıyor, ay 12'yi aşmıyor.",
              "Saatsiz satırlarda saat analizi yapılamaz; gün düzeyi etkilenmez."),
        Issue("Biçim", SALES_FILE, "sube_kodu",
              f"8 şube {s['sube_kodu'].nunique()} farklı yazımla geliyor (SB07, sb07, "
              f"Şube 7, Beşiktaş). Eşlenemeyen: {int(s['_sube'].isna().sum())}.",
              len(branch), "standart dışı satır", _examples(branch, cols + ["sube_kodu", "_sube"]),
              "Kod, 'Şube N' ve şube adı kurallarıyla SB0x'e eşle.",
              "Subeler sayfasındaki adlar ve kod numaralarıyla tamamı eşleşiyor.",
              "Yeni şube adı Subeler sayfası olmadan gelirse satır reddedilip raporlanmalı."),
        Issue("Hata", SALES_FILE, "birim_fiyat",
              "Fiyat, aynı ürün-ay medyanının tam 100 katı (ondalık kayması). "
              f"Mevcut net etki {_money(price['_net'].sum())}; 100'e bölünürse "
              f"{_money(price['_net'].sum() / 100)}.",
              len(price), "satır",
              _examples(price, cols + ["urun_kodu", "birim_fiyat", "_fiyat_orani"]),
              "K2 (koşullu onay): 100'e böl; ham ve düzeltilmiş fiyatı ayrı tut, gerekçeyi kaydet.",
              "Her satırda değer/100, aynı ürün-ay-para birimindeki satış fiyatına birebir eşit.",
              "O ay o üründe başka satış yoksa hata yakalanamaz; doğrulanamayan satır işaretlenir."),
        Issue("Hata", SALES_FILE, "adet",
              "adet = 999; diğer tüm satırlar 1–15 aralığında. "
              f"Net etki {_money(quantity['_net'].sum())}. Hiçbirinin iadesi yok.",
              len(quantity), "satır",
              _examples(quantity, cols + ["urun_kodu", "adet", "musteri_id"]),
              "K1 (onaylandı): karantina; kural config/kalite_kurallari.json, kayıt silinmez.",
              "999 bir yer tutucu/test değeri görünümünde; gerçek adet veriden türetilemiyor.",
              "Gerçek toplu satışsa ciro ve v_kontrol_islem sayıları eksik çıkar."),
        Issue("Biçim", SALES_FILE, "musteri_id",
              "Satışta müşteri numarası çıplak sayı (278), CRM'de MUS-000278. "
              "Dönüşümden sonra eşleşmeyen numara yok.",
              len(numeric_id), "satır", _examples(numeric_id, cols + ["musteri_id"]),
              "CRM numarasından MUS- önekini ve sıfırları atarak tamsayıyla eşle.",
              "v_kontrol_musteri de tamsayı numara istiyor.",
              "Yeni satış dosyası henüz CRM'de olmayan müşteri içerebilir."),
        Issue("Yapısal", SALES_FILE, "musteri_id",
              "Anonim satış. Hata değildir, ciroya dahildir.",
              len(anonymous), "satır", _examples(anonymous, cols + ["musteri_id"]),
              "Boyutta 'Anonim' üyesine bağla.", "BENIOKU.md anonim satışı tanımlıyor.",
              "Tekil müşteri ve segment analizlerinde hariç tutulmalı."),
    ]


def customer_issues(data: Dataset) -> list[Issue]:
    c, s = data.customers, data.sales
    size = c.groupby("_kisi")["_kisi"].transform("size")
    dup = c[size > 1].sort_values(["_kisi", "_no"])
    extra = len(dup) - dup["_kisi"].nunique()
    sales_of_dups = int(pd.to_numeric(s["musteri_id"], errors="coerce").isin(dup["_no"]).sum())
    mail_dups = int(c.loc[c["_eposta"] != "", "_eposta"].duplicated().sum())
    phone_dups = int(c.loc[c["_telefon"] != "", "_telefon"].duplicated().sum())

    canonical_city = c.groupby("_sehir")["adres.sehir"].agg(lambda v: v.value_counts().index[0])
    city = c[c["adres.sehir"] != c["_sehir"].map(canonical_city)]
    segment = c[~c["segment"].isin(["Bireysel", "Öğrenci", "Kurumsal"])]
    name = c[c["ad_soyad"] == c["ad_soyad"].str.upper()]
    mail = c[c["iletisim.eposta"] != c["_eposta"]]
    no_phone = c[c["_telefon"] == ""]
    dotted_date = c[c["kayit_tarihi"].str.contains(".", regex=False)]
    no_birth = c[c["dogum_yili"].isna()]
    corporate_only = bool((no_birth["_segment"] == "kurumsal").all()
                          and no_birth["cinsiyet"].isna().all())
    show = ["musteri_no", "ad_soyad"]

    return [
        Issue("Hata", CRM_FILE, "iletisim.eposta, iletisim.telefon",
              f"Aynı kişiye birden fazla kayıt: {dup['_kisi'].nunique()} kişi, {len(dup)} kayıt. "
              f"E-posta eşleşmesi {mail_dups}, telefon eşleşmesi {phone_dups} fazla kayıt. "
              f"Bu kayıtlara bağlı satış satırı: {sales_of_dups}.",
              extra, "fazla kayıt", _examples(dup.assign(_eposta=dup["_eposta"].map(mask_email),
                              _telefon=dup["_telefon"].map(mask_phone)),
                        show + ["_eposta", "_telefon"], 4),
              "K3: e-posta/telefon eşitliği aday üretir; ad, tip, doğum yılı, cinsiyet, telefon ve "
              "e-posta çelişmiyorsa birleştir, çelişiyorsa incelemeye ayır.",
              "Eşleşen çiftlerde ad, şehir, segment ve cinsiyet farklılaşmıyor. "
              "Yalnız ad eşitliği kullanılamaz (adaşlar var).",
              "Bilgisi gerçekten değişen kişi (ör. yeni telefon) ayrı kalır; incelemeyle birleştirilir."),
        Issue("Biçim", CRM_FILE, "adres.sehir",
              f"{c['_sehir'].nunique()} şehir {c['adres.sehir'].nunique()} farklı yazımla geliyor.",
              len(city), "standart dışı kayıt", _examples(city, show + ["adres.sehir"]),
              "Türkçe'ye duyarlı anahtarla eşleyip tek yazıma çevir.",
              "İ/I dönüşümü yanlış yapılırsa İzmir iki ayrı şehir olur.",
              "Yeni şehirde kanonik yazım sözlükte bulunmayabilir."),
        Issue("Biçim", CRM_FILE, "segment",
              f"3 segment {c['segment'].nunique()} farklı yazımla geliyor.",
              len(segment), "standart dışı kayıt", _examples(segment, show + ["segment"]),
              "Bireysel / Öğrenci / Kurumsal değerlerine eşle.",
              "Segment iş sorusu 3'ü doğrudan etkiliyor.",
              "Tanınmayan yeni segment raporlanmalı."),
        Issue("Biçim", CRM_FILE, "ad_soyad", "Ad tamamen büyük harf.",
              len(name), "kayıt", _examples(name, show),
              "Kişi boyutunda ilk kaydın yazımını kullan.", "Yalnızca görünümü etkiler.",
              "Otomatik baş harf büyütme Türkçe İ/ı'da hata üretebilir."),
        Issue("Biçim", CRM_FILE, "iletisim.eposta", "E-postada büyük harf.",
              len(mail), "kayıt", _examples(mail.assign(maskeli=mail["_eposta"].map(mask_email).str.upper()),
                        ["musteri_no", "maskeli"]),
              "Küçük harfe çevir (eşleştirme öncesi).", "Kişi eşleştirmesi için gerekli.",
              "Düşük."),
        Issue("Biçim", CRM_FILE, "iletisim.telefon",
              f"3 telefon biçimi (+90, 0…, parantezli); ayrıca {len(no_phone)} boş.",
              len(no_phone), "boş kayıt", _examples(no_phone, show + ["iletisim.telefon"]),
              "Son 10 haneye indir; boşsa NULL bırak.", "Uydurma değer atanmaz.",
              "Telefonsuz kayıt yalnızca e-postayla eşleşebilir."),
        Issue("Biçim", CRM_FILE, "kayit_tarihi", "İki tarih biçimi (ISO ve gg.aa.yyyy).",
              len(dotted_date), "noktalı biçimli kayıt",
              _examples(dotted_date, show + ["kayit_tarihi"]),
              "Aynı ayrıştırıcıyla DATE'e çevir.", "Kişi düzeyinde en erken tarih alınır.",
              "Düşük."),
        Issue("Yapısal", CRM_FILE, "dogum_yili, cinsiyet",
              "Boş doğum yılı ve cinsiyet; "
              + ("tamamı Kurumsal müşteri (beklenen durum)." if corporate_only
                 else "bir kısmı bireysel müşteri."),
              len(no_birth), "kayıt", _examples(no_birth, show + ["segment"]),
              "NULL bırak; doldurma.", "Tüzel kişinin doğum yılı/cinsiyeti olmaz.",
              "Yaş/cinsiyet analizinde Kurumsal hariç tutulmalı."),
    ]


def reference_issues(data: Dataset) -> list[Issue]:
    p, h, s = data.products, data.holidays, data.sales
    canonical = ["Elektronik", "Ev & Yaşam", "Giyim", "Kozmetik", "Kırtasiye", "Spor & Outdoor"]
    category = p[~p["kategori"].isin(canonical)]
    category_rows = int(s["urun_kodu"].isin(category["urun_kodu"]).sum())
    cost = p[p["baz_maliyet_tl"].isna()]
    holiday = h[h["tarih"].duplicated(keep=False)]
    forecast = h[h["tarih"].between("2025-07-01", "2025-09-30")]
    new_branch = data.branches[data.branches["acilis_tarihi"] >= pd.Timestamp("2023-01-01")]
    new_branch_rows = int(s["_sube"].isin(new_branch["sube_kodu"]).sum())
    returns = s[(s["islem_tipi"] == "IADE") & ~s["_tekrar"]]
    sales = s[(s["islem_tipi"] == "SATIS") & ~s["_tekrar"]]
    pairs = returns.merge(sales[SALES_KEY[:2] + ["_gun"]], on=SALES_KEY[:2], suffixes=("", "_satis"))
    lag = (pairs["_gun"] - pairs["_gun_satis"]).dt.days
    show = ["urun_kodu", "urun_adi", "kategori"]

    return [
        Issue("Biçim", XLSX_FILE, "Urunler.kategori",
              f"6 kategori {p['kategori'].nunique()} farklı yazımla geliyor (büyük harf, "
              f"sondaki boşluk, 've'). Bu ürünlerin satış satırı: {category_rows}.",
              len(category), "ürün", _examples(category, show),
              "6 standart kategoriye eşle ('ve' → '&').",
              "STANDARTLAR.md cevaplarda standart yazım istiyor.",
              "Tanınmayan yeni kategori sessizce eşlenmemeli."),
        Issue("Hata", XLSX_FILE, "Urunler.baz_maliyet_tl", "Ürün maliyeti boş.",
              len(cost), "ürün", _examples(cost, show), "NULL bırak ve belgele.",
              "Ciro ve iade soruları maliyet kullanmıyor.",
              "Kârlılık analizi eklenirse bu ürünler hariç kalır."),
        Issue("Yapısal", XLSX_FILE, "Urunler (üst satırlar)",
              "Başlıktan önce 2 açıklama satırı, 1 boş satır ve birleştirilmiş hücre.",
              3, "başlık öncesi satır", "Anka Perakende A.Ş. — Ürün Kartları",
              "Başlık satırını 'urun_kodu' hücresiyle bul.",
              "Sabit satır numarası yeni dosyada kırılabilir.",
              "Sütun adı değişirse okuma açık hata verir."),
        Issue("Yapısal", SALES_FILE, "dosya kodlaması",
              "satislar.csv cp1254; diğer metin dosyaları UTF-8.",
              len(s), "satır", "UTF-8 ile okunursa 'Şube' çözülemez.",
              "Önce UTF-8, olmazsa cp1254 dene.", "Yeni dosyalar iki kodlamayla da gelebilir.",
              "Üçüncü bir kodlama cp1254 olarak yanlış okunabilir."),
        Issue("Hata", HOLIDAY_FILE, "tarih",
              "Aynı tarihte iki tatil (2023-04-23: Ramazan 3. Gün ve 23 Nisan).",
              len(holiday), "satır", _examples(holiday, ["tarih", "tatil_adi", "tur"]),
              "Tarih boyutunda gün başına tek satır; tatil adlarını birleştir.",
              "Aksi halde join satış satırlarını ikiye katlar.", "Düşük."),
        Issue("Analitik risk", HOLIDAY_FILE, "tarih",
              "Tahmin dönemi (Temmuz–Eylül 2025) için tatil kaydı yok; dosya 2025-06-09'da bitiyor.",
              len(forecast), "tahmin dönemi satırı", "Beklenen: 2025-07-15, 2025-08-30",
              "Tatil değişkeni kullanılacaksa güncel dosyayı bekle veya sabit tarihleri ekle.",
              "K4 (onaylandı): ambar yalnızca kaynaktan beslenir, manuel veri eklenmez.",
              "Tatil değişkenli model gelecek dönemi 'tatilsiz' sanabilir."),
        Issue("Analitik risk", XLSX_FILE, "Subeler.acilis_tarihi",
              "Dönem içinde açılan şube: " + ", ".join(
                  f"{r.sube_kodu} ({r.acilis_tarihi:%Y-%m})" for r in new_branch.itertuples()) + ".",
              new_branch_rows, "satış satırı", _examples(new_branch, ["sube_kodu", "sube_adi"]),
              "Yıllık karşılaştırmada ve tahminde bu etkiyi belirt.",
              "Yeni şube büyümesi organik büyümeden ayrılmalı.",
              "Tahmin eğiliminin fazla yüksek çıkması."),
        Issue("Analitik risk", SALES_FILE, "islem_tipi, tarih",
              f"İadeler satıştan {int(lag.min())}–{int(lag.max())} gün sonra geliyor; son ayın "
              "satışlarının iadeleri henüz dosyada yok.",
              len(returns), "iade satırı",
              _examples(pairs, ["siparis_no", "satir_no", "tarih", "_gun_satis"]),
              "İadeyi kendi tarihine yaz (tanım gereği); tahmin raporunda belirt.",
              "Net satış iade tarihinde düşer.",
              "Yeni dosyadaki iade, ambardaki eski satışa başvurur; ETL bunu desteklemeli."),
    ]


def clean_checks(data: Dataset) -> list[tuple[str, int]]:
    """Araştırılan ve sorun çıkmayan başlıklar: (kontrol, ihlal eden satır sayısı)."""
    s = data.sales[~data.sales["_tekrar"]]
    sales, returns = s[s["islem_tipi"] == "SATIS"], s[s["islem_tipi"] == "IADE"]
    m = returns.merge(sales, on=["siparis_no", "satir_no"], how="left", suffixes=("", "_s"))
    matched = m[m["_zaman_s"].notna()]
    ids = pd.to_numeric(s.loc[s["musteri_id"] != "ANONIM", "musteri_id"])
    launch = dict(zip(data.products["urun_kodu"], data.products["lansman_tarihi"]))
    opening = dict(zip(data.branches["sube_kodu"], data.branches["acilis_tarihi"]))
    order = sales.groupby("siparis_no")[["_sube", "musteri_id", "_gun", "odeme_tipi"]].nunique()
    registered = dict(zip(data.customers["_no"], data.customers["kayit_tarihi"]
                          .map(lambda v: pd.to_datetime(v, dayfirst="." in v))))
    checks = [
        ("Aynı iş anahtarıyla çelişen satır", int(s.duplicated(SALES_KEY).sum())),
        ("Satışı bulunmayan iade", int(m["_zaman_s"].isna().sum())),
        ("Satış adedini aşan iade", int((matched["_adet"] > matched["_adet_s"]).sum())),
        ("Satıştan önce tarihli iade", int((matched["_gun"] < matched["_gun_s"]).sum())),
    ]
    checks += [(f"İadede {c} farkı", int((matched[c] != matched[f"{c}_s"]).sum()))
               for c in ["urun_kodu", "_sube", "musteri_id", "_fiyat", "_indirim"]]
    checks += [
        ("Sipariş içinde şube/müşteri/gün/ödeme çelişkisi", int((order > 1).any(axis=1).sum())),
        ("Tanımsız ürün kodu", int((~s["urun_kodu"].isin(data.products["urun_kodu"])).sum())),
        ("CRM'de olmayan müşteri", int((~ids.isin(data.customers["_no"])).sum())),
        ("TRY dışı para birimi", int((s["para_birimi"] != "TRY").sum())),
        ("İndirim oranı [0, 1) dışında", int((~s["_indirim"].between(0, 0.999)).sum())),
        ("Sıfır/negatif/sayısal olmayan adet veya fiyat",
         int((~((s["_adet"] > 0) & (s["_fiyat"] > 0))).sum())),
        ("Lansmandan önce satış", int((s["_gun"] < s["urun_kodu"].map(launch)).sum())),
        ("Şube açılmadan satış", int((s["_gun"] < s["_sube"].map(opening)).sum())),
        ("Müşteri kaydından önce işlem",
         int((s["_gun"] < pd.to_numeric(s["musteri_id"], errors="coerce").map(registered)).sum())),
        ("Tekrarlanan ürün kodu", int(data.products["urun_kodu"].duplicated().sum())),
        ("Tekrarlanan CRM kayıt numarası", int(data.customers["_no"].duplicated().sum())),
        ("Kur dosyasında tekrarlanan dönem", int(data.rates["donem"].duplicated().sum())),
    ]
    return checks


def run_all_checks(data: Dataset) -> list[Issue]:
    return sales_issues(data) + customer_issues(data) + reference_issues(data)
