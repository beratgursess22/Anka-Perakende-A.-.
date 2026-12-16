"""Karar raporları: docs/k1_adet_999.md, k2_fiyat_duzeltme.md, k3_musteri_eslestirme.md.

Kullanım: python -m src.validation.decision_reports --girdi data/raw
Maskesiz eşleme tablosu data/exports/ altına yazılır (git dışı).
"""
import argparse
from pathlib import Path

import pandas as pd

from src.transform.entity_resolution import MERGED, REVIEW, build_customer_map
from src.transform.masking import mask_email, mask_phone
from src.transform.normalize import match_key
from src.transform.price_correction import CORRECTED, UNVERIFIED
from src.validation.dataset import Dataset, load_dataset

SUSPECT_QUANTITY = 999
CATEGORIES = ["Elektronik", "Ev & Yaşam", "Giyim", "Kozmetik", "Kırtasiye", "Spor & Outdoor"]
TYPES = {"bireysel": "Bireysel", "kurumsal": "Kurumsal", "ogrenci": "Öğrenci", "anonim": "Anonim"}


def _table(headers: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


def _tl(value: float) -> str:
    return f"{value:,.2f}"


def _category(raw: str) -> str:
    keys = {match_key(c): c for c in CATEGORIES}
    return keys.get(match_key(raw).replace(" ve ", " & "), raw)


def _clean_sales(data: Dataset) -> pd.DataFrame:
    """Tekrarsız satışlar; müşteri tipi eklenmiş."""
    s = data.sales[~data.sales["_tekrar"]].copy()
    types = dict(zip(data.customers["_no"].astype(str), data.customers["_segment"]))
    s["tip"] = s["musteri_id"].map(types).fillna("anonim").map(TYPES)
    return s


def k1_report(data: Dataset) -> str:
    s = _clean_sales(data)
    suspects = s[s["_adet"] == SUSPECT_QUANTITY]
    normal = s[(s["_adet"] != SUSPECT_QUANTITY) & (s["islem_tipi"] == "SATIS")]
    products = data.products.set_index("urun_kodu")
    branches = dict(zip(data.branches["sube_kodu"], data.branches["sube_adi"]))
    holidays = set(data.holidays["tarih"])
    returns = s[s["islem_tipi"] == "IADE"]

    main_rows, comparison, order_rows = [], [], []
    for _, r in suspects.iterrows():
        linked = returns[(returns["siparis_no"] == r["siparis_no"]) & (returns["satir_no"] == r["satir_no"])]
        customer = "ANONIM" if r["musteri_id"] == "ANONIM" else f"MUS-{int(r['musteri_id']):06d}"
        main_rows.append([
            r["siparis_no"], r["satir_no"], r["tarih"], f"{r['urun_kodu']} {products.at[r['urun_kodu'], 'urun_adi']}",
            _category(products.at[r["urun_kodu"], "kategori"]), customer, r["tip"],
            f"{r['_sube']} {branches[r['_sube']]}", r["adet"], _tl(r["_fiyat"]), r["indirim_orani"],
            _tl(r["_net_duzeltilmis"]), "yok" if linked.empty else f"{len(linked)} satır"])

        same = normal[normal["urun_kodu"] == r["urun_kodu"]]
        history = normal[normal["musteri_id"] == r["musteri_id"]] if r["musteri_id"] != "ANONIM" else normal[:0]
        comparison.append([
            r["siparis_no"], r["urun_kodu"], len(same), int(same["_adet"].median()), int(same["_adet"].max()),
            int(same.loc[same["tip"] == r["tip"], "_adet"].max()),
            f"{int(history['_adet'].max())} ({len(history)} satır)" if len(history) else "geçmiş yok",
            f"{r['_fiyat_orani']:.2f}", "evet" if str(r["_gun"].date()) in holidays else "hayır"])

        others = normal[(normal["siparis_no"] == r["siparis_no"])]
        order_rows.append([r["siparis_no"], len(others),
                           ", ".join(f"{u}×{int(a)}" for u, a in zip(others["urun_kodu"], others["_adet"])) or "tek satır"])

    by_type = normal.groupby("tip")["_adet"].agg(["count", "min", "median", "max"])
    keep = s.groupby(s["_zaman"].dt.strftime("%Y-%m"))["_net_duzeltilmis"].sum()
    drop = s[s["_adet"] != SUSPECT_QUANTITY].groupby(s["_zaman"].dt.strftime("%Y-%m"))["_net_duzeltilmis"].sum()
    monthly = [[m, _tl(keep[m]), _tl(drop[m]), _tl(keep[m] - drop[m]), f"%{(keep[m] / drop[m] - 1) * 100:.1f}"]
               for m in keep.index]
    totals = []
    for label, months in [(y, [m for m in keep.index if m.startswith(y)]) for y in ("2023", "2024", "2025")] \
            + [("Toplam", list(keep.index))]:
        a, b = keep[months].sum(), drop[months].sum()
        totals.append([label, _tl(a), _tl(b), _tl(a - b), f"%{(a / b - 1) * 100:.2f}"])

    return_rate = len(returns) / (s["islem_tipi"] == "SATIS").sum()
    gap = int(s["_adet"].between(16, SUSPECT_QUANTITY - 1).sum())
    out = [
        "# K1 — `adet = 999` incelemesi",
        "Durum: **karar B (karantina) olarak onaylandı**. Bu dosya `python -m src.validation.decision_reports` ile üretilir.",
        "Tabanda birebir tekrarlar atılmış ve onaylanan K2 fiyat düzeltmesi uygulanmıştır. "
        f"`adet = 99` olan satır sayısı: {int((s['_adet'] == 99).sum())}.",
        "## 1. Kayıtlar",
        _table(["Sipariş", "Satır", "Tarih", "Ürün", "Kategori", "Müşteri", "Tip", "Şube", "Adet",
                "Birim fiyat", "İndirim", "Net (TL)", "İade"], main_rows),
        "## 2. Aynı ürünün normal satışlarıyla karşılaştırma",
        "999'lu satırlar hariç, yalnızca `SATIS` satırları.",
        _table(["Sipariş", "Ürün", "Ürün satır sayısı", "Medyan adet", "En yüksek", "Aynı tipte en yüksek",
                "Müşterinin en yüksek adedi", "Fiyat / ürün-ay medyanı", "Tatil günü"], comparison),
        "### Müşteri tipine göre tüm normal satışlar",
        _table(["Tip", "Satır", "En az", "Medyan", "En çok"],
               [[t, int(r["count"]), int(r["min"]), int(r["median"]), int(r["max"])]
                for t, r in by_type.iterrows()]),
        "### Aynı siparişteki diğer satırlar",
        _table(["Sipariş", "Diğer satır", "Ürün×adet"], order_rows),
        "## 3. Kanıtlar",
        "**Veri hatasını destekleyenler**",
        f"- 16 ile 998 arasında adedi olan satır sayısı {gap}; dağılım 15'te bitip 999'a sıçrıyor.\n"
        "- Bireysel, öğrenci ve anonim satışlarda normal adet hiç 5'i geçmiyor; 999'lu satırların "
        f"{int((suspects['tip'] != 'Kurumsal').sum())} tanesi bu gruplarda.\n"
        "- Tek kurumsal satırda da (kurumsal en yüksek 15) değer 60 kattan fazla.\n"
        "- On satırın adedi birbirinin aynı (999): yer tutucu veya azami değer görünümü.\n"
        "- Aynı siparişlerdeki diğer satırlar normal adetlerde.",
        "**Hatayı kanıtlamayan veya karşı yönde olanlar**",
        f"- İade bulunmaması kanıt değildir: genel iade oranı %{return_rate * 100:.1f}, on satırda "
        f"hiç iade çıkmama olasılığı yaklaşık %{(1 - return_rate) ** len(suspects) * 100:.0f}.\n"
        "- Fiyat ve indirim normal; satırda adet dışında bozukluk yok.\n"
        "- Satırlar farklı tarih ve şubelere dağılmış; tek bir aktarım hatasına bağlanamıyor.\n"
        "- Stok, ödeme toplamı veya fiş toplamı verisi yok; gerçek adet doğrulanamıyor.",
        "**Sonuç:** Değerlerin hatalı olduğuna dair güçlü dolaylı kanıt var, kesin kanıt yok. "
        "Gerçek adedi gösteren hiçbir alan bulunmadığı için **adet düzeltme senaryosu uygulanmadı**.",
        "## 4. İş kuralları",
        "- `BENIOKU.md`: Satır net tutarı = adet × birim_fiyat × (1 − indirim_orani). Aykırı adet için kural yok.\n"
        "- `STANDARTLAR.md`: Yalnızca \"birebir tekrar eden kaynak satırlar sayılmaz\" deniyor; "
        "999 veya aykırı değer dışlaması yok.\n"
        "- Ödev yönergesi: \"hiçbir satır sessizce kaybolmamalı\". Karantina seçilirse satır "
        "nedeniyle birlikte red tablosunda görünür olmalı.",
        "## 5. Senaryolar",
        "**A** = olduğu gibi korunur. **B** = karantina. **C** (düzeltme) = güvenilir kanıt olmadığı için yok.",
        _table(["Dönem", "A: net satış", "B: net satış", "Fark (TL)", "A, B'den"], totals),
        "### Aylık etki",
        _table(["Ay", "A: net satış", "B: net satış", "Fark (TL)", "A, B'den"], monthly),
        "`v_kontrol_islem`: A'ya göre B'de SATIS satır sayısı toplam "
        f"{len(suspects)} eksik olur.",
        "## 6. İş sorularına olası etki (cevaplar hesaplanmadı)",
        "| Soru | Etkilenir mi |\n|---|---|\n"
        "| 1 (2024 en yüksek şube) | Olabilir: 2024'te SB01, SB06, SB07, SB08'de satır var |\n"
        "| 2 (İzmir, 2. çeyrek) | Hayır: İzmir şubelerinde 2. çeyrek satırı yok |\n"
        "| 3 (Öğrenci sipariş tutarı) | Hayır: öğrenci satırı yok |\n"
        "| 4 (kategori iade oranı) | Evet: ilgili kategorilerin satış tutarı büyür |\n"
        "| 5 (tatil farkı) | Evet: 2024 satırları tatil olmayan günlerde |\n"
        "| 6 (tekil müşteri) | Hayır: ilgili müşterilerin başka satışları var |",
        "Tahmin modelinde bu satırlar tek aylık sıçrama olarak görünür.",
        "## 7. Karar",
        "- [ ] A — koru\n- [x] B — karantina\n\nGrubun gerekçesi: 16–998 aralığında hiçbir satış kaydı "
        "bulunmaması ve müşteri tiplerine göre normal satış miktarlarının çok daha düşük olması.\n\n"
        "Uygulama ve mutabakat: [karantina_mutabakat.md](karantina_mutabakat.md).",
    ]
    return "\n\n".join(out) + "\n"


def k2_report(data: Dataset) -> str:
    s = data.sales
    rows = [[r["siparis_no"], r["satir_no"], r["urun_kodu"], str(r["_zaman"].date())[:7], r["para_birimi"],
             _tl(r["_fiyat"]), _tl(r["_fiyat_duzeltilmis"]), r["_referans_satir"],
             _tl(r["_net"]), _tl(r["_net_duzeltilmis"])]
            for _, r in s[s["_fiyat_durumu"] == CORRECTED].iterrows()]
    sales = s[(~s["_tekrar"]) & (s["islem_tipi"] == "SATIS") & (s["_fiyat_durumu"] != CORRECTED)]
    per_group = sales.groupby(["urun_kodu", sales["_zaman"].dt.to_period("M"), "para_birimi"])["_fiyat"].nunique()
    return "\n\n".join([
        "# K2 — 100 kat fiyat düzeltmesi",
        "Durum: **koşullu onaylandı**. Koşul: aynı ürün, fiyat dönemi ve para birimiyle doğrulama.",
        f"**Fiyat dönemi takvim ayıdır:** {len(per_group)} ürün-ay-para birimi grubunun "
        f"{int((per_group == 1).sum())} tanesinde (düzeltilen satırlar hariç) tek satış fiyatı var.",
        "Kural: fiyat grubun en düşük satış fiyatının 10 katını aşarsa aday olur; yalnız fiyat/100 "
        "grupta birebir gözleniyorsa düzeltilir. İade, bağlı satışın sonucunu alır.",
        _table(["Sipariş", "Satır", "Ürün", "Dönem", "PB", "Ham fiyat", "Düzeltilmiş", "Referans satış",
                "Ham net", "Düzeltilmiş net"], rows),
        f"Düzeltilen: {len(rows)} satır. Doğrulanamayan: {int((s['_fiyat_durumu'] == UNVERIFIED).sum())} satır.",
        "Sınır: bir ürünün o ay başka satışı yoksa 100 kat hata bu kuralla yakalanamaz. ETL'de referans "
        "ambar geçmişini de içermelidir.",
    ]) + "\n"


def _name_parts(full: str, kind: str) -> tuple[str, str]:
    if kind == "kurumsal":
        return full, "—"
    first, _, last = full.rpartition(" ")
    return first, last


def customer_table(data: Dataset) -> pd.DataFrame:
    """Maskesiz eşleme tablosu (yalnız yerel dışa aktarım için)."""
    return build_customer_map(data.customers).join(
        data.customers[["ad_soyad", "segment", "dogum_yili", "cinsiyet", "_telefon", "_eposta"]])


def k3_report(data: Dataset) -> str:
    c = data.customers
    mapping = build_customer_map(c)
    matched = mapping[mapping["eslesme_durumu"] != "tekil"].sort_values(["kisi_no", "musteri_no"])
    rows = []
    for index, m in matched.iterrows():
        r = c.loc[index]
        first, last = _name_parts(r["ad_soyad"], r["_segment"])
        year = "" if pd.isna(r["dogum_yili"]) else int(r["dogum_yili"])
        rows.append([m["kisi_no"], m["musteri_no"], first, last, year, r["segment"].strip(),
                     mask_phone(r["_telefon"]) or "boş", mask_email(r["_eposta"]),
                     m["eslesme_kurali"], m["eslesme_durumu"], m["celiski_alanlari"] or "yok"])

    city = c.assign(kisi=mapping["kisi_no"]).dropna(subset=["dogum_yili"])
    namesakes = city.groupby(["_ad", "dogum_yili", "_sehir"]).filter(lambda g: g["kisi"].nunique() > 1)
    merged = mapping[mapping["eslesme_durumu"] == MERGED]
    return "\n\n".join([
        "# K3 — Müşteri eşleştirme",
        "## Kural",
        "E-posta veya telefon eşitliği **tek başına yeterli sayılmaz**; yalnızca aday üretir. Aile bireyi "
        "veya şirket hattı gibi ortak iletişim bilgisi mümkündür. Adaylar ad-soyad, müşteri tipi, doğum yılı, "
        "cinsiyet, telefon ve e-postada çelişmiyorsa birleştirilir. Bir alan bile çelişirse kümedeki hiçbir "
        "kayıt birleştirilmez (`inceleme`). Boş alan çelişki sayılmaz. Yalnız ad benzerliği aday üretmez.",
        "## Sonuç",
        _table(["Ölçü", "Sayı"], [
            ["CRM kaydı", len(c)], ["Tekil kişi", mapping["kisi_no"].nunique()],
            ["Birleştirilen kişi", merged["kisi_no"].nunique()], ["Birleştirilen kayıt", len(merged)],
            ["İncelemeye ayrılan kayıt", int((mapping["eslesme_durumu"] == REVIEW).sum())]]),
        "## Eşleşen kayıtlar (iletişim bilgileri maskeli)",
        "Maskesiz hali: `data/exports/musteri_eslestirme.csv` (git dışı).",
        _table(["Kişi no", "Kayıt no", "İsim", "Soyisim", "Doğum yılı", "Tip", "Telefon", "E-posta",
                "Eşleşen", "Durum", "Çelişki"], rows),
        "## Birleştirilmeyen adaşlar (ad, doğum yılı, şehir aynı; iletişim farklı)",
        _table(["Kayıt no", "Ad soyad", "Doğum yılı", "Telefon", "E-posta"],
               [[r["_no"], r["ad_soyad"], int(r["dogum_yili"]), mask_phone(r["_telefon"]) or "boş",
                 mask_email(r["_eposta"])] for _, r in namesakes.sort_values(["_ad", "_no"]).iterrows()]),
        "## Eşleme tablosu tasarımı: `map_musteri_kayit`",
        _table(["Sütun", "Tür", "Açıklama"], [
            ["musteri_no", "INTEGER, birincil anahtar", "Orijinal CRM numarası (MUS-000123 → 123)"],
            ["kisi_no", "INTEGER, dim_musteri'ye başvuru", "Kümedeki en küçük kayıt no; tekilse kendisi"],
            ["eslesme_durumu", "VARCHAR", "tekil / birlestirildi / inceleme"],
            ["eslesme_kurali", "VARCHAR", "e-posta, telefon veya e-posta+telefon"],
            ["celiski_alanlari", "VARCHAR", "İncelemeye ayırma nedeni"],
            ["kaynak_dosya", "VARCHAR", "Kaydın ilk yüklendiği dosya (ETL ekler)"]]),
        "`v_kontrol_musteri` = `SELECT musteri_no FROM map_musteri_kayit`: birleştirme olsa da her CRM "
        "kaydı bir satırdır.",
        "Artımlı yükleme ilkesi: daha önce verilmiş `kisi_no` değişmez. Sonradan gelen çelişkili kayıt "
        "incelemeye ayrılır; eski birleştirme kendiliğinden bozulmaz. Bu ilke ETL aşamasında uygulanacak.",
    ]) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="K1-K3 karar raporları")
    parser.add_argument("--girdi", type=Path, required=True)
    parser.add_argument("--cikti", type=Path, default=Path("docs"))
    parser.add_argument("--disa-aktar", type=Path, default=Path("data/exports"))
    args = parser.parse_args()
    data = load_dataset(args.girdi)
    args.cikti.mkdir(parents=True, exist_ok=True)
    args.disa_aktar.mkdir(parents=True, exist_ok=True)
    for name, build in [("k1_adet_999", k1_report), ("k2_fiyat_duzeltme", k2_report),
                        ("k3_musteri_eslestirme", k3_report)]:
        (args.cikti / f"{name}.md").write_text(build(data), encoding="utf-8")
    customer_table(data).to_csv(args.disa_aktar / "musteri_eslestirme.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
