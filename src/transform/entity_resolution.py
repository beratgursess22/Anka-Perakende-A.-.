"""Aynı kişiye ait CRM kayıtlarını bağlar (karar K3).

E-posta veya telefon eşitliği yalnızca ADAY üretir. Aday kümesindeki her dolu alan
(ad, tip, doğum yılı, cinsiyet, telefon, e-posta) tutarlıysa kayıtlar birleştirilir;
herhangi biri çelişiyorsa kümedeki hiçbir kayıt birleştirilmez, incelemeye ayrılır.
"""
from collections.abc import Sequence

import pandas as pd

SINGLE, MERGED, REVIEW = "tekil", "birlestirildi", "inceleme"
# Normalize sütun adı -> raporda görünen alan adı
COMPARED_FIELDS = {"_ad": "ad_soyad", "_segment": "segment", "dogum_yili": "dogum_yili",
                   "cinsiyet": "cinsiyet", "_telefon": "telefon", "_eposta": "eposta"}
CONTACT_FIELDS = {"_eposta": "e-posta", "_telefon": "telefon"}


def link_records(*keys: Sequence[str]) -> list[int]:
    """Her kayıt için aday küme kimliği döndürür.

    ``keys`` dizilerinden herhangi birinde aynı (boş olmayan) değeri paylaşan
    kayıtlar, zincirleme olarak da, aynı kümeye girer (union-find).
    """
    size = len(keys[0]) if keys else 0
    parent = list(range(size))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for column in keys:
        first_seen: dict[str, int] = {}
        for index, value in enumerate(column):
            if value:
                other = first_seen.setdefault(value, index)
                parent[find(index)] = find(other)
    return [find(i) for i in range(size)]


def _conflicts(group: pd.DataFrame) -> list[str]:
    """Kümede birden fazla farklı dolu değeri olan alanlar (boş değer çelişki sayılmaz)."""
    return [label for column, label in COMPARED_FIELDS.items()
            if group[column].replace("", None).dropna().nunique() > 1]


def build_customer_map(customers: pd.DataFrame) -> pd.DataFrame:
    """Her CRM kaydı için bir satır: kayıt no -> kişi no.

    ``kisi_no`` birleştirilen kümedeki en küçük kayıt numarasıdır. Hiçbir kayıt atılmaz.
    """
    candidates = pd.Series(
        link_records(customers["_eposta"].tolist(), customers["_telefon"].tolist()),
        index=customers.index)
    out = pd.DataFrame({
        "musteri_no": customers["_no"], "kisi_no": customers["_no"],
        "eslesme_durumu": SINGLE, "eslesme_kurali": "", "celiski_alanlari": "",
    }, index=customers.index)

    for _, group in customers.groupby(candidates):
        if len(group) == 1:
            continue
        rule = "+".join(label for column, label in CONTACT_FIELDS.items()
                        if group.loc[group[column] != "", column].duplicated().any())
        conflicts = _conflicts(group)
        out.loc[group.index, "eslesme_kurali"] = rule
        if conflicts:
            out.loc[group.index, "eslesme_durumu"] = REVIEW
            out.loc[group.index, "celiski_alanlari"] = ", ".join(conflicts)
        else:
            out.loc[group.index, "eslesme_durumu"] = MERGED
            out.loc[group.index, "kisi_no"] = group["_no"].min()
    return out
