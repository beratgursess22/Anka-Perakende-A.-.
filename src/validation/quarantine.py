"""Satır durumlarını belirler: tekrar, reddedildi, karantina, kabul (karar K1).

Kurallar config/kalite_kurallari.json dosyasındadır. Hiçbir satır silinmez.
Net satış, iş soruları ve tahmin yalnız ``accepted`` satırlarını kullanmalıdır.

``kayit_kararlari`` tek bir kaydın kararını değiştirir, örneğin:
{"siparis_no": "SP0012258", "satir_no": 2, "eylem": "kabul", "gerekce": "fiş görüldü"}
"""
import json
from pathlib import Path

import pandas as pd

DEFAULT_RULES = Path(__file__).resolve().parents[2] / "config" / "kalite_kurallari.json"
ACCEPTED, DUPLICATE, REJECTED, QUARANTINED = "kabul", "tekrar", "reddedildi", "karantina"
LINKED_RULE = "BAGLI-SATIS"
_ACTIONS = {QUARANTINED, ACCEPTED}


def load_rules(path: Path | None = None) -> dict:
    """Kural dosyasını okur; bilinmeyen eylemi sessizce yok saymaz."""
    rules = json.loads((path or DEFAULT_RULES).read_text(encoding="utf-8"))["miktar"]
    actions = [rules["karantina"]["eylem"]] + [r["eylem"] for r in rules["kayit_kararlari"]]
    unknown = set(actions) - _ACTIONS
    if unknown:
        raise ValueError(f"Bilinmeyen eylem: {', '.join(sorted(unknown))}")
    return rules


def classify(sales: pd.DataFrame, customer_types: dict[str, str], rules: dict) -> pd.DataFrame:
    """``sales`` ile aynı indekste durum, kural, gerekçe ve inceleme notu döndürür.

    ``customer_types``: satıştaki müşteri numarası -> normalize tip (bireysel, ...).
    """
    out = pd.DataFrame({"durum": ACCEPTED, "kural_id": "", "gerekce": "", "inceleme_notu": ""},
                       index=sales.index)

    def mark(mask, status: str, rule: str, reason: str) -> None:
        out.loc[mask, ["durum", "kural_id", "gerekce"]] = [status, rule, reason]

    unreadable = sales[["_zaman", "_sube", "_adet", "_fiyat"]].isna().any(axis=1)
    mark(unreadable, REJECTED, "OKUMA", "Tarih, şube, adet veya fiyat çözülemedi")

    quantity = rules["karantina"]
    if quantity["eylem"] == QUARANTINED:
        mark(~unreadable & sales["_adet"].isin(quantity["degerler"]), QUARANTINED,
             quantity["kural_id"], quantity["aciklama"])

    line = sales["siparis_no"] + "|" + sales["satir_no"].astype(str)
    for decision in rules["kayit_kararlari"]:
        chosen = ~unreadable & (line == f"{decision['siparis_no']}|{decision['satir_no']}")
        kept = decision["eylem"] == ACCEPTED
        mark(chosen, decision["eylem"], "" if kept else "KAYIT", "" if kept else decision["gerekce"])

    # Satışı karantinada olan iade tek başına ciroyu eksiye çekmesin.
    held = set(line[(out["durum"] == QUARANTINED) & (sales["islem_tipi"] == "SATIS")])
    mark((out["durum"] == ACCEPTED) & (sales["islem_tipi"] == "IADE") & line.isin(held),
         QUARANTINED, LINKED_RULE, "Bağlı satış satırı karantinada")

    mark(sales["_tekrar"], DUPLICATE, "TEKRAR", "Birebir tekrar eden kaynak satır")

    limits = rules["inceleme"]["beklenen_en_yuksek"]
    kinds = sales["musteri_id"].map(customer_types).fillna("anonim")
    limit = kinds.map(limits).fillna(max(limits.values()))
    unusual = (out["durum"] == ACCEPTED) & (sales["_adet"] > limit)
    out.loc[unusual, "inceleme_notu"] = [
        f"{rules['inceleme']['kural_id']}: {kind} için adet {int(qty)} > {int(top)}"
        for kind, qty, top in zip(kinds[unusual], sales.loc[unusual, "_adet"], limit[unusual])]
    return out


def accepted(sales: pd.DataFrame) -> pd.DataFrame:
    """Hesaplamalara girebilecek tek satır kümesi."""
    return sales[sales["_durum"] == ACCEPTED]
