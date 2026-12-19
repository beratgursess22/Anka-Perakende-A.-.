"""Tahmin giriş noktası: python tahmin.py --ambar <dosya.duckdb>

fact_tahmin tablosunu yalnızca bu betik oluşturur. Eğitim verisi Haziran 2025 ile sınırlıdır;
tablo doluysa teslim tahmini korunur (``--yeniden`` ile aynı sınırla yeniden hesaplanır).
"""
import argparse
import sys
from pathlib import Path

import duckdb

from src.forecasting.pipeline import write_forecast


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Anka Perakende satış tahmini")
    parser.add_argument("--ambar", type=Path, required=True, help="DuckDB ambar dosyası")
    parser.add_argument("--yeniden", action="store_true", help="Var olan tahminin üzerine yaz")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        rows, result = write_forecast(args.ambar, args.yeniden)
    except (FileNotFoundError, ValueError, duckdb.Error) as error:
        print(f"Tahmin üretilemedi, fact_tahmin değiştirilmedi: {error}", file=sys.stderr)
        return 1
    if result is None:
        print("fact_tahmin zaten dolu; teslim tahmini korundu (yeniden hesaplamak için --yeniden).")
    else:
        print(f"Seçilen model: {result.chosen.name} (test WAPE %{result.chosen.scores['wape']:.2f}, "
              f"MAPE %{result.chosen.scores['mape']:.2f})")
    for month, value, lower, upper, model in rows:
        print(f"{month:%Y-%m}  {value:>16,.2f} TL  [%80: {lower:,.2f} – {upper:,.2f}]  {model}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
