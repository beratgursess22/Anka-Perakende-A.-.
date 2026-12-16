"""Satır mutabakatı, karantina kayıtları ve karantina öncesi/sonrası aylık toplamlar.

Kullanım: python -m src.validation.audit --girdi data/raw
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

from src.validation.dataset import Dataset, load_dataset
from src.validation.quarantine import (ACCEPTED, CONFLICT, CRITICAL, DUPLICATE, NORMAL,
                                       QUARANTINED, REJECTED, WARNING)

STATUSES = [DUPLICATE, CONFLICT, REJECTED, QUARANTINED, ACCEPTED]


def raw_columns(sales: pd.DataFrame) -> list[str]:
    return [c for c in sales.columns if not c.startswith("_")]


def reconciliation(sales: pd.DataFrame) -> pd.DataFrame:
    """Dosya ve işlem tipine göre: okunan = tekrar + çakışma + reddedildi + karantina + kabul."""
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


def critical_records(sales: pd.DataFrame) -> pd.DataFrame:
    """Kritik uyarılı satırlar: toplamlara girip girmediği ve tutarı ile."""
    rows = sales[sales["_seviye"] == CRITICAL]
    return pd.DataFrame({
        "kayit_kimligi": rows["siparis_no"] + "|" + rows["satir_no"] + "|" + rows["islem_tipi"],
        "kaynak_dosya": rows["_kaynak_dosya"], "adet": rows["adet"],
        "net_tl": rows["_net_duzeltilmis"], "durum": rows["_durum"],
        "toplama_dahil": (rows["_durum"] == ACCEPTED).map({True: "EVET", False: "hayır"}),
        "not": rows["_inceleme_notu"],
    })


def load_impact(previous: pd.Series, new_rows: pd.DataFrame) -> pd.DataFrame:
    """Yeni satırların aylık toplama etkisi.

    ``previous``: ay ("YYYY-MM") -> yükleme öncesi net satış. ``new_rows``: yalnız ilk kez
    yüklenen, sınıflandırılmış satırlar. ETL bunu koşu ve dosya başına saklayacak.
    """
    month = new_rows["_zaman"].dt.strftime("%Y-%m")
    kept = new_rows["_durum"] == ACCEPTED
    critical = kept & (new_rows["_seviye"] == CRITICAL)
    net = new_rows["_net_duzeltilmis"]
    added = net[kept].groupby(month[kept]).sum()
    out = pd.DataFrame({
        "onceki": previous.reindex(added.index, fill_value=0.0),
        "eklenen": added,
        "kritik_eklenen": net[critical].groupby(month[critical]).sum().reindex(
            added.index, fill_value=0.0),
    })
    out["sonraki"] = out["onceki"] + out["eklenen"]
    return out.rename_axis("ay").reset_index()


def file_impact(sales: pd.DataFrame) -> pd.DataFrame:
    """Kaynak dosya başına toplama giren, kritik ve dışarıda tutulan tutarlar."""
    net = sales["_net_duzeltilmis"]
    kept = sales["_durum"] == ACCEPTED
    columns = {
        "toplama_giren": net.where(kept, 0.0),
        "bunun_kritik_kismi": net.where(kept & (sales["_seviye"] == CRITICAL), 0.0),
        "karantinada": net.where(sales["_durum"] == QUARANTINED, 0.0),
    }
    return pd.DataFrame(columns).groupby(sales["_kaynak_dosya"]).sum().rename_axis(
        "kaynak_dosya").reset_index()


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
    levels = s.loc[s["_durum"] == ACCEPTED, "_seviye"].value_counts()
    critical = critical_records(s)
    leaked = critical[critical["durum"] == ACCEPTED]
    monthly = monthly_audit(s)
    total = pd.DataFrame([["Toplam", monthly["once"].sum(), monthly["sonra"].sum(),
                           monthly["fark"].sum()]], columns=monthly.columns)
    return "\n\n".join([
        "# Karantina ve satır mutabakatı",
        "`python -m src.validation.audit` ile üretilir. Kurallar: `config/kalite_kurallari.json`.",
        "## Satır mutabakatı",
        f"Okunan {len(s)} = tekrar {totals.get(DUPLICATE, 0)} + çakışma {totals.get(CONFLICT, 0)} + "
        f"reddedildi {totals.get(REJECTED, 0)}"
        f" + karantina {totals.get(QUARANTINED, 0)} + kabul {totals.get(ACCEPTED, 0)}",
        _table(recon),
        "## Uyarı seviyeleri (kabul edilen satırlar)",
        f"{NORMAL}: {levels.get(NORMAL, 0)} · {WARNING}: {levels.get(WARNING, 0)} · "
        f"{CRITICAL}: {levels.get(CRITICAL, 0)}",
        "## Kritik uyarılar",
        f"{len(critical)} kritik satır; bunlardan **{len(leaked)} tanesi satış toplamlarına dahil** "
        f"(net {leaked['net_tl'].sum():,.2f} TL).",
        _table(critical),
        "## Toplamlara etki (dosya başına)",
        _table(file_impact(s)),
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
    leaked = critical_records(data.sales).query("durum == @ACCEPTED")
    if len(leaked):
        print(f"KRİTİK UYARI: {len(leaked)} satır toplamlara dahil, net "
              f"{leaked['net_tl'].sum():,.2f} TL. Ayrıntı: {args.cikti / 'karantina_mutabakat.md'}",
              file=sys.stderr)
    monthly_audit(data.sales).to_csv(
        args.disa_aktar / "denetim_aylik.csv", index=False, encoding="utf-8-sig",
        float_format="%.2f")


if __name__ == "__main__":
    main()
