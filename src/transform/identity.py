"""Satış satırı kimliği: tekrar ve çakışma ayrımı (karar K10).

Kimlik (siparis_no, satir_no, islem_tipi) olduğu için farklı siparişler ya da satış ile
iade birbirinin tekrarı olamaz. Aynı kimlikte:

- içerik ve zaman aynıysa TEKRAR (yazım ve biçim farkı sayılmaz),
- iade ise ve zamanı öncekilerden farklıysa AYRI İADE (adet sınırı ``quarantine`` içindedir),
- diğer her durumda ÇAKIŞMA: ilk gelen sayılır, sonrakiler silinmeden ayrı raporlanır.

İadelerde benzersizlik kısıtı yoktur.
"""
import pandas as pd

# Ham dosya sütunları: reddedilen satır bunlarla, hiç değiştirilmeden saklanır.
RAW_COLUMNS = ["siparis_no", "satir_no", "tarih", "sube_kodu", "musteri_id", "urun_kodu",
               "islem_tipi", "adet", "birim_fiyat", "para_birimi", "indirim_orani", "odeme_tipi"]


def customer_key(value) -> str:
    """"001", " 1 " ve "1.0" aynı CRM numarasıdır; sayı olmayan değer yalnız kırpılır."""
    text = str(value).strip()
    whole, _, rest = text.partition(".")
    return str(int(whole)) if whole.isdigit() and not rest.strip("0") else text


KEY = ["siparis_no", "satir_no", "islem_tipi"]
CONTENT = ["_sube", "_musteri", "urun_kodu", "_adet", "_fiyat", "_indirim",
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
    """``sales`` ile aynı indekste ``tekrar``, ``cakisma`` (gerekçe) ve ``eslesen``
    (tekrar ya da çakışmanın karşılaştırıldığı ilk satırın indeksi) döndürür.

    Satır sırası önceliktir: önce gelen satır geçerli sayılır.
    """
    out = pd.DataFrame({"tekrar": False, "cakisma": "", "eslesen": None}, index=sales.index)
    if "_musteri" not in sales:
        sales = sales.assign(_musteri=sales["musteri_id"].map(customer_key))
    repeated = sales[sales.duplicated(KEY, keep=False)]
    if repeated.empty:
        return out
    # Hızlı yol: zamanı ve içeriği birebir aynı olanlar.
    exact = KEY + CONTENT + ["_zaman"]
    position = pd.Series(range(len(repeated)), index=repeated.index)
    first = position.groupby([repeated[c] for c in exact], sort=False, dropna=False).transform("first")
    copies = first != position
    out.loc[copies[copies].index, "tekrar"] = True
    out.loc[copies[copies].index, "eslesen"] = repeated.index[first[copies]]
    rest = repeated[~copies]
    rest = rest[rest.duplicated(KEY, keep=False)]

    for (_, _, kind), group in rest.groupby(KEY, sort=False):
        kept: list[tuple] = []
        for index, row in zip(group.index, group.to_dict("records")):
            same = next((i for i, k in kept if _same_content(row, k) and _same_time(row, k)), None)
            if same is not None:
                out.at[index, "tekrar"], out.at[index, "eslesen"] = True, same
                continue
            clash = next((i for i, k in kept if kind != "IADE" or _same_time(row, k)), None)
            if clash is not None:
                out.at[index, "cakisma"] = "Aynı işlem kimliği, farklı içerik"
                out.at[index, "eslesen"] = clash
                continue
            kept.append((index, row))
    return out
