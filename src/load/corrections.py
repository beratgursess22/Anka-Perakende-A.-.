"""Onaylı, denetlenebilir düzeltmeler: geçmiş kur (K15) ve çakışma kararı (K12).

ETL bunları kendiliğinden yapmaz. Her işlev tek transaction'dır, gerekçe ister ve eski/yeni
değeri ``etl_duzeltme`` tablosuna yazar.
"""
import json
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

from src.load.pipeline import open_warehouse, verify
from src.validation.quarantine import return_violation

EDITABLE = {"tarih", "sube_kodu", "musteri_id", "urun_kodu", "adet", "birim_fiyat",
            "indirim_orani", "odeme_tipi", "para_birimi"}
FACT_COLUMNS = ["kur", "birim_fiyat_tl", "net_tutar_tl"]


def _net(kind: str, quantity: int, price_tl: Decimal, discount: Decimal) -> Decimal:
    sign = 1 if kind == "SATIS" else -1
    return (sign * quantity * price_tl * (1 - discount)).quantize(Decimal("0.0001"), ROUND_HALF_UP)


def _log(con, run: int, key: str, field: str, old, new, rule: str) -> None:
    con.execute(
        "INSERT INTO etl_duzeltme (calistirma_key, tablo, kayit_kimligi, alan, eski_deger, "
        "yeni_deger, kural_id) SELECT ?, 'fact_satis', ?, ?, ?, ?, ? WHERE NOT EXISTS "
        "(SELECT 1 FROM etl_duzeltme WHERE tablo = 'fact_satis' AND kayit_kimligi = ? AND alan = ? "
        "AND eski_deger = ? AND yeni_deger = ?)",
        [run, key, field, str(old), str(new), rule, key, field, str(old), str(new)])


def _transaction(warehouse: Path, label: str, reason: str, action):
    if not reason.strip():
        raise ValueError("Gerekçe zorunlu")
    if not Path(warehouse).exists():
        raise FileNotFoundError(warehouse)
    con = open_warehouse(Path(warehouse))
    try:
        con.execute("BEGIN TRANSACTION")
        try:
            run = con.execute(
                "INSERT INTO etl_calistirma (girdi_klasoru, durum, bitis_zamani) VALUES "
                "(?, 'basarili', current_timestamp) RETURNING calistirma_key", [label]).fetchone()[0]
            result = action(con, run)
            con.execute("INSERT INTO etl_uyari (calistirma_key, seviye, kural_id, aciklama) "
                        "VALUES (?, 'inceleme', ?, ?)", [run, label, reason.strip()])
            verify(con)
            con.execute("COMMIT")
            return result
        except BaseException:
            con.execute("ROLLBACK")
            raise
    finally:
        con.close()


def correct_rate(warehouse: Path, month: str, rate: Decimal, reason: str,
                 apply: bool = False) -> dict:
    """``month`` (YYYY-MM) ayındaki USD satışlarını doğrulanmış kurla yeniden hesaplar.

    ``apply`` verilmezse yalnız etkisini döndürür. İade, bağlı olduğu satırın ayına göre değil
    kendi işlem ayının kuruyla tutulur.
    """
    datetime.strptime(month, "%Y-%m")
    rate = Decimal(str(rate)).quantize(Decimal("0.0001"), ROUND_HALF_UP)
    if rate <= 0:
        raise ValueError("Kur pozitif olmalı")

    def plan(con):
        rows = con.execute(
            "SELECT satis_key, icerik_ozeti, islem_tipi, adet, birim_fiyat, indirim_orani, kur, "
            "birim_fiyat_tl, net_tutar_tl FROM fact_satis WHERE para_birimi = 'USD' "
            "AND strftime(islem_zamani, '%Y-%m') = ? AND kur <> ? ORDER BY satis_key",
            [month, rate]).fetchall()
        changes = []
        for key, identity, kind, quantity, price, discount, old_rate, old_tl, old_net in rows:
            price_tl = price * rate
            changes.append((key, identity, (old_rate, old_tl, old_net),
                            (rate, price_tl, _net(kind, quantity, price_tl, discount))))
        return changes

    def summary(changes, applied: bool) -> dict:
        return {"donem": month, "yeni_kur": rate, "satir": len(changes), "uygulandi": applied,
                "eski_net": sum((c[2][2] for c in changes), Decimal(0)),
                "yeni_net": sum((c[3][2] for c in changes), Decimal(0))}

    if not apply:
        con = open_warehouse(Path(warehouse))
        try:
            return summary(plan(con), False)
        finally:
            con.close()

    def action(con, run):
        changes = plan(con)
        for key, identity, old, new in changes:
            con.execute("UPDATE fact_satis SET kur = ?, birim_fiyat_tl = ?, net_tutar_tl = ? "
                        "WHERE satis_key = ?", [*new, key])
            for column, before, after in zip(FACT_COLUMNS, old, new):
                if before != after:
                    _log(con, run, identity, column, before, after, "K15")
        con.execute("UPDATE ref_kur SET usd_try = ?, kaynak_dosya = 'kur_duzeltme', "
                    "guncellenme_zamani = current_timestamp WHERE donem = ?", [rate, month])
        return summary(changes, True)

    return _transaction(warehouse, "K15", reason, action)


def decide_conflict(warehouse: Path, conflict: int, approve: bool, reason: str) -> list[str]:
    """Bekleyen çakışmayı reddeder ya da doğrulanmış yeni kaydı mevcut fact satırına uygular.

    Döndürdüğü liste güncellenen alanlardır. Fact satırı eklenmez.
    """
    def action(con, run):
        row = con.execute("SELECT satis_key, yeni_kayit, farkli_alanlar, yeni_icerik_ozeti "
                          "FROM etl_cakisma WHERE cakisma_key = ? AND durum = 'bekliyor'",
                          [conflict]).fetchone()
        if row is None:
            raise ValueError(f"Bekleyen çakışma yok: {conflict}")
        key, new, fields, identity = row[0], json.loads(row[1]), row[2].split(","), row[3]
        changed = []
        if approve:
            unknown = set(fields) - EDITABLE
            if unknown:
                raise ValueError(f"Bu alanlar güncellenemez: {sorted(unknown)}")
            changed = _apply(con, run, key, new, set(fields), identity)
            _check_linked_returns(con, key)
        con.execute("UPDATE etl_cakisma SET durum = ?, karar_zamani = current_timestamp, "
                    "gerekce = gerekce || ' | Karar: ' || ? WHERE cakisma_key = ?",
                    ["uygulandi" if approve else "reddedildi", reason.strip(), conflict])
        return changed

    return _transaction(warehouse, "K12", reason, action)


def _check_linked_returns(con, key: int) -> None:
    """Düzeltilen satır satış da iade de olsa satışın tüm iadeleri E1, E2, E7-E10 için denetlenir.

    İhlalde hata yükselir; transaction geri alınır.
    """
    sale_key = con.execute("SELECT coalesce(orijinal_satis_key, satis_key) FROM fact_satis "
                           "WHERE satis_key = ?", [key]).fetchone()[0]
    cursor = con.execute(
        "SELECT islem_tipi, urun_key, adet, birim_fiyat, indirim_orani, para_birimi, islem_zamani, "
        "saat_biliniyor, crm_musteri_no FROM fact_satis WHERE satis_key = ? OR orijinal_satis_key = ? "
        "ORDER BY islem_zamani, satis_key", [sale_key, sale_key])
    rows = []
    for kind, product, quantity, price, discount, currency, moment, timed, customer in cursor.fetchall():
        # Kaynak biçimi saklanmadığından saniyesi sıfır olan zaman dakika hassasiyetindedir.
        form = "iso" if not timed else "noktali_saatli" if moment.second == 0 else "iso_saatli"
        rows.append({"islem_tipi": kind, "urun_kodu": product, "_adet": quantity,
                     "_fiyat": float(price), "_indirim": float(discount), "para_birimi": currency,
                     "_zaman": pd.Timestamp(moment), "_bicim": form,
                     "_musteri": "ANONIM" if customer is None else str(customer)})
    people = {str(number): person for number, person in con.execute(
        "SELECT musteri_no, musteri_key FROM musteri_esleme").fetchall()}
    sale = next(r for r in rows if r["islem_tipi"] == "SATIS")
    violation = return_violation(sale, [r for r in rows if r["islem_tipi"] == "IADE"], people)
    if violation:
        raise ValueError(f"Düzeltme bağlı iadeyle çelişiyor ({violation[0]}): {violation[1]}")


def close_rejected(warehouse: Path, record: int, reason: str) -> None:
    """Düzeltildiği elle doğrulanan ret/karantina kaydını kapatır; kayıt silinmez."""
    def action(con, run):
        updated = con.execute(
            "UPDATE etl_red SET cozum_durumu = 'kapatildi', cozum_zamani = current_timestamp "
            "WHERE red_key = ? AND cozum_durumu = 'bekliyor' RETURNING red_key", [record]).fetchall()
        if not updated:
            raise ValueError(f"Bekleyen ret kaydı yok: {record}")
        con.execute("INSERT INTO etl_duzeltme (calistirma_key, tablo, kayit_kimligi, alan, "
                    "eski_deger, yeni_deger, kural_id) VALUES (?, 'etl_red', ?, 'cozum_durumu', "
                    "'bekliyor', 'kapatildi', 'K20')", [run, str(record)])

    _transaction(warehouse, "K20", reason, action)


def _one(con, sql: str, value, message: str):
    row = con.execute(sql, [value]).fetchone()
    if row is None:
        raise ValueError(f"{message}: {value}")
    return row[0]


def _apply(con, run: int, key: int, new: dict, fields: set[str], identity: str) -> list[str]:
    columns = ["islem_tipi", "adet", "birim_fiyat", "para_birimi", "kur", "indirim_orani",
               "odeme_tipi", "islem_zamani", "saat_biliniyor", "tarih_key", "sube_key", "urun_key",
               "musteri_key", "crm_musteri_no", "birim_fiyat_ham", "birim_fiyat_tl",
               "net_tutar_tl", "icerik_ozeti"]
    old = dict(zip(columns, con.execute(
        f"SELECT {', '.join(columns)} FROM fact_satis WHERE satis_key = ?", [key]).fetchone()))
    row = dict(old)
    if "tarih" in fields:
        text = new["tarih"]
        row["saat_biliniyor"] = len(text) > 10
        row["islem_zamani"] = datetime.fromisoformat(text)
        row["tarih_key"] = _one(con, "SELECT tarih_key FROM dim_tarih WHERE tarih = ?",
                                row["islem_zamani"].date(), "Takvimde yok")
    if "sube_kodu" in fields:
        row["sube_key"] = _one(con, "SELECT sube_key FROM dim_sube WHERE sube_kodu = ?",
                               new["sube_kodu"], "Tanımsız şube")
    if "urun_kodu" in fields:
        row["urun_key"] = _one(con, "SELECT urun_key FROM dim_urun WHERE urun_kodu = ?",
                               new["urun_kodu"], "Tanımsız ürün")
    if "musteri_id" in fields:
        if new["musteri_id"] == "ANONIM":
            row["crm_musteri_no"], row["musteri_key"] = None, -1
        else:
            row["crm_musteri_no"] = int(new["musteri_id"])
            found = con.execute("SELECT musteri_key FROM musteri_esleme WHERE musteri_no = ?",
                                [row["crm_musteri_no"]]).fetchone()
            row["musteri_key"] = found[0] if found else -2
    if "adet" in fields:
        row["adet"] = int(new["adet"])
    if "birim_fiyat" in fields:
        row["birim_fiyat_ham"] = row["birim_fiyat"] = Decimal(new["birim_fiyat"])
    if "indirim_orani" in fields:
        row["indirim_orani"] = Decimal(new["indirim_orani"])
    for name in ("odeme_tipi", "para_birimi"):
        if name in fields:
            row[name] = new[name]
    month = f"{row['islem_zamani']:%Y-%m}"
    if row["para_birimi"] == "TRY":
        row["kur"] = Decimal(1)
    elif "para_birimi" in fields or month != f"{old['islem_zamani']:%Y-%m}":
        row["kur"] = _one(con, "SELECT usd_try FROM ref_kur WHERE donem = ?", month, "Kur yok")
    row["birim_fiyat_tl"] = row["birim_fiyat"] * row["kur"]
    row["net_tutar_tl"] = _net(row["islem_tipi"], row["adet"], row["birim_fiyat_tl"],
                               row["indirim_orani"])
    row["icerik_ozeti"] = identity
    changed = [c for c in columns if c != "islem_tipi" and row[c] != old[c]]
    if changed:
        con.execute(f"UPDATE fact_satis SET {', '.join(f'{c} = ?' for c in changed)} "
                    "WHERE satis_key = ?", [*(row[c] for c in changed), key])
    for name in changed:
        if name != "icerik_ozeti":
            _log(con, run, identity, name, old[name], row[name], "K12")
    return changed
