"""docs/data_dictionary.md ve docs/data_quality.xlsx üretir.

Kullanım: python -m src.validation.report --girdi data/raw --cikti docs
"""
import argparse
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from src.extract.readers import detect_encoding
from src.validation.control import CONTROLS
from src.validation.export_cleaned import Cleaned, clean_all
from src.validation.dataset import Dataset, load_dataset
from src.validation.profiling import profile
from src.validation.quality_checks import Issue, clean_checks, run_all_checks

HEADERS = ["Sorun No", "Tür", "Kaynak dosya", "İlgili sütun", "Açıklama",
           "Etkilenen sayı", "Birim", "Örnek kayıtlar", "Önerilen çözüm",
           "Çözümün gerekçesi", "Olası riskler", "Onay gerekli"]
WIDTHS = [9, 13, 20, 22, 55, 13, 18, 55, 40, 40, 40, 10]


def _table(headers: list[str], rows: list[list]) -> str:
    def cell(value) -> str:
        return str(value).replace("|", "\\|").replace("\n", " ")

    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


def _profile_table(frame: pd.DataFrame) -> str:
    return _table(
        ["Sütun", "Tür", "Eksik", "Benzersiz", "Tarih aralığı", "Örnek"],
        [list(r.values()) for r in profile(frame)])


def build_dictionary(data: Dataset) -> str:
    """Kaynak profillerini, anahtarları ve ilişkileri Markdown olarak yazar."""
    s, c, p = data.sales, data.customers, data.products
    public = lambda f: f[[x for x in f.columns if not str(x).startswith("_")]]
    out = ["# Veri Sözlüğü (Grup 08)",
           "Bu dosya `python -m src.validation.report` ile üretilir; elle düzenlemeyin.",
           "Tür sütunu, dolu değerlerden çıkarılan mantıksal türdür (CSV alanları metin okunur)."]
    sources = [
        ("satislar", "CSV (virgül ayraçlı)", public(s)),
        ("musteriler", "JSON Lines, iç içe nesne", public(c)),
        ("urunler", "Excel, sayfa `Urunler`", p),
        ("urunler", "Excel, sayfa `Subeler`", data.branches),
        ("resmi_tatiller", "CSV", data.holidays),
        ("doviz_kurlari", "CSV", data.rates),
    ]
    for key, kind, frame in sources:
        paths = data.files[key]
        encoding = "" if key == "urunler" else f", kodlama: {detect_encoding(paths[0]).removesuffix('-sig')}"
        out += [f"## {', '.join(x.name for x in paths)} — {kind}",
                f"{len(frame)} satır, {frame.shape[1]} sütun{encoding}.",
                _profile_table(frame)]

    out += ["## JSON iç içe yapısı (`musteriler`)",
            "```\n{ musteri_no, ad_soyad,\n  iletisim: { eposta, telefon },\n"
            "  adres:    { sehir, ulke },\n  segment, kayit_tarihi, dogum_yili, cinsiyet }\n```",
            "İç alanlar yukarıda `iletisim.eposta` biçiminde düzleştirilmiştir."]

    out += ["## Excel `Subeler` sayfasının içeriği",
            _table(list(data.branches.columns),
                   [[v.date() if isinstance(v, pd.Timestamp) else v for v in row]
                    for row in data.branches.itertuples(index=False)])]
    categories = p["kategori"].value_counts()
    out += ["## Excel `Urunler` sayfasının içeriği",
            f"{len(p)} ürün, {p['alt_kategori'].nunique()} alt kategori, "
            f"{p['marka'].nunique()} marka. Üstte 2 açıklama ve 1 boş satır var.",
            _table(["Kategori (ham yazım)", "Ürün sayısı"],
                   [[repr(k), v] for k, v in categories.items()])]

    unique = s[~s["_tekrar"]]
    keys = [
        ["satislar", "siparis_no + satir_no + islem_tipi", int(unique.duplicated(
            ["siparis_no", "satir_no", "islem_tipi"]).sum()), "Ham veride tekrar var; tekilleştirme sonrası tekil"],
        ["musteriler", "musteri_no", int(c["musteri_no"].duplicated().sum()), "Kayıt anahtarıdır, kişi anahtarı değil"],
        ["Urunler", "urun_kodu", int(p["urun_kodu"].duplicated().sum()), ""],
        ["Subeler", "sube_kodu", int(data.branches["sube_kodu"].duplicated().sum()), ""],
        ["resmi_tatiller", "tarih", int(data.holidays["tarih"].duplicated().sum()), "(tarih, tatil_adi) tekil"],
        ["doviz_kurlari", "donem", int(data.rates["donem"].duplicated().sum()), "Aylık"],
    ]
    out += ["## Potansiyel birincil anahtarlar",
            _table(["Kaynak", "Aday anahtar", "Tekrar sayısı", "Not"], keys)]

    ids = pd.to_numeric(unique.loc[unique["musteri_id"] != "ANONIM", "musteri_id"])
    months = unique["_zaman"].dt.strftime("%Y-%m")
    links = [
        ["satislar.urun_kodu → Urunler.urun_kodu", unique["urun_kodu"].isin(p["urun_kodu"]).mean()],
        ["satislar.sube_kodu (normalize) → Subeler.sube_kodu",
         unique["_sube"].isin(data.branches["sube_kodu"]).mean()],
        ["satislar.musteri_id → musteriler.musteri_no (ANONIM hariç)", ids.isin(c["_no"]).mean()],
        ["satislar.tarih (ay) → doviz_kurlari.donem", months.isin(data.rates["donem"]).mean()],
    ]
    out += ["## Dosyalar arası ilişkiler",
            _table(["İlişki", "Eşleşen satır oranı"], [[a, f"%{b * 100:.2f}"] for a, b in links]),
            "`satislar.tarih` (gün) → `resmi_tatiller.tarih` isteğe bağlı ilişkidir. "
            "`IADE` satırları aynı `siparis_no + satir_no`'lu `SATIS` satırına başvurur."]
    return "\n\n".join(out) + "\n"


def _style(sheet, widths: list[int]) -> None:
    for index, width in enumerate(widths):
        sheet.column_dimensions[chr(ord("A") + index)].width = width
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    for row in sheet.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = sheet.dimensions


CONTROL_HEADERS = ["Sorun No", "Sorun", "Kaynak", "Etkilenen kayıt sayısı", "Birim",
                   "Uygulanan çözüm", "İlgili Python fonksiyonu", "Temizlik sonrası durum",
                   "Kalan ihlal", "Test sonucu", "Kalan risk", "Tespit", "Karar", "Fonksiyon",
                   "Gerçek veride uygulandı", "Doğrulandı", "Otomatik test"]
CONTROL_WIDTHS = [9, 55, 18, 12, 18, 40, 42, 24, 10, 14, 45, 8, 12, 10, 12, 11, 14]


def run_tests() -> dict[str, str]:
    """pytest'i çalıştırır ve test adı -> GEÇTİ / KALDI / ATLANDI döndürür."""
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory() as folder:
        xml = Path(folder) / "sonuc.xml"
        subprocess.run([sys.executable, "-m", "pytest", "tests/test_cleaning.py", "-q",
                        f"--junitxml={xml}"], cwd=root, capture_output=True, check=False)
        outcomes = {}
        for case in ET.parse(xml).getroot().iter("testcase"):
            tags = {child.tag for child in case}
            outcomes[case.get("name")] = ("KALDI" if tags & {"failure", "error"}
                                          else "ATLANDI" if "skipped" in tags else "GEÇTİ")
    return outcomes


def control_rows(issues: list[Issue], result: Cleaned, tests: dict[str, str]) -> list[list]:
    """Her sorun için kalan ihlal ve test sonucu gerçek çalıştırmadan gelir."""
    if len(issues) != len(CONTROLS):
        raise ValueError("Sorun listesi ile kontrol listesi uyuşmuyor")
    rows = []
    for number, (issue, control) in enumerate(zip(issues, CONTROLS), start=1):
        residual = control.residual(result)
        outcome = tests.get(control.test, "YOK")
        rows.append([
            f"DQ-{number:02d}", issue.description, issue.source, issue.count, issue.unit,
            control.solution, f"src.{control.function}",
            control.state if residual == 0 else "BAŞARISIZ", residual,
            f"{outcome} ({control.test})", issue.risk, "Evet", control.decision, "Evet", "Evet",
            "Evet" if residual == 0 else "Hayır", "Evet" if control.test in tests else "Hayır"])
    return rows


def write_quality_workbook(issues: list[Issue], checks: list[tuple[str, int]], path: Path,
                           controls: list[list]) -> None:
    book = Workbook()
    control_sheet = book.active
    control_sheet.title = "Kontrol_Tablosu"
    control_sheet.append(CONTROL_HEADERS)
    for row in controls:
        control_sheet.append(row)
    _style(control_sheet, CONTROL_WIDTHS)
    sheet = book.create_sheet("Sorunlar")
    sheet.append(HEADERS)
    for number, i in enumerate(issues, start=1):
        sheet.append([f"DQ-{number:02d}", i.kind, i.source, i.column, i.description,
                      i.count, i.unit, i.examples, i.solution, i.rationale, i.risk,
                      "Evet" if i.needs_approval else "Hayır"])
    _style(sheet, WIDTHS)
    clean = book.create_sheet("Temiz_Kontroller")
    clean.append(["Kontrol", "İhlal eden satır"])
    for name, count in checks:
        clean.append([name, count])
    _style(clean, [55, 20])
    book.save(path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Veri keşfi ve kalite raporu")
    parser.add_argument("--girdi", type=Path, required=True)
    parser.add_argument("--cikti", type=Path, default=Path("docs"))
    args = parser.parse_args()

    data = load_dataset(args.girdi)
    args.cikti.mkdir(parents=True, exist_ok=True)
    (args.cikti / "data_dictionary.md").write_text(build_dictionary(data), encoding="utf-8")
    issues = run_all_checks(data)
    checks = clean_checks(data)
    controls = control_rows(issues, clean_all(args.girdi), run_tests())
    write_quality_workbook(issues, checks, args.cikti / "data_quality.xlsx", controls)
    print("Test/durum:", sorted({(r[7], r[9].split()[0]) for r in controls}))
    for number, issue in enumerate(issues, start=1):
        print(f"DQ-{number:02d} {issue.count:>6} {issue.unit:<24} {issue.source} {issue.column}")
    print("Temiz olmayan kontrol:", [c for c in checks if c[1]])


if __name__ == "__main__":
    main()
