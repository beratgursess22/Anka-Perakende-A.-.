"""Satırın tek başına ve referanslarla geçerliliği (E3 dışındaki alan kuralları)."""
import pandas as pd

TYPES = ("SATIS", "IADE")


def field_errors(sales: pd.DataFrame) -> pd.DataFrame:
    """``sales`` ile aynı indekste ``kural`` ve ``gerekce`` (geçerli satırda boş). İlk ihlal yazılır."""
    out = pd.DataFrame({"kural": "", "gerekce": ""}, index=sales.index)

    def mark(mask: pd.Series, rule: str, reason: str) -> None:
        mask = mask & (out["kural"] == "")
        out.loc[mask, ["kural", "gerekce"]] = [rule, reason]

    mark(sales[["_zaman", "_adet", "_fiyat"]].isna().any(axis=1),
         "OKUMA", "Tarih, adet veya fiyat çözülemedi")
    if "satir_no" in sales:
        line = pd.to_numeric(sales["satir_no"], errors="coerce")
        mark((sales["siparis_no"].astype(str).str.strip() == "") | ~((line > 0) & (line % 1 == 0)),
             "OKUMA", "Sipariş veya satır numarası geçersiz")
    mark(~sales["islem_tipi"].isin(TYPES), "E6", "İşlem tipi SATIS ya da IADE değil")
    quantity = sales["_adet"]
    mark(~((quantity > 0) & (quantity % 1 == 0)), "E4", "Adet pozitif tam sayı değil")
    if "_indirim" in sales:
        mark(~sales["_indirim"].between(0, 1), "E5", "İndirim oranı 0-1 aralığında değil")
    mark(sales["_fiyat"] < 0, "OKUMA", "Birim fiyat negatif")
    if "musteri_id" in sales:
        text = sales["musteri_id"].astype(str).str.strip()
        number = pd.to_numeric(text, errors="coerce")
        mark((text != "ANONIM") & ~((number > 0) & (number % 1 == 0)),
             "OKUMA", "Müşteri numarası sayı ya da ANONIM değil")
    # Eksik referans: satır silinmez, referans gelince yeniden işlenir.
    for column, reason in [("_sube_tanimli", "Tanımsız şube"),
                           ("_urun_tanimli", "Tanımsız ürün kodu"),
                           ("_kur_var", "Kur bulunamadı veya para birimi desteklenmiyor")]:
        if column in sales:
            mark(~sales[column], "REFERANS", reason)
    return out
