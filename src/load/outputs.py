"""Denetim CSV'leri ve koşu raporu (müşteri niteliği içermez)."""
from pathlib import Path

import duckdb

from src.load.pipeline import Summary

TABLES = ["fact_satis", "dim_tarih", "dim_urun", "dim_sube", "dim_musteri", "musteri_esleme",
          "ref_kur", "ref_tatil", "etl_calistirma", "etl_kaynak_dosya", "etl_mutabakat",
          "etl_red", "etl_cakisma", "etl_duzeltme", "etl_uyari"]
EXPORTS = {
    "tablo_satir_sayilari": " UNION ALL ".join(
        f"SELECT '{t}' AS tablo, count(*) AS satir_sayisi FROM {t}" for t in TABLES),
    "aylik_net_satis": "SELECT * FROM v_kontrol_aylik ORDER BY ay",
    "sube_ay_net_satis": "SELECT * FROM v_kontrol_sube_ay ORDER BY ay, sube_kodu",
    "aylik_islem_sayilari": "SELECT * FROM v_kontrol_islem ORDER BY ay, islem_tipi",
    "urun_kontrol": "SELECT * FROM v_kontrol_urun ORDER BY urun_kodu",
    "musteri_kontrol": "SELECT * FROM v_kontrol_musteri ORDER BY musteri_no",
    "etl_mutabakat": "SELECT m.calistirma_key, d.dosya_adi, m.* EXCLUDE (calistirma_key, dosya_key) "
                     "FROM etl_mutabakat m JOIN etl_kaynak_dosya d USING (dosya_key) ORDER BY 1, 2",
}


def export_csv(warehouse: Path, folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(warehouse), read_only=True)
    try:
        paths = []
        for name, sql in EXPORTS.items():
            path = folder / f"{name}.csv"
            con.execute(sql).df().to_csv(path, index=False, encoding="utf-8")
            paths.append(path)
        return paths
    finally:
        con.close()


def report(warehouse: Path, summary: Summary) -> str:
    con = duckdb.connect(str(warehouse), read_only=True)
    try:
        counts = con.execute(EXPORTS["tablo_satir_sayilari"]).fetchall()
        rows, net = con.execute(
            "SELECT count(*), coalesce(sum(net_tutar_tl), 0) FROM fact_satis").fetchone()
        pending = dict(con.execute("SELECT durum, count(*) FROM etl_red "
                                   "WHERE cozum_durumu = 'bekliyor' GROUP BY durum").fetchall())
    finally:
        con.close()
    header = list(summary.reconciliation.columns)
    lines = [f"# ETL koşusu {summary.run}", "",
             f"- Eklenen fact satırı: {summary.added_rows} (net {summary.added_net:,.2f} TL)",
             f"- Ambarda fact satırı: {rows}; toplam net satış: {net:,.2f} TL",
             f"- Yeniden işlenen bekleyen satır: {summary.reprocessed}; "
             f"müşterisi sonradan bağlanan: {summary.relinked}",
             f"- Bekleyen: reddedilen {pending.get('reddedildi', 0)}, "
             f"karantina {pending.get('karantina', 0)}", "", "## Satır mutabakatı", "",
             "| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(map(str, r)) + " |"
              for r in summary.reconciliation.itertuples(index=False)]
    lines += ["", "## Tablo satır sayıları", ""] + [f"- {t}: {n}" for t, n in counts]
    if summary.warnings:
        lines += ["", "## Referans uyarıları", ""] + [f"- {w}" for w in summary.warnings]
    return "\n".join(lines) + "\n"
