"""Girdi klasöründeki kaynak dosyaları desenlerine göre bulur (dinamik dosya keşfi)."""
from pathlib import Path

PATTERNS: dict[str, tuple[str, ...]] = {
    "satislar": ("satislar*.csv",),
    "musteriler": ("musteriler*.json", "musteriler*.jsonl"),
    "urunler": ("urunler*.xlsx",),
    "doviz_kurlari": ("doviz_kurlari*.csv",),
    "resmi_tatiller": ("resmi_tatiller*.csv",),
}
# Temel (eksiz) adlar. Aynı anahtar birden fazla dosyada gelirse sonra okunan geçerlidir.
BASE_NAMES = {"satislar", "musteriler", "urunler", "urunler_subeler", "doviz_kurlari", "resmi_tatiller"}


def _order(path: Path) -> tuple[bool, str]:
    return path.stem not in BASE_NAMES, path.name


def discover_files(input_dir: Path) -> dict[str, list[Path]]:
    """Her kaynak türü için eşleşen dosyalar: önce temel adlı dosya, sonra ekler ada göre.

    Excel'in açık dosyalar için bıraktığı ``~$`` kilit dosyaları desenlere uymaz.
    """
    if not input_dir.is_dir():
        raise FileNotFoundError(f"Girdi klasörü bulunamadı: {input_dir}")
    return {
        source: sorted({path for pattern in patterns for path in input_dir.glob(pattern)}, key=_order)
        for source, patterns in PATTERNS.items()
    }
