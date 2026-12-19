"""Satır durumlarını belirler: tekrar, çakışma, reddedildi, karantina, kabul (K1, K10, K11).

Durumdan ayrı olarak her satır bir uyarı seviyesi alır:

- ``normal``   : adet, müşteri tipinde gözlenen en yüksek değeri aşmaz.
- ``inceleme`` : aşar; kabul edilir ve işaretlenir (gerçek toplu satış olabilir).
- ``kritik``   : karantina listesindeki değer, sınırın ``kat`` katından fazlası, sınırı aşan
  "99, 999, 9999..." deseni veya doğrulanamayan fiyat. Varsayılan olarak KABUL edilir ve denetim
  raporunda öne çıkarılır; yalnız kanıtlanmış değerler (999) karantinaya gider.

Kurallar config/kalite_kurallari.json dosyasındadır. Hiçbir satır silinmez.
Net satış, iş soruları ve tahmin yalnız ``accepted`` satırlarını kullanmalıdır.

``kayit_kararlari`` tek bir kaydın kararını değiştirir, örneğin:
{"siparis_no": "SP0012258", "satir_no": 2, "eylem": "kabul", "gerekce": "fiş görüldü"}
"""
import json
from pathlib import Path

import pandas as pd

from src.transform.identity import DATE_ONLY
from src.transform.price_correction import UNVERIFIED
from src.validation.field_rules import field_errors

DEFAULT_RULES = Path(__file__).resolve().parents[2] / "config" / "kalite_kurallari.json"
ACCEPTED, DUPLICATE, REJECTED, QUARANTINED = "kabul", "tekrar", "reddedildi", "karantina"
CONFLICT = "cakisma"
LINKED_RULE = "BAGLI-SATIS"
NORMAL, WARNING, CRITICAL = "normal", "inceleme", "kritik"
_ACTIONS = {QUARANTINED, ACCEPTED}


def load_rules(path: Path | None = None) -> dict:
    """Kural dosyasını okur; bilinmeyen eylemi sessizce yok saymaz."""
    rules = json.loads((path or DEFAULT_RULES).read_text(encoding="utf-8"))["miktar"]
    actions = [rules[k]["eylem"] for k in ("karantina", "kritik")]
    actions += [r["eylem"] for r in rules["kayit_kararlari"]]
    unknown = set(actions) - _ACTIONS
    if unknown:
        raise ValueError(f"Bilinmeyen eylem: {', '.join(sorted(unknown))}")
    return rules


def classify(sales: pd.DataFrame, customer_types: dict[str, str], rules: dict,
             people: dict | None = None) -> pd.DataFrame:
    """``sales`` ile aynı indekste durum, kural, gerekçe, seviye ve inceleme notu döndürür.

    ``customer_types``: satıştaki müşteri numarası -> normalize tip (bireysel, ...).
    """
    out = pd.DataFrame({"durum": ACCEPTED, "kural_id": "", "gerekce": "", "seviye": NORMAL,
                        "inceleme_notu": ""},
                       index=sales.index)

    def mark(mask, status: str, rule: str, reason: str) -> None:
        out.loc[mask, ["durum", "kural_id", "gerekce"]] = [status, rule, reason]

    levels, notes = severity(sales, customer_types, rules)
    quantity, critical = rules["karantina"], rules["kritik"]
    errors = field_errors(sales)
    unreadable = errors["kural"] != ""
    out.loc[unreadable, "durum"] = REJECTED
    out.loc[unreadable, ["kural_id", "gerekce"]] = errors.loc[unreadable, ["kural", "gerekce"]].values
    if critical["eylem"] == QUARANTINED:
        mark(~unreadable & (levels == CRITICAL) & ~sales["_adet"].isin(quantity["degerler"]),
             QUARANTINED, critical["kural_id"], critical["aciklama"])
    if quantity["eylem"] == QUARANTINED:
        mark(~unreadable & sales["_adet"].isin(quantity["degerler"]), QUARANTINED,
             quantity["kural_id"], quantity["aciklama"])

    line = sales["siparis_no"] + "|" + sales["satir_no"].astype(str)
    for decision in rules["kayit_kararlari"]:
        chosen = ~unreadable & (line == f"{decision['siparis_no']}|{decision['satir_no']}")
        kept = decision["eylem"] == ACCEPTED
        mark(chosen, decision["eylem"], "" if kept else "KAYIT", "" if kept else decision["gerekce"])

    history = sales["_gecmis"] if "_gecmis" in sales else pd.Series(False, index=sales.index)
    mark(history, ACCEPTED, "", "")  # ambardaki kabul edilmiş kayıt yeniden yargılanmaz (K12)

    # Satışı karantinada olan iade tek başına ciroyu eksiye çekmesin.
    sale_rows = sales["islem_tipi"] == "SATIS"
    # Aynı satırın geçerli (düzeltilmiş) bir satışı varsa iadesi karantinaya bağlanmaz.
    held = (set(line[(out["durum"] == QUARANTINED) & sale_rows])
            - set(line[(out["durum"] == ACCEPTED) & sale_rows]))
    mark((out["durum"] == ACCEPTED) & (sales["islem_tipi"] == "IADE") & line.isin(held),
         QUARANTINED, LINKED_RULE, "Bağlı satış satırı karantinada")

    if "_cakisma" in sales:
        conflict = (sales["_cakisma"] != "") & (out["durum"] != REJECTED)
        out.loc[conflict, ["durum", "kural_id"]] = [CONFLICT, "CAKISMA"]
        out.loc[conflict, "gerekce"] = sales.loc[conflict, "_cakisma"]
    mark(sales["_tekrar"], DUPLICATE, "TEKRAR", "Aynı işlemin tekrar eden kaynak satırı")

    return_notes = _check_returns(sales, out, history, people or {})

    counted = out["durum"].isin([ACCEPTED, QUARANTINED])
    out.loc[counted, "seviye"] = levels[counted]
    out.loc[counted, "inceleme_notu"] = notes[counted]
    for index, note in return_notes.items():
        out.at[index, "inceleme_notu"] = "; ".join(filter(None, [note, out.at[index, "inceleme_notu"]]))
        if out.at[index, "seviye"] == NORMAL:
            out.at[index, "seviye"] = WARNING
    return out


def _check_returns(sales: pd.DataFrame, out: pd.DataFrame, history: pd.Series,
                   people: dict) -> dict:
    """İadeyi kabul edilmiş satışıyla karşılaştırır (E1, E2, E7-E10).

    Çelişen iade reddedilip saklanır; fiyatı ya da adedi değiştirilmez. Kabul edilip incelenmesi
    gereken iadeler için ``{indeks: not}`` döndürür. Ambardaki iadeler yeniden yargılanmaz.
    """
    kept = sales[out["durum"] == ACCEPTED]
    rows = list(zip(kept.index, kept.to_dict("records")))
    line = lambda row: (row["siparis_no"], str(row["satir_no"]))
    sold = {line(row): row for _, row in rows if row["islem_tipi"] == "SATIS"}
    returned: dict[tuple, float] = {}
    notes: dict = {}
    for index, row in rows:
        if row["islem_tipi"] != "IADE":
            continue
        key = line(row)
        if not history[index]:
            sale = sold.get(key)
            already = returned.get(key, 0)
            reason, note = _compare_return(row, sale, already, people)
            if reason:
                out.loc[index, ["durum", "kural_id", "gerekce"]] = [REJECTED, *reason]
                continue
            if note:
                notes[index] = note
        returned[key] = returned.get(key, 0) + row["_adet"]
    return notes


def return_violation(sale: dict, returns: list[dict], people: dict) -> tuple | None:
    """Bir satışın iadelerini sırayla yeniden denetler; ilk ihlalin (kural, gerekçe) çiftini verir."""
    already = 0
    for row in returns:
        reason, _ = _compare_return(row, sale, already, people)
        if reason:
            return reason
        already += row["_adet"]
    return None


def _compare_return(row: dict, sale: dict | None, already: float,
                    people: dict) -> tuple[tuple | None, str]:
    """(ret kuralı, gerekçe) ya da (None, inceleme notu). Eksik yardımcı sütun denetlenmez."""
    if sale is None:
        return ("E1", "İadenin satışı bulunamadı"), ""
    if row.get("urun_kodu") != sale.get("urun_kodu"):
        return ("E1", "İadedeki ürün satıştakinden farklı"), ""
    notes = []
    if "_bicim" in row:
        # Saat kaynakta yoksa yalnız gün, saniye yoksa dakika karşılaştırılır.
        formats = {row["_bicim"], sale["_bicim"]}
        step = "D" if formats & DATE_ONLY else "min" if "noktali_saatli" in formats else "s"
        if row["_zaman"].floor(step) < sale["_zaman"].floor(step):
            return ("E7", "İade tarihi satıştan önce"), ""
    if "_musteri" in row and row["_musteri"] != sale["_musteri"]:
        buyer, returner = sale["_musteri"], row["_musteri"]
        if "ANONIM" in (buyer, returner):
            notes.append("İade: satış ve iadeden yalnız biri anonim")
        elif people.get(buyer, buyer) != people.get(returner, returner):
            return ("E8", "İadedeki müşteri satıştakinden farklı"), ""
    if "_fiyat" in row and "_indirim" in row:
        if row.get("para_birimi") != sale.get("para_birimi"):
            return ("E10", "İadenin para birimi satıştakinden farklı"), ""
        price = lambda r: r.get("_fiyat_duzeltilmis", r["_fiyat"])
        unit = lambda r: price(r) * (1 - r["_indirim"])
        if unit(row) > unit(sale) + 0.005:
            return ("E9", "İade birim tutarı satıştaki net birim tutardan yüksek"), ""
        if abs(price(row) - price(sale)) > 0.005 or abs(row["_indirim"] - sale["_indirim"]) > 1e-9:
            notes.append("İade: fiyat ya da indirim satıştakinden farklı")
    if already + row["_adet"] > sale["_adet"]:
        return ("E2", "İadelerin toplamı satılan adedi aşıyor"), ""
    return None, "; ".join(notes)


def severity(sales: pd.DataFrame, customer_types: dict[str, str],
             rules: dict) -> tuple[pd.Series, pd.Series]:
    """Her satır için (uyarı seviyesi, açıklama). Satırın durumunu değiştirmez."""
    limits = rules["inceleme"]["beklenen_en_yuksek"]
    kinds = sales["_musteri" if "_musteri" in sales else "musteri_id"].map(customer_types).fillna("anonim")
    limit = kinds.map(limits).fillna(max(limits.values()))
    quantity = sales["_adet"]
    critical = rules["kritik"]

    above = quantity > limit
    nines = quantity.map(lambda v: pd.notna(v) and v >= 99 and set(str(int(v))) == {"9"})
    placeholder = above & nines & critical["dokuz_deseni"]
    listed = quantity.isin(rules["karantina"]["degerler"])
    extreme = listed | placeholder | (quantity > limit * critical["kat"])
    if "_fiyat_durumu" in sales:
        unverified = sales["_fiyat_durumu"] == UNVERIFIED
    else:
        unverified = pd.Series(False, index=sales.index)

    levels = pd.Series(NORMAL, index=sales.index)
    levels[above] = WARNING
    levels[extreme | unverified] = CRITICAL
    notes = pd.Series("", index=sales.index)
    notes[above] = [f"{kind} için adet {int(q)} > {int(top)}"
                    for kind, q, top in zip(kinds[above], quantity[above], limit[above])]
    notes[unverified] = "Birim fiyat doğrulanamadı"
    return levels, notes


def accepted(sales: pd.DataFrame) -> pd.DataFrame:
    """Hesaplamalara girebilecek tek satır kümesi."""
    return sales[sales["_durum"] == ACCEPTED]
