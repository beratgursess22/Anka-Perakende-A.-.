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


def classify(sales: pd.DataFrame, customer_types: dict[str, str], rules: dict) -> pd.DataFrame:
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
    held = set(line[(out["durum"] == QUARANTINED) & (sales["islem_tipi"] == "SATIS")])
    mark((out["durum"] == ACCEPTED) & (sales["islem_tipi"] == "IADE") & line.isin(held),
         QUARANTINED, LINKED_RULE, "Bağlı satış satırı karantinada")

    if "_cakisma" in sales:
        conflict = (sales["_cakisma"] != "") & (out["durum"] != REJECTED)
        out.loc[conflict, ["durum", "kural_id"]] = [CONFLICT, "CAKISMA"]
        out.loc[conflict, "gerekce"] = sales.loc[conflict, "_cakisma"]
    mark(sales["_tekrar"], DUPLICATE, "TEKRAR", "Aynı işlemin tekrar eden kaynak satırı")

    _check_returns(sales, out, history)

    counted = out["durum"].isin([ACCEPTED, QUARANTINED])
    out.loc[counted, "seviye"] = levels[counted]
    out.loc[counted, "inceleme_notu"] = notes[counted]
    return out


def _check_returns(sales: pd.DataFrame, out: pd.DataFrame, history: pd.Series) -> None:
    """E1/E2: iade, kabul edilmiş bir satışa dayanmalı ve toplamda onun adedini aşmamalı."""
    kept = sales[out["durum"] == ACCEPTED]
    product = kept["urun_kodu"] if "urun_kodu" in kept else pd.Series("", index=kept.index)
    keys = list(zip(kept["siparis_no"], kept["satir_no"].astype(str)))
    rows = list(zip(kept.index, keys, kept["islem_tipi"], kept["_adet"], product, history[kept.index]))
    sold = {key: (qty, code) for _, key, kind, qty, code, _ in rows if kind == "SATIS"}
    returned: dict[tuple, float] = {}
    for index, key, kind, qty, code, old in rows:
        if kind != "IADE":
            continue
        if old:
            returned[key] = returned.get(key, 0) + qty
            continue
        reason = None
        if key not in sold:
            reason = ("E1", "İadenin satışı bulunamadı")
        elif sold[key][1] != code:
            reason = ("E1", "İadedeki ürün satıştakinden farklı")
        elif returned.get(key, 0) + qty > sold[key][0]:
            reason = ("E2", "İadelerin toplamı satılan adedi aşıyor")
        if reason:
            out.loc[index, ["durum", "kural_id", "gerekce"]] = [REJECTED, *reason]
        else:
            returned[key] = returned.get(key, 0) + qty


def severity(sales: pd.DataFrame, customer_types: dict[str, str],
             rules: dict) -> tuple[pd.Series, pd.Series]:
    """Her satır için (uyarı seviyesi, açıklama). Satırın durumunu değiştirmez."""
    limits = rules["inceleme"]["beklenen_en_yuksek"]
    kinds = sales["musteri_id"].map(customer_types).fillna("anonim")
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
