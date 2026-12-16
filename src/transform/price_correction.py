"""Ondalık kayması (100 kat) olan birim fiyatları referansla doğrulayarak düzeltir.

Kural (karar K2): referans, aynı ürün + aynı takvim ayı + aynı para birimindeki
satışlardır. Fiyat yalnızca değer/100 bu referansta birebir gözleniyorsa düzeltilir;
aksi halde ham değer korunur ve satır "dogrulanamadi" olarak işaretlenir.
İade, satışın fiyatını taşıdığı için kendi ayıyla değil bağlı satışıyla değerlendirilir.
"""
import pandas as pd

SUSPECT_RATIO = 10
SCALE = 100
VALID, CORRECTED, UNVERIFIED = "gecerli", "duzeltildi", "dogrulanamadi"


def correct_prices(sales: pd.DataFrame) -> pd.DataFrame:
    """``sales`` ile aynı indekste, ham ve düzeltilmiş fiyatı ayrı tutan tablo döndürür.

    Gerekli sütunlar: siparis_no, satir_no, islem_tipi, urun_kodu, para_birimi,
    ``_fiyat`` (sayı) ve ``_zaman`` (tarih).
    """
    price = sales["_fiyat"].round(2)
    group = [sales["urun_kodu"], sales["_zaman"].dt.to_period("M"), sales["para_birimi"]]
    is_sale = sales["islem_tipi"] == "SATIS"
    # En düşük satış fiyatı: gruptaki hatalı satır sayısından etkilenmeyen referans.
    reference = price.where(is_sale).groupby(group).transform("min")
    observed = {key: values.value_counts().to_dict() for key, values in
                price[is_sale].groupby([g[is_sale] for g in group])}

    out = pd.DataFrame({
        "birim_fiyat_ham": sales["_fiyat"],
        "birim_fiyat_duzeltilmis": sales["_fiyat"],
        "fiyat_durumu": VALID,
        "duzeltme_gerekcesi": "",
        "referans_satir": 0,
    }, index=sales.index)

    for index in sales.index[price > SUSPECT_RATIO * reference]:
        key = tuple(g.loc[index] for g in group)
        candidate = round(price.loc[index] / SCALE, 2)
        support = observed.get(key, {}).get(candidate, 0)
        if support:
            out.loc[index, ["birim_fiyat_duzeltilmis", "fiyat_durumu", "referans_satir"]] = [
                candidate, CORRECTED, support]
            out.loc[index, "duzeltme_gerekcesi"] = (
                f"{price.loc[index]:.2f}/{SCALE}={candidate:.2f}; aynı ürün ({key[0]}), "
                f"ay ({key[1]}) ve para biriminde ({key[2]}) {support} satışta gözlendi")
        else:
            out.loc[index, "fiyat_durumu"] = UNVERIFIED
            out.loc[index, "duzeltme_gerekcesi"] = "Referansta doğrulanamadı; ham fiyat korundu"

    _inherit_from_sales(sales, price, out)
    return out


def _inherit_from_sales(sales: pd.DataFrame, price: pd.Series, out: pd.DataFrame) -> None:
    """Bağlı satışı işaretlenen iadeler aynı sonucu alır."""
    flagged = out["fiyat_durumu"] != VALID
    by_line = {(sales.at[i, "siparis_no"], sales.at[i, "satir_no"]): i
               for i in sales.index[flagged & (sales["islem_tipi"] == "SATIS")]}
    for index in sales.index[sales["islem_tipi"] == "IADE"]:
        source = by_line.get((sales.at[index, "siparis_no"], sales.at[index, "satir_no"]))
        if source is not None and price.loc[index] == price.loc[source]:
            columns = ["birim_fiyat_duzeltilmis", "fiyat_durumu",
                       "duzeltme_gerekcesi", "referans_satir"]
            out.loc[index, columns] = out.loc[source, columns].tolist()
