import openpyxl
import pytest

from src.extract.discovery import discover_files
from src.extract.readers import read_csv, read_sheet


def test_patterns_pick_up_renamed_files(tmp_path):
    for name in ["satislar_2025_07.csv", "satislar.csv", "musteriler_yeni.json",
                 "~$urunler.xlsx", "baska.csv"]:
        (tmp_path / name).touch()
    found = discover_files(tmp_path)
    assert [p.name for p in found["satislar"]] == ["satislar.csv", "satislar_2025_07.csv"]
    assert [p.name for p in found["musteriler"]] == ["musteriler_yeni.json"]
    assert found["urunler"] == []


def test_missing_folder_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        discover_files(tmp_path / "yok")


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1254"])
def test_csv_encodings(tmp_path, encoding):
    path = tmp_path / "satislar.csv"
    path.write_text("sube_kodu\nŞube 1\n", encoding=encoding)
    assert read_csv(path)["sube_kodu"].tolist() == ["Şube 1"]


def test_sheet_header_is_located_and_missing_sheet_is_allowed(tmp_path):
    path = tmp_path / "urunler.xlsx"
    book = openpyxl.Workbook()
    book.active.title = "Urunler"
    for row in [["Başlık"], [], ["urun_kodu", "urun_adi"], ["P0001", "x"]]:
        book.active.append(row)
    book.save(path)
    assert read_sheet(path, "Urunler", "urun_kodu")["urun_kodu"].tolist() == ["P0001"]
    assert read_sheet(path, "Subeler", "sube_kodu") is None
