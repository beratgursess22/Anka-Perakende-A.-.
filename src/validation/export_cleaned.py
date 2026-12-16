"""Temizlenmiş denetim dosyalarını ve kaynak mutabakatını ham veriden üretir.

Kullanım: python -m src.validation.export_cleaned --girdi data/raw
Nihai ETL bu dosyaları okumaz; aynı fonksiyonları ham veriye uygular.
"""
import argparse
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pandas as pd

from src.transform import cleaning
from src.transform.entity_resolution import MERGED, build_customer_map
from src.validation.audit import quarantine_records, raw_columns
from src.validation.dataset import Dataset, load_dataset


@dataclass
class Cleaned:
    """Temiz tablolar ve dışarıda tutulan satırlar."""

    tables: dict[str, pd.DataFrame]
    excluded: dict[str, pd.DataFrame]
    data: Dataset


def clean_all(input_dir: Path, rules_path: Path | None = None) -> Cleaned:
    """Tüm kaynakları okur ve temizler; hiçbir dosya yazmaz."""
    data = load_dataset(input_dir, rules_path)
    reference = cleaning.load_reference()
    mapping = build_customer_map(data.customers.drop_duplicates("_no", keep="last"))
    mapping = mapping.sort_values("musteri_no").reset_index(drop=True)
    rates = cleaning.clean_rates(data.rates)
    sales = cleaning.clean_sales(data.sales, rates, mapping)
    start = f"{data.sales['_gun'].min():%Y-%m-%d}"

    def rows(mask: pd.Series) -> pd.DataFrame:
        held = data.sales[mask]
        out = held[raw_columns(data.sales)].copy()
        out["kaynak_dosya"], out["kaynak_satir"] = held["_kaynak_dosya"], held["_kaynak_satir"]
        out["gerekce"] = held["_gerekce"]
        return out

    return Cleaned(
        tables={
            "satislar_cleaned": sales,
            "musteriler_cleaned": cleaning.clean_customers(data.customers, reference),
            "musteri_esleme": mapping,
            "urunler_cleaned": cleaning.clean_products(data.products, reference),
            "subeler_cleaned": cleaning.clean_branches(data.branches, start),
            "resmi_tatiller_cleaned": cleaning.clean_holidays(data.holidays),
            "doviz_kurlari_cleaned": rates,
        },
        excluded={
            "karantina": quarantine_records(data.sales),
            "tekrar": rows(data.sales["_durum"] == "tekrar"),
            "cakisma": rows(data.sales["_durum"] == "cakisma"),
            "reddedilen": rows(data.sales["_durum"] == "reddedildi"),
        },
        data=data,
    )


def write(result: Cleaned, cleaned_dir: Path, rejected_dir: Path) -> list[Path]:
    paths = []
    for folder, frames in [(cleaned_dir, result.tables), (rejected_dir, result.excluded)]:
        folder.mkdir(parents=True, exist_ok=True)
        for name, frame in frames.items():
            path = folder / f"{name}.csv"
            frame.to_csv(path, index=False, encoding="utf-8-sig")
            paths.append(path)
    return paths


def _empty_cells(frame: pd.DataFrame) -> int:
    columns = [c for c in frame.columns if not str(c).startswith("_")]
    return int((frame[columns].isna() | frame[columns].astype(str).eq("")).sum().sum())


def _fixed(frame: pd.DataFrame) -> int:
    return int((frame["duzeltmeler"] != "").sum())


def reconciliation(result: Cleaned) -> pd.DataFrame:
    """Kaynak başına: ham = temiz + tekrar + çakışma + reddedilen + karantina + gün içinde birleşen
    + açıklanamayan. Açıklanamayan sıfır olmalıdır."""
    t, x, d = result.tables, result.excluded, result.data
    mapping = t["musteri_esleme"]
    merged_people = int((mapping["eslesme_durumu"] == MERGED).sum()
                        - mapping.loc[mapping["eslesme_durumu"] == MERGED, "kisi_no"].nunique())
    holidays = len(d.holidays) - len(t["resmi_tatiller_cleaned"])
    # (kaynak, ham, temiz, düzeltilen, tekrar, birleşen, düşen birleşme, çakışma, reddedilen,
    #  karantina, eksik)
    rows = [
        ("satislar", len(d.sales), len(t["satislar_cleaned"]), _fixed(t["satislar_cleaned"]),
         len(x["tekrar"]), 0, 0, len(x["cakisma"]), len(x["reddedilen"]), len(x["karantina"]), _empty_cells(d.sales)),
        ("musteriler", len(d.customers), len(t["musteriler_cleaned"]),
         _fixed(t["musteriler_cleaned"]),
         len(d.customers) - len(t["musteriler_cleaned"]), merged_people, 0, 0, 0, 0,
         _empty_cells(d.customers)),
        ("urunler", len(d.products), len(t["urunler_cleaned"]), _fixed(t["urunler_cleaned"]),
         len(d.products) - len(t["urunler_cleaned"]), 0, 0, 0, 0, 0, _empty_cells(d.products)),
        ("subeler", len(d.branches), len(t["subeler_cleaned"]), _fixed(t["subeler_cleaned"]),
         len(d.branches) - len(t["subeler_cleaned"]), 0, 0, 0, 0, 0, _empty_cells(d.branches)),
        ("resmi_tatiller", len(d.holidays), len(t["resmi_tatiller_cleaned"]), 0,
         0, holidays, holidays, 0, 0, 0, _empty_cells(d.holidays)),
        ("doviz_kurlari", len(d.rates), len(t["doviz_kurlari_cleaned"]), 0,
         len(d.rates) - len(t["doviz_kurlari_cleaned"]), 0, 0, 0, 0, 0, _empty_cells(d.rates)),
    ]
    out = pd.DataFrame(rows, columns=[
        "kaynak", "ham", "temiz", "duzeltilen", "tekrar", "birlesen", "_dusen_birlesme",
        "cakisma", "reddedilen", "karantina", "eksik_deger"])
    out["aciklanamayan"] = out["ham"] - out[
        ["temiz", "tekrar", "_dusen_birlesme", "cakisma", "reddedilen", "karantina"]].sum(axis=1)
    return out.drop(columns="_dusen_birlesme")


def net_total(result: Cleaned) -> Decimal:
    return sum(result.tables["satislar_cleaned"]["net_tutar_tl"], Decimal(0))


def report(result: Cleaned) -> str:
    frame = reconciliation(result)
    header = list(frame.columns)
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(map(str, row)) + " |" for row in frame.itertuples(index=False)]
    sales = result.tables["satislar_cleaned"]
    return "\n\n".join([
        "# Temizleme mutabakatı",
        "`python -m src.validation.export_cleaned --girdi data/raw` ile üretilir.",
        "\n".join(lines),
        "- **duzeltilen:** en az bir alanın yazımı veya değeri değişen temiz kayıt (müşteri numarasının "
        "sayıya çevrilmesi sayılmaz).\n"
        "- **birlesen:** musterilerde aynı kişiye bağlanan fazla kayıt (kayıtlar temiz dosyada durur); "
        "tatillerde aynı günde tek satıra inen fazla satır.\n"
        "- **eksik_deger:** ham veride boş hücre sayısı; hiçbiri doldurulmaz.\n"
        "- **cakisma:** aynı işlem kimliği, farklı içerik; silinmez, `data/rejected/cakisma.csv`.\n"
        "- **aciklanamayan:** ham − temiz − tekrar − çakışma − reddedilen − karantina − gün içinde birleşen.",
        "## Satış denetimi",
        f"- Kabul edilen satır: **{len(sales)}**\n- Net satış (DECIMAL): **{net_total(result):,.2f} TL**\n"
        f"- Saati kaynakta olmayan satır: {int((sales['saat'] == '').sum())}",
    ]) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Temizlenmiş denetim dosyaları")
    parser.add_argument("--girdi", type=Path, required=True)
    parser.add_argument("--temiz", type=Path, default=Path("data/cleaned"))
    parser.add_argument("--red", type=Path, default=Path("data/rejected"))
    parser.add_argument("--rapor", type=Path, default=Path("docs/temizleme_mutabakat.md"))
    args = parser.parse_args()
    result = clean_all(args.girdi)
    for path in write(result, args.temiz, args.red):
        print(path)
    args.rapor.write_text(report(result), encoding="utf-8")
    print(reconciliation(result).to_string(index=False))
    print(f"Net satış: {net_total(result):,.2f} TL")


if __name__ == "__main__":
    main()
