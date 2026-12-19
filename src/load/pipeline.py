"""ETL akışı: keşif, referanslar, boyutlar, satışlar, doğrulama. Tek transaction."""
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import duckdb
import pandas as pd

from src.extract.discovery import discover_files
from src.extract.readers import read_csv
from src.load import dimensions, sales as facts
from src.load.state import digest, history_rows, known_references, waiting_rows
from src.transform import cleaning
from src.transform.identity import RAW_COLUMNS
from src.validation.dataset import load_dataset

SQL = Path(__file__).resolve().parents[2] / "sql"
EMPTY_VIEWS = ["v_kalite_iade_bagi", "v_kalite_iade_asimi", "v_kalite_boyut"]


@dataclass
class Summary:
    run: int
    reconciliation: pd.DataFrame
    added_rows: int = 0
    added_net: Decimal = Decimal(0)
    reprocessed: int = 0
    relinked: int = 0
    warnings: list[str] = field(default_factory=list)


def _total(con) -> Decimal:
    return con.execute("SELECT coalesce(sum(net_tutar_tl), 0) FROM fact_satis").fetchone()[0]


def _register_files(con, run: int, files: dict[str, list[Path]]) -> dict[str, int]:
    keys = {}
    for kind, paths in files.items():
        for path in paths:
            content = path.read_bytes()
            keys[path.name] = con.execute(
                "INSERT INTO etl_kaynak_dosya (calistirma_key, kaynak_turu, dosya_adi, sha256, "
                "boyut_bayt) VALUES (?, ?, ?, ?, ?) RETURNING dosya_key",
                [run, kind, path.name, __import__("hashlib").sha256(content).hexdigest(),
                 len(content)]).fetchone()[0]
    return keys


def _pending(con, files: list[Path]) -> pd.DataFrame:
    """Ambar geçmişi + referans bekleyen satırlar. Yeni dosyada da gelen bekleyen satır atlanır."""
    waiting = waiting_rows(con)
    if len(waiting) and files:
        incoming = pd.concat([read_csv(p) for p in files], ignore_index=True)
        seen = {digest(v) for v in incoming[RAW_COLUMNS].itertuples(index=False)}
        waiting = waiting[~waiting["_ham_ozet"].isin(seen)]
    parts = [f for f in (history_rows(con), waiting) if len(f)]
    if parts:
        return pd.concat(parts, ignore_index=True)
    return pd.DataFrame(columns=RAW_COLUMNS + ["_kaynak_dosya", "_kaynak_satir"], dtype=object)


def _load(con, input_dir: Path, run: int, rules_path: Path | None) -> Summary:
    files = discover_files(input_dir)
    if not any(files.values()):
        raise FileNotFoundError(f"Girdi klasöründe tanınan dosya yok: {input_dir}")
    file_keys = _register_files(con, run, files)
    reference = cleaning.load_reference()
    before_total = _total(con)

    data = load_dataset(input_dir, rules_path, known=known_references(con),
                        pending=_pending(con, files["satislar"]))
    for column in ("_ham_ozet", "_dosya_key"):
        if column not in data.sales:
            data.sales[column] = None
    fresh = data.sales["_dosya_key"].isna() & ~data.sales["_gecmis"]
    data.sales.loc[fresh, "_dosya_key"] = data.sales.loc[fresh, "_kaynak_dosya"].map(file_keys)

    warnings = dimensions.load_products_and_branches(con, files, reference)
    warnings += dimensions.load_rates(con, files)
    dimensions.load_calendar(con, files, data)
    warnings += dimensions.load_customers(con, data, reference)

    new = facts.settle(con, data)
    clean = facts.insert_facts(con, data, new)
    facts.store_rejected(con, run, new)
    facts.store_conflicts(con, data, new)
    facts.store_changes(con, run, new, clean)
    sale_files = {p.name: file_keys[p.name] for p in files["satislar"]}
    facts.store_reconciliation(con, run, sale_files, new)
    for message in warnings:
        con.execute("INSERT INTO etl_uyari (calistirma_key, seviye, kural_id, aciklama) "
                    "VALUES (?, 'inceleme', 'REFERANS', ?)", [run, message])

    # E3: CRM kaydı gelen satışlar aynı satırda gerçek kişiye bağlanır.
    relinked = len(con.execute(
        "UPDATE fact_satis SET musteri_key = e.musteri_key FROM musteri_esleme e "
        "WHERE fact_satis.musteri_key = -2 AND fact_satis.crm_musteri_no = e.musteri_no "
        "RETURNING satis_key").fetchall())

    added = sum(clean["net_tutar_tl"], Decimal(0))
    if _total(con) != before_total + added:
        raise AssertionError(f"Parasal mutabakat tutmuyor: {_total(con)} != {before_total + added}")
    verify(con)
    reconciliation = con.execute(
        "SELECT d.dosya_adi, m.* EXCLUDE (calistirma_key, dosya_key) FROM etl_mutabakat m "
        "JOIN etl_kaynak_dosya d USING (dosya_key) WHERE m.calistirma_key = ? ORDER BY 1",
        [run]).df()
    waiting = new["_ham_ozet"].notna()
    return Summary(run=run, reconciliation=reconciliation, added_rows=len(clean), added_net=added,
                   reprocessed=int(waiting.sum()), relinked=relinked, warnings=warnings)


def verify(con) -> None:
    """Commit öncesi: görünüm tutarlılığı ve boş olması gereken görünümler."""
    for view in EMPTY_VIEWS:
        count = con.execute(f"SELECT count(*) FROM {view}").fetchone()[0]
        if count:
            raise AssertionError(f"{view}: {count} ihlal")
    facts_count, view_count = con.execute(
        "SELECT (SELECT count(*) FROM fact_satis), "
        "(SELECT coalesce(sum(satir_sayisi), 0) FROM v_kontrol_islem)").fetchone()
    if facts_count != view_count:
        raise AssertionError("v_kontrol_islem fact satır sayısını vermiyor")


def open_warehouse(path: Path) -> duckdb.DuckDBPyConnection:
    """Ambarı açar; şema ve görünümleri var olan veriyi bozmadan kurar."""
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    for name in ("schema.sql", "views.sql"):
        con.execute((SQL / name).read_text(encoding="utf-8"))
    return con


def run_etl(input_dir: Path, warehouse: Path, rules_path: Path | None = None) -> Summary:
    """Tek koşu. Hata olursa hiçbir veri yazılmaz; yalnız koşu ``hatali`` olarak kalır."""
    con = open_warehouse(warehouse)
    try:
        run = con.execute("INSERT INTO etl_calistirma (girdi_klasoru) VALUES (?) "
                          "RETURNING calistirma_key", [input_dir.name]).fetchone()[0]
        try:
            con.execute("BEGIN TRANSACTION")
            summary = _load(con, input_dir, run, rules_path)
            con.execute("UPDATE etl_calistirma SET durum = 'basarili', "
                        "bitis_zamani = current_timestamp WHERE calistirma_key = ?", [run])
            con.execute("COMMIT")
        except BaseException as error:
            con.execute("ROLLBACK")
            con.execute("UPDATE etl_calistirma SET durum = 'hatali', hata_mesaji = ?, "
                        "bitis_zamani = current_timestamp WHERE calistirma_key = ?",
                        [f"{type(error).__name__}: {error}"[:500], run])
            raise
        return summary
    finally:
        con.close()
