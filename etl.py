"""ETL giriş noktası: python etl.py --girdi <klasor> --ambar <dosya.duckdb>

İş mantığı src/ altında yer alacak. Aşama 1'de yükleme henüz uygulanmadı.
"""
import argparse
import sys
from pathlib import Path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Anka Perakende ETL")
    parser.add_argument("--girdi", type=Path, required=True, help="ham dosya klasörü")
    parser.add_argument("--ambar", type=Path, required=True, help="DuckDB ambar dosyası")
    return parser.parse_args(argv)


def main() -> int:
    parse_args()
    print("ETL henüz uygulanmadı (Aşama 1: mimari ve veri keşfi).", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
