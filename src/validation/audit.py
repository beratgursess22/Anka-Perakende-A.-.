"""Satır mutabakatı, karantina kayıtları ve karantina öncesi/sonrası aylık toplamlar.

Kullanım: python -m src.validation.audit --girdi data/raw
"""
import argparse
from pathlib import Path

import pandas as pd

from src.validation.dataset import Dataset, load_dataset
from src.validation.quarantine import ACCEPTED, DUPLICATE, QUARANTINED, REJECTED

STATUSES = [DUPLICATE, REJECTED, QUARANTINED, ACCEPTED]


def raw_columns(sales: pd.DataFrame) -> list[str]:
    return [c for c in sales.columns if not c.startswith("_")]


def reconciliation(sales: pd.DataFrame) -> pd.DataFrame:
    """Dosya ve işlem tipine göre: okunan = tekrar + reddedildi + karantina + kabul."""
    table = pd.crosstab([sales["_kaynak_dosya"], sales["islem_tipi"]], sales["_durum"])
    table = table.reindex(columns=STATUSES, fill_value=0)
    table.insert(0, "okunan", sales.groupby(["_kaynak_dosya", "islem_tipi"]).size())
    if not (table["okunan"] == table[STATUSES].sum(axis=1)).all():
        raise AssertionError("Satır mutabakatı tutmuyor")
    return table.reset_index()


def quarantine_records(sales: pd.DataFrame) -> pd.DataFrame:
    """Tüm orijinal sütunlar (metin olarak) ve izlenebilirlik alanları."""
    held = sales[sales["_durum"] == QUARANTINED]
    out = held[raw_columns(sales)].copy()
    out.insert(0, "kayit_kimligi",
               held["siparis_no"] + "|" + held["satir_no"] + "|" + held["islem_tipi"])
    out["kaynak_dosya"] = held["_kaynak_dosya"]
    out["kaynak_satir"] = held["_kaynak_satir"]
    out["kural_id"] = held["_kural_id"]
    out["gerekce"] = held["_gerekce"]
    return out


def monthly_audit(sales: pd.DataFrame) -> pd.DataFrame:
    """Tekrarsız, fiyatı düzeltilmiş net satış: karantina öncesi ve sonrası."""
    month = sales["_zaman"].dt.strftime("%Y-%m")
    before = sales["_durum"].isin([ACCEPTED, QUARANTINED])
    out = pd.DataFrame({
        "once": sales.loc[before, "_net_duzeltilmis"].groupby(month[before]).sum(),
        "sonra": sales.loc[sales["_durum"] == ACCEPTED, "_net_duzeltilmis"].groupby(month).sum(),
    }).fillna(0.0)
    # Yuvarlama yalnız gösterimde: ay ay yuvarlamak toplamı kuruş kaydırır.
    out["fark"] = out["once"] - out["sonra"]
    return out.rename_axis("ay").reset_index()


def _table(frame: pd.DataFrame) -> str:
    cell = lambda v: f"{v:,.2f}" if isinstance(v, float) else str(v).replace("|", "\\|")
    lines = ["| " + " | ".join(map(str, frame.columns)) + " |", "|" + "---|" * frame.shape[1]]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |"
              for row in frame.itertuples(index=False)]
    return "\n".join(lines)


def report(data: Dataset) -> str:
    s = data.sales
    recon = reconciliation(s).rename(columns={"_kaynak_dosya": "kaynak_dosya"})
    totals = s["_durum"].value_counts()
    flagged = int((s["_inceleme_notu"] != "").sum())
    monthly = monthly_audit(s)
    total = pd.DataFrame([["Toplam", monthly["once"].sum(), monthly["sonra"].sum(),
                           monthly["fark"].sum()]], columns=monthly.columns)
    return "\n\n".join([
        "# Karantina ve satır mutabakatı",
        "`python -m src.validation.audit` ile üretilir. Kurallar: `config/kalite_kurallari.json`.",
        "## Satır mutabakatı",
        f"Okunan {len(s)} = tekrar {totals.get(DUPLICATE, 0)} + reddedildi {totals.get(REJECTED, 0)}"
        f" + karantina {totals.get(QUARANTINED, 0)} + kabul {totals.get(ACCEPTED, 0)}",
        _table(recon),
        f"İnceleme işareti alan kabul satırı: {flagged}.",
        "## Karantina kayıtları",
        _table(quarantine_records(s)),
        "## Aylık net satış: karantina öncesi ve sonrası (TL)",
        "Her ikisi de tekrarsız ve K2 fiyat düzeltmesi uygulanmış satırlardır.",
        _table(pd.concat([monthly, total], ignore_index=True)),
    ]) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Karantina ve mutabakat raporu")
    parser.add_argument("--girdi", type=Path, required=True)
    parser.add_argument("--kurallar", type=Path, help="varsayılan: config/kalite_kurallari.json")
    parser.add_argument("--cikti", type=Path, default=Path("docs"))
    parser.add_argument("--red-klasoru", type=Path, default=Path("data/rejected"))
    parser.add_argument("--disa-aktar", type=Path, default=Path("data/exports"))
    args = parser.parse_args()
    data = load_dataset(args.girdi, args.kurallar)
    for folder in (args.cikti, args.red_klasoru, args.disa_aktar):
        folder.mkdir(parents=True, exist_ok=True)
    (args.cikti / "karantina_mutabakat.md").write_text(report(data), encoding="utf-8")
    quarantine_records(data.sales).to_csv(
        args.red_klasoru / "karantina.csv", index=False, encoding="utf-8-sig")
    monthly_audit(data.sales).to_csv(
        args.disa_aktar / "denetim_aylik.csv", index=False, encoding="utf-8-sig",
        float_format="%.2f")


if __name__ == "__main__":
    main()
