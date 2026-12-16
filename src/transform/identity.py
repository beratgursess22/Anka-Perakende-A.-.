"""Satış satırı kimliği: tekrar ve çakışma ayrımı (karar K10).

Kimlik (siparis_no, satir_no, islem_tipi) olduğu için farklı siparişler ya da satış ile
iade birbirinin tekrarı olamaz. Aynı kimlikte:

- içerik ve zaman aynıysa TEKRAR (yazım ve biçim farkı sayılmaz),
- iade ise ve zamanı öncekilerden farklıysa AYRI İADE (satılan adedi aşmadıkça),
- diğer her durumda ÇAKIŞMA: ilk gelen sayılır, sonrakiler silinmeden ayrı raporlanır.

İadelerde benzersizlik kısıtı yoktur.
"""
import pandas as pd

KEY = ["siparis_no", "satir_no", "islem_tipi"]
CONTENT = ["_sube", "musteri_id", "urun_kodu", "_adet", "_fiyat", "_indirim",
           "odeme_tipi", "para_birimi"]
DATE_ONLY = {"iso", "noktali", "turkce_ay"}
MINUTE = "noktali_saatli"


def _same_time(a: dict, b: dict) -> bool:
    """İki yazımın ortak hassasiyetinde karşılaştırır; saat yoksa gün yeterlidir."""
    x, y = a["_zaman"], b["_zaman"]
    if pd.isna(x) or pd.isna(y):
        return a["tarih"] == b["tarih"]
    formats = {a["_bicim"], b["_bicim"]}
    if formats & DATE_ONLY:
        return x.date() == y.date()
    if MINUTE in formats:
        return x.replace(second=0) == y.replace(second=0)
    return x == y


def _same_content(a: dict, b: dict) -> bool:
    return all(a[c] == b[c] or (pd.isna(a[c]) and pd.isna(b[c])) for c in CONTENT)


def mark_repeats(sales: pd.DataFrame) -> pd.DataFrame:
    """``sales`` ile aynı indekste ``tekrar`` (bool) ve ``cakisma`` (gerekçe) döndürür.

    Satır sırası önceliktir: önce gelen satır geçerli sayılır.
    """
    out = pd.DataFrame({"tekrar": False, "cakisma": ""}, index=sales.index)
    repeated = sales[sales.duplicated(KEY, keep=False)]
    if repeated.empty:
        return out
    singles = sales[sales["islem_tipi"] == "SATIS"].drop_duplicates(["siparis_no", "satir_no"])
    sold = dict(zip(zip(singles["siparis_no"], singles["satir_no"]), singles["_adet"]))

    for (order, line, kind), group in repeated.groupby(KEY, sort=False):
        kept: list[dict] = []
        for index, row in zip(group.index, group.to_dict("records")):
            if any(_same_content(row, k) and _same_time(row, k) for k in kept):
                out.at[index, "tekrar"] = True
                continue
            if kept and (kind != "IADE" or any(_same_time(row, k) for k in kept)):
                out.at[index, "cakisma"] = "Aynı işlem kimliği, farklı içerik"
                continue
            if kept and sum(k["_adet"] for k in kept) + row["_adet"] > sold.get((order, line), float("inf")):
                out.at[index, "cakisma"] = "İadelerin toplamı satılan adedi aşıyor"
                continue
            kept.append(row)
    return out
