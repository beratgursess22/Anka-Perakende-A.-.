"""Onaylı düzeltmeler.

python -m tools.duzelt kur --ambar <db> --donem 2024-03 --kur 32.1500 --gerekce "..." [--uygula]
python -m tools.duzelt ret --ambar <db> --no 5 --gerekce "..."
python -m tools.duzelt cakisma --ambar <db> --no 3 --karar uygula|reddet --gerekce "..."
"""
import argparse
from decimal import Decimal
from pathlib import Path

from src.load.corrections import close_rejected, correct_rate, decide_conflict


def main() -> None:
    parser = argparse.ArgumentParser(description="Onaylı ambar düzeltmeleri")
    commands = parser.add_subparsers(dest="komut", required=True)
    rate = commands.add_parser("kur")
    rate.add_argument("--donem", required=True)
    rate.add_argument("--kur", type=Decimal, required=True)
    rate.add_argument("--uygula", action="store_true", help="verilmezse yalnız etki gösterilir")
    conflict = commands.add_parser("cakisma")
    conflict.add_argument("--no", type=int, required=True)
    conflict.add_argument("--karar", choices=["uygula", "reddet"], required=True)
    rejected = commands.add_parser("ret")
    rejected.add_argument("--no", type=int, required=True, help="etl_red.red_key")
    for sub in (rate, conflict, rejected):
        sub.add_argument("--ambar", type=Path, required=True)
        sub.add_argument("--gerekce", required=True)
    args = parser.parse_args()
    if args.komut == "kur":
        result = correct_rate(args.ambar, args.donem, args.kur, args.gerekce, args.uygula)
        for name, value in result.items():
            print(f"{name}: {value}")
    elif args.komut == "ret":
        close_rejected(args.ambar, args.no, args.gerekce)
        print(f"Ret kaydı kapatıldı: {args.no}")
    else:
        changed = decide_conflict(args.ambar, args.no, args.karar == "uygula", args.gerekce)
        print("Güncellenen alanlar:", ", ".join(changed) or "yok")


if __name__ == "__main__":
    main()
