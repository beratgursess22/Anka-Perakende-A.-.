"""Tahmin giriş noktası: python tahmin.py --ambar <dosya.duckdb>

fact_tahmin tablosunu yalnızca bu betik oluşturur. Aşama 1'de henüz uygulanmadı.
"""
import argparse
import sys
from pathlib import Path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Anka Perakende satış tahmini")
    parser.add_argument("--ambar", type=Path, required=True, help="DuckDB ambar dosyası")
    return parser.parse_args(argv)


def main() -> int:
    parse_args()
    print("Tahmin modeli henüz uygulanmadı (Aşama 1).", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
