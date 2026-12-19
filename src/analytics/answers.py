"""Altı iş sorusunun tek hesaplama kaynağı: sql/is_sorulari.sql üzerinden.

``cevaplar.json`` ve ``docs/is_sorulari.md`` buradan üretilir; dashboard da ``compute`` işlevini
kullanmalıdır. Sonuçlar hiçbir yerde elle yazılmaz.

python -m src.analytics.answers --ambar data/warehouse/anka.duckdb [--duyarlilik data/raw]
"""
import argparse
import json
import re
import tempfile
from decimal import Decimal
from pathlib import Path

import duckdb

from src.load.pipeline import run_etl
from src.validation.quarantine import DEFAULT_RULES

ROOT = Path(__file__).resolve().parents[2]
GROUP_NO = 8


def queries() -> dict[str, str]:
    text = (ROOT / "sql" / "is_sorulari.sql").read_text(encoding="utf-8")
    return dict(re.findall(r"-- name: (\w+)\n(.*?);", text, flags=re.S))


def _plain(value):
    return float(value) if isinstance(value, (Decimal, float)) else value


def _first(con: duckdb.DuckDBPyConnection, name: str) -> tuple:
    row = con.execute(queries()[name]).fetchone()
    if row is None or row[0] is None:
        raise ValueError(f"{name}: ambarda bu soruyu cevaplayacak veri yok")
    return tuple(_plain(v) for v in row)


def compute(con: duckdb.DuckDBPyConnection) -> dict:
    """``cevaplar_sablon.json`` yapısında cevaplar."""
    s1, s2, s3, s4, s5, s6 = (_first(con, f"s{i}") for i in range(1, 7))
    return {
        "grup": GROUP_NO,
        "s1": {"sube_kodu": s1[0], "net_satis_tl": s1[1]},
        "s2": {"kategori": s2[0], "artis_yuzde": s2[1]},
        "s3": {"ortalama_siparis_tl": s3[0]},
        "s4": {"kategori": s4[0], "iade_orani_yuzde": s4[1]},
        "s5": {"fark_yuzde": s5[0]},
        "s6": {"tekil_musteri": int(s6[0])},
    }


def sensitivity(input_dir: Path) -> dict:
    """Karantinadaki satırlar kabul edilseydi cevaplar ne olurdu (geçici ambarda, K1)."""
    rules = json.loads(DEFAULT_RULES.read_text(encoding="utf-8"))
    rules["miktar"]["karantina"]["eylem"] = "kabul"
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "kural.json"
        path.write_text(json.dumps(rules, ensure_ascii=False), encoding="utf-8")
        warehouse = Path(folder) / "karantina_dahil.duckdb"
        run_etl(input_dir, warehouse, path)
        con = duckdb.connect(str(warehouse), read_only=True)
        try:
            return compute(con)
        finally:
            con.close()


QUESTIONS = {
    "s1": ("2024 yılında net satışı en yüksek şube ve tutarı",
           "`t.yil = 2024`; tüm satış ve iade satırları (iade eksi); şube bazında `sum(net_tutar_tl)`, "
           "en büyüğü. Eşitlikte küçük şube kodu."),
    "s2": ("İzmir şubelerinde 2024 2. çeyrekte 2023'ün aynı çeyreğine göre en çok artan kategori",
           "`s.sehir = 'İzmir'`, `t.ceyrek = 2`; kategori bazında net satış; "
           "artış = (2024 − 2023) / 2023 × 100. **Yüzde artışı esastır (K14).** "
           "2023 net satışı sıfır ya da negatif olan kategori sıralamaya girmez."),
    "s3": ("Öğrenci segmentinin 2024 ortalama sipariş tutarı",
           "Yalnız `SATIS`; `t.yil = 2024`; kişinin segmenti `Öğrenci`; önce `siparis_no` bazında toplam, "
           "sonra siparişlerin ortalaması. İndirim uygulanmış tutar. Anonim satışlar segmentsizdir."),
    "s4": ("Ocak 2023 – Haziran 2025 iade oranı en yüksek kategori",
           "İşlem tarihi 2023-01-01 – 2025-06-30; iade oranı = `IADE` mutlak toplamı / `SATIS` toplamı × 100 "
           "(tutar bazında, adet değil). İade, gerçekleştiği tarihe yazılır."),
    "s5": ("2024 tatil günlerinin günlük ortalama net satışı diğer günlerden yüzde kaç farklı",
           "2024'ün her takvim günü (hafta sonu dahil, satışsız gün 0); tatil = `resmi_tatiller` "
           "dosyasındaki gün; fark = (tatil ort. − diğer ort.) / diğer ort. × 100. Negatif değer düşüştür."),
    "s6": ("2024'te en az bir satış yapan tekil müşteri",
           "Yalnız `SATIS`; `t.yil = 2024`; anonim ve CRM'de doğrulanmamış numaralar hariç (K13); "
           "aynı kişinin kayıtları tek sayılır (K3)."),
}


def _format(value) -> str:
    return f"{value:,.2f}" if isinstance(value, (Decimal, float)) else str(value)


def _table(con, sql: str) -> list[str]:
    cursor = con.execute(sql)
    header = [c[0] for c in cursor.description]
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return lines + ["| " + " | ".join(map(_format, row)) + " |" for row in cursor.fetchall()]


def document(con, answers: dict, alternative: dict | None = None) -> str:
    """Yöntem, filtre, sonuç ve dayanak tabloları."""
    sql = queries()
    ranking = lambda name: sql[name].replace("LIMIT 1", "")
    lines = ["# İş soruları (Grup 08)", "",
             "Bu dosya `python -m src.analytics.answers` ile üretilir; elle düzenlemeyin.",
             "Sorgular: [sql/is_sorulari.sql](../sql/is_sorulari.sql). Cevap dosyası: "
             "[cevaplar.json](../cevaplar.json). Tutarlar TL, gösterim 2 ondalık.", "",
             "Ortak tanım: satır net tutarı = adet × birim fiyat (TL) × (1 − indirim); iadeler eksi. "
             "Birebir tekrarlar, karantina (K1) ve reddedilen satırlar hesaba girmez.", ""]
    for name, (title, method) in QUESTIONS.items():
        values = ", ".join(f"`{k}` = **{_format(v)}**" for k, v in answers[name].items())
        lines += [f"## {name.upper()}. {title}", "", f"Cevap: {values}", "", f"Yöntem: {method}", ""]
        lines += _table(con, ranking(name))
        if name == "s2":
            top = _first(con, "s2_tl")
            lines += ["", f"Alternatif ölçüt (TL artışı): **{top[0]}**, {_format(top[1])} TL "
                          f"(yüzde {_format(top[2])}). Teslim cevabı yüzde ölçütüdür.", ""]
            lines += _table(con, ranking("s2_tl"))
        lines.append("")
    if alternative:
        lines += ["## Duyarlılık: karantinadaki satırlar dahil edilseydi (K1)", "",
                  "Geçici bir ambarda hesaplanır; teslim cevabı değildir.", "",
                  "| Soru | Teslim cevabı | Karantina dahil |", "|---|---|---|"]
        for name in QUESTIONS:
            show = lambda data: "; ".join(_format(v) for v in data[name].values())
            lines.append(f"| {name.upper()} | {show(answers)} | {show(alternative)} |")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="İş sorularının cevaplarını üretir")
    parser.add_argument("--ambar", type=Path, required=True)
    parser.add_argument("--cikti", type=Path, default=ROOT / "cevaplar.json")
    parser.add_argument("--belge", type=Path, default=ROOT / "docs" / "is_sorulari.md")
    parser.add_argument("--duyarlilik", type=Path, help="ham veri klasörü; K1 etkisini de yazar")
    args = parser.parse_args(argv)
    con = duckdb.connect(str(args.ambar), read_only=True)
    try:
        answers = compute(con)
        alternative = sensitivity(args.duyarlilik) if args.duyarlilik else None
        text = document(con, answers, alternative)
    finally:
        con.close()
    args.cikti.write_text(json.dumps(answers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.belge.write_text(text, encoding="utf-8")
    print(json.dumps(answers, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
