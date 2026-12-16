"""Girdi klasöründeki kaynak dosyaları desenlerine göre bulur (dinamik dosya keşfi)."""
from pathlib import Path

PATTERNS: dict[str, tuple[str, ...]] = {
    "satislar": ("satislar*.csv",),
    "musteriler": ("musteriler*.json", "musteriler*.jsonl"),
    "urunler": ("urunler*.xlsx",),
    "doviz_kurlari": ("doviz_kurlari*.csv",),
    "resmi_tatiller": ("resmi_tatiller*.csv",),
}


def discover_files(input_dir: Path) -> dict[str, list[Path]]:
    """Her kaynak türü için eşleşen dosyaları ada göre sıralı döndürür.

    Excel'in açık dosyalar için bıraktığı ``~$`` kilit dosyaları desenlere uymaz.
    """
    if not input_dir.is_dir():
        raise FileNotFoundError(f"Girdi klasörü bulunamadı: {input_dir}")
    return {
        source: sorted({path for pattern in patterns for path in input_dir.glob(pattern)})
        for source, patterns in PATTERNS.items()
    }
