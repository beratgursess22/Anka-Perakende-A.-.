"""Ham dosyaları hiçbir değeri dönüştürmeden okur."""
import json
from pathlib import Path

import openpyxl
import pandas as pd

ENCODINGS = ("utf-8-sig", "cp1254")


def detect_encoding(path: Path) -> str:
    """UTF-8 çözülemezse Türkçe Windows kod sayfasına (cp1254) düşer."""
    raw = path.read_bytes()
    for encoding in ENCODINGS:
        try:
            raw.decode(encoding)
            return encoding
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Desteklenmeyen karakter kodlaması: {path.name}")


def read_csv(path: Path) -> pd.DataFrame:
    """Tüm alanları metin olarak okur; boş değerler boş metin kalır."""
    return pd.read_csv(path, encoding=detect_encoding(path), dtype=str, keep_default_na=False)


def read_customers(path: Path) -> list[dict]:
    """JSON Lines ya da JSON dizi biçimindeki CRM dosyasını okur."""
    text = path.read_text(encoding=detect_encoding(path))
    if path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    data = json.loads(text)
    if isinstance(data, list):
        return data
    lists = [value for value in data.values() if isinstance(value, list)]
    if len(lists) != 1:
        raise ValueError(f"Müşteri listesi belirlenemedi: {path.name}")
    return lists[0]


def read_sheet(path: Path, sheet: str, key_column: str) -> pd.DataFrame | None:
    """Başlık satırını ``key_column`` ile bulur; sayfa yoksa ``None`` döndürür.

    Sayfanın başındaki açıklama satırları böylece atlanır.
    """
    workbook = openpyxl.load_workbook(path, data_only=True, read_only=True)
    try:
        if sheet not in workbook.sheetnames:
            return None
        rows = list(workbook[sheet].iter_rows(values_only=True))
    finally:
        workbook.close()
    for index, row in enumerate(rows):
        if key_column in row:
            body = [r for r in rows[index + 1 :] if any(v is not None for v in r)]
            return pd.DataFrame(body, columns=list(row))
    raise ValueError(f"{path.name}/{sheet}: '{key_column}' başlığı bulunamadı")
