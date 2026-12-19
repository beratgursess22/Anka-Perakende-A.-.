"""ETL giriş noktası: python etl.py --girdi <klasor> --ambar <dosya.duckdb>

İş mantığı src/load, src/transform ve src/validation altındadır. fact_tahmin'e dokunulmaz.
"""
import argparse
import sys
from pathlib import Path

from src.load.outputs import export_csv, report
from src.load.pipeline import run_etl

ROOT = Path(__file__).resolve().parent


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Anka Perakende ETL")
    parser.add_argument("--girdi", type=Path, required=True, help="ham dosya klasörü")
    parser.add_argument("--ambar", type=Path, required=True, help="DuckDB ambar dosyası")
    parser.add_argument("--cikti", type=Path, default=ROOT / "data/exports", help="denetim CSV klasörü")
    parser.add_argument("--gunluk", type=Path, default=ROOT / "outputs/logs", help="rapor klasörü")
    parser.add_argument("--kurallar", type=Path, help="kalite kuralları dosyası")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        summary = run_etl(args.girdi, args.ambar, args.kurallar)
    except Exception as error:
        print(f"ETL başarısız, veri yazılmadı: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    # Buradan sonrası commit edilmiş veriyi yalnız okur.
    try:
        export_csv(args.ambar, args.cikti)
        text = report(args.ambar, summary)
        args.gunluk.mkdir(parents=True, exist_ok=True)
        (args.gunluk / f"etl_{summary.run:04d}.md").write_text(text, encoding="utf-8")
    except Exception as error:
        print(f"Veri ambara YAZILDI (koşu {summary.run}), ancak CSV/rapor çıktısı üretilemedi: "
              f"{type(error).__name__}: {error}\nSorunu giderip aynı komutu yeniden çalıştırın; "
              "satışlar iki kez yüklenmez.", file=sys.stderr)
        return 2
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
