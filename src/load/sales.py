"""Sınıflandırılmış satış satırlarını fact ve denetim tablolarına yazar."""
import json
from types import SimpleNamespace

import pandas as pd

from src.load.state import digest
from src.transform import cleaning
from src.transform.identity import DATE_ONLY, RAW_COLUMNS, same_time
from src.transform.normalize import parse_date
from src.validation.dataset import Dataset
from src.validation.quarantine import (ACCEPTED, CONFLICT, DUPLICATE, LINKED_RULE, NORMAL,
                                       QUARANTINED, REJECTED)

LOADED_BEFORE = "zaten_yuklu"


def _records(frame: pd.DataFrame):
    """Satırlar; ``itertuples`` alt çizgiyle başlayan sütun adlarını değiştirdiği için kullanılmaz."""
    for index, values in zip(frame.index, frame.to_dict("records")):
        yield SimpleNamespace(Index=index, **values)


def _normalised(row) -> dict[str, str]:
    """Yazımdan bağımsız içerik: çakışma karşılaştırması ve içerik özeti için."""
    moment = "" if pd.isna(row._zaman) else (
        f"{row._zaman:%Y-%m-%d}" if row._bicim in DATE_ONLY else f"{row._zaman:%Y-%m-%d %H:%M:%S}")
    money = lambda v, places: "" if pd.isna(v) else f"{v:.{places}f}"
    return {"tarih": moment, "sube_kodu": str(row._sube), "musteri_id": row._musteri,
            "urun_kodu": row.urun_kodu, "adet": money(row._adet, 0),
            "birim_fiyat": money(row._fiyat, 2), "indirim_orani": money(row._indirim, 4),
            "odeme_tipi": row.odeme_tipi, "para_birimi": row.para_birimi}


def fingerprints(sales: pd.DataFrame) -> pd.Series:
    return pd.Series(
        [digest([r.siparis_no, r.satir_no, r.islem_tipi, *_normalised(r).values()])
         for r in _records(sales)], index=sales.index, dtype=object)


def settle(con, data: Dataset) -> pd.DataFrame:
    """Ambar bilgisi gerektiren son durum kararları; yalnız yeni satırları döndürür."""
    sales = data.sales
    new = sales[~sales["_gecmis"]].copy()
    history = set(sales.index[sales["_gecmis"]])

    # Satışı daha önce karantinaya alınmış iade de karantinadır.
    held = {(o, l) for o, l in con.execute(
        "SELECT siparis_no, satir_no FROM etl_red WHERE durum = 'karantina' "
        "AND islem_tipi = 'SATIS' AND cozum_durumu = 'bekliyor'").fetchall()}
    linked = pd.Series([k in held for k in zip(new["siparis_no"], new["satir_no"])], index=new.index)
    linked &= (new["_durum"] == REJECTED) & (new["_kural_id"] == "E1")
    new.loc[linked, ["_durum", "_kural_id", "_gerekce"]] = [
        QUARANTINED, LINKED_RULE, "Bağlı satış satırı karantinada"]

    # Çakışma yalnız kabul edilmiş bir kayda karşı anlamlıdır.
    accepted = history | set(new.index[new["_durum"] == ACCEPTED])
    orphan = (new["_durum"] == CONFLICT) & ~new["_eslesen"].isin(accepted)
    new.loc[orphan, "_durum"] = REJECTED
    new.loc[orphan, "_gerekce"] = "Çakışan ilk kayıt da kabul edilmedi"

    repeated = new[(new["_durum"] == DUPLICATE) & new["_eslesen"].isin(history)]
    first = repeated[~repeated["_eslesen"].duplicated()].index
    new.loc[first, "_durum"] = LOADED_BEFORE
    new["_ozet"] = fingerprints(new)
    # Çakışma kararıyla değiştirilen kaydın eski hâli yeniden gelirse yeni çakışma sayılmaz (K12).
    replaced = {digest([r[0], r[1], r[2], *json.loads(r[3]).values()]) for r in con.execute(
        "SELECT f.siparis_no, f.satir_no, f.islem_tipi, c.orijinal_kayit FROM etl_cakisma c "
        "JOIN fact_satis f USING (satis_key) WHERE c.durum = 'uygulandi'").fetchall()}
    old = (new["_durum"] == CONFLICT) & new["_ozet"].isin(replaced)
    new.loc[old, "_durum"] = DUPLICATE

    # Daha önce reddedilmiş ham satır, düzeltilmişi yüklendikten sonra yeniden okunursa
    # yeni bir çakışma değil, yine aynı ret kaydıdır.
    recorded = {r[0]: r[1:] for r in con.execute(
        "SELECT icerik_ozeti, durum, kural_id, gerekce FROM etl_red").fetchall()}
    for index in new.index[(new["_durum"] == CONFLICT) & new["_ham_ozet"].isna()]:
        found = recorded.get(digest(new.at[index, "_ham"]))
        if found:
            new.loc[index, ["_durum", "_kural_id", "_gerekce"]] = list(found)
    return new


def insert_facts(con, data: Dataset, new: pd.DataFrame) -> pd.DataFrame:
    """Kabul edilen satırları yazar (önce satış, sonra iade) ve yazılanları döndürür."""
    kept = new[new["_durum"] == ACCEPTED]
    if kept.empty:
        return pd.DataFrame(columns=["icerik_ozeti", "net_tutar_tl", "duzeltmeler", "uyari_seviyesi"])
    mapping = con.execute("SELECT e.musteri_no, e.musteri_key, m.kisi_no FROM musteri_esleme e "
                          "JOIN dim_musteri m USING (musteri_key)").df()
    clean = cleaning.clean_sales(new, data.rates, mapping)
    clean.index = kept.index
    keys = dict(zip(mapping["musteri_no"], mapping["musteri_key"]))
    person = clean["musteri_no"].map(keys).astype("Int64").fillna(-2)
    clean["musteri_key"] = person.mask(clean["anonim"], -1)
    clean["islem_zamani"] = clean["tarih"] + " " + clean["saat"].replace("", "00:00")
    clean["saat_biliniyor"] = clean["saat"] != ""
    clean["icerik_ozeti"] = kept["_ozet"]
    clean["dosya_key"] = kept["_dosya_key"].astype(int)
    frame = clean.copy()
    for column in ["birim_fiyat_tl", "net_tutar_tl", "kur"]:
        frame[column] = frame[column].map(str)

    con.register("stg", frame)
    for kind in ("SATIS", "IADE"):
        original = ("o.satis_key" if kind == "IADE" else "NULL")
        join = ("JOIN fact_satis o ON o.satis_satiri = s.siparis_no || '|' || CAST(s.satir_no AS VARCHAR)"
                if kind == "IADE" else "")
        con.execute(f"""
            INSERT INTO fact_satis (siparis_no, satir_no, islem_tipi, satis_satiri, orijinal_satis_key,
                tarih_key, islem_zamani, saat_biliniyor, sube_key, urun_key, musteri_key,
                crm_musteri_no, adet, birim_fiyat_ham, birim_fiyat, para_birimi, kur, birim_fiyat_tl,
                indirim_orani, odeme_tipi, net_tutar_tl, uyari_seviyesi, inceleme_notu, icerik_ozeti,
                dosya_key, kaynak_satir)
            SELECT s.siparis_no, s.satir_no, s.islem_tipi,
                CASE WHEN s.islem_tipi = 'SATIS' THEN s.siparis_no || '|' || CAST(s.satir_no AS VARCHAR) END,
                {original}, CAST(strftime(CAST(s.tarih AS DATE), '%Y%m%d') AS INTEGER),
                CAST(s.islem_zamani AS TIMESTAMP), s.saat_biliniyor, b.sube_key, u.urun_key,
                s.musteri_key, s.musteri_no, s.adet, CAST(s.birim_fiyat_ham AS DECIMAL(18,2)),
                CAST(s.birim_fiyat AS DECIMAL(18,2)), s.para_birimi, CAST(s.kur AS DECIMAL(10,4)),
                CAST(s.birim_fiyat_tl AS DECIMAL(18,6)), CAST(s.indirim_orani AS DECIMAL(5,4)),
                s.odeme_tipi, CAST(s.net_tutar_tl AS DECIMAL(18,4)), s.uyari_seviyesi,
                s.inceleme_notu, s.icerik_ozeti, s.dosya_key, s.kaynak_satir
            FROM stg s JOIN dim_sube b USING (sube_kodu) JOIN dim_urun u USING (urun_kodu) {join}
            WHERE s.islem_tipi = '{kind}'
            ORDER BY s.kaynak_dosya, s.kaynak_satir""")
    con.unregister("stg")
    return clean


def _insert_missing(con, table: str, frame: pd.DataFrame, key: list[str]) -> None:
    if frame.empty:
        return
    frame = frame.drop_duplicates(key)
    con.register("stg", frame)
    match = " AND ".join(f"t.{k} IS NOT DISTINCT FROM s.{k}" for k in key)
    columns = ", ".join(frame.columns)
    con.execute(f"INSERT INTO {table} ({columns}) SELECT {columns} FROM stg s "
                f"WHERE NOT EXISTS (SELECT 1 FROM {table} t WHERE {match})")
    con.unregister("stg")


def store_rejected(con, run: int, new: pd.DataFrame) -> None:
    """Karantina ve ret satırlarını ham hâliyle saklar; bekleyenlerin sonucunu günceller."""
    original = pd.DataFrame(new["_ham"].tolist(), columns=RAW_COLUMNS, index=new.index)
    raw = pd.Series([digest(v) for v in new["_ham"]], index=new.index, dtype=object)
    waiting = new["_ham_ozet"].notna()
    out = new[new["_durum"].isin([REJECTED, QUARANTINED]) & ~waiting]
    frame = original.loc[out.index].astype(object).assign(
        durum=out["_durum"], kural_id=out["_kural_id"], gerekce=out["_gerekce"],
        icerik_ozeti=raw[out.index], dosya_key=out["_dosya_key"].astype(int),
        kaynak_satir=out["_kaynak_satir"].astype(int))
    _insert_missing(con, "etl_red", frame, ["icerik_ozeti"])

    # Kabul edilenler (yeni dosyadan ya da beklemeden) bekleyen kaydı kapatır.
    loaded = list(raw[new["_durum"].isin([ACCEPTED, LOADED_BEFORE])])
    closed = list(raw[waiting & new["_durum"].isin([DUPLICATE, CONFLICT, QUARANTINED])])
    for hashes, state in [(loaded, "yuklendi"), (closed, "kapatildi")]:
        if hashes:
            con.execute("UPDATE etl_red SET cozum_durumu = ?, cozum_zamani = current_timestamp "
                        "WHERE cozum_durumu = 'bekliyor' AND list_contains(?, icerik_ozeti)",
                        [state, hashes])
    _close_corrected(con, run, new[new["_durum"] == ACCEPTED])

    for row in _records(new[waiting & (new["_durum"] == REJECTED)]):
        con.execute("UPDATE etl_red SET kural_id = ?, gerekce = ? WHERE icerik_ozeti = ? "
                    "AND (kural_id <> ? OR gerekce <> ?)",
                    [row._kural_id, row._gerekce, row._ham_ozet, row._kural_id, row._gerekce])


def _close_corrected(con, run: int, accepted: pd.DataFrame) -> None:
    """Aynı kimlikte geçerli kayıt yüklenince bekleyen ret/karantina kaydı kapatılır (silinmez).

    Satışın kimliği sipariş ve satırdır. İadede zaman da aynı olmalıdır: farklı zamanlı iade
    ayrı bir kısmi iade olabilir, o kayıt açık kalır (``tools/duzelt.py ret`` ile kapatılır).
    """
    if accepted.empty:
        return
    loaded: dict[tuple, list[dict]] = {}
    for row in accepted.to_dict("records"):
        loaded.setdefault((row["siparis_no"], int(row["satir_no"]), row["islem_tipi"]), []).append(row)
    pending = con.execute("SELECT red_key, siparis_no, satir_no, islem_tipi, tarih FROM etl_red "
                          "WHERE cozum_durumu = 'bekliyor'").fetchall()
    for key, order, line, kind, text in pending:
        order, line, kind = (str(v or "").strip() for v in (order, line, kind))
        if not line.isdigit():
            continue
        candidates = loaded.get((order, int(line), kind), [])
        if kind == "IADE":
            parsed = parse_date(text)
            candidates = [c for c in candidates if parsed and same_time(
                {"_zaman": parsed[0], "_bicim": parsed[1]}, c)]
        if not candidates:
            continue
        con.execute("UPDATE etl_red SET cozum_durumu = 'kapatildi', "
                    "cozum_zamani = current_timestamp WHERE red_key = ?", [key])
        con.execute("INSERT INTO etl_duzeltme (calistirma_key, tablo, kayit_kimligi, alan, "
                    "eski_deger, yeni_deger, kural_id) VALUES (?, 'etl_red', ?, 'cozum_durumu', "
                    "'bekliyor', 'kapatildi', 'K20')", [run, str(key)])


def store_conflicts(con, data: Dataset, new: pd.DataFrame) -> None:
    """Kabul edilmiş kayda dokunmadan yeni kaydı ve farkları saklar (K12)."""
    # Bekleyen satırın yerini yeni kayıt aldıysa çakışma sayılmaz; bekleyen kayıt kapatılır.
    clashes = new[(new["_durum"] == CONFLICT) & new["_ham_ozet"].isna()]
    if clashes.empty:
        return
    rows = []
    for row in _records(clashes):
        original = next(_records(data.sales.loc[[row._eslesen]]))
        if original._gecmis:
            key, file_key, line = con.execute(
                "SELECT satis_key, dosya_key, kaynak_satir FROM fact_satis WHERE satis_key = ?",
                [int(original._kaynak_satir)]).fetchone()
        else:
            key, file_key, line = con.execute(
                "SELECT satis_key, dosya_key, kaynak_satir FROM fact_satis WHERE icerik_ozeti = ? "
                "AND siparis_no = ?", [new.at[row._eslesen, "_ozet"], row.siparis_no]).fetchone()
        before, after = _normalised(original), _normalised(row)
        rows.append({
            "satis_key": key, "orijinal_kayit": json.dumps(before, ensure_ascii=False),
            "yeni_kayit": json.dumps(after, ensure_ascii=False),
            "farkli_alanlar": ",".join(k for k in before if before[k] != after[k]),
            "orijinal_dosya_key": file_key, "orijinal_satir": line,
            "yeni_dosya_key": int(row._dosya_key), "yeni_satir": int(row._kaynak_satir),
            "yeni_icerik_ozeti": row._ozet, "gerekce": row._gerekce})
    _insert_missing(con, "etl_cakisma", pd.DataFrame(rows), ["yeni_icerik_ozeti"])


def store_reconciliation(con, run: int, files: dict[str, int], new: pd.DataFrame) -> None:
    """Satış dosyası başına okunan satırların tamamı bir sonuca bağlanır (CHECK ile)."""
    read = new[new["_ham_ozet"].isna()]
    for name, key in files.items():
        counts = read.loc[read["_kaynak_dosya"] == name, "_durum"].value_counts()
        values = [int(counts.get(s, 0)) for s in
                  (ACCEPTED, LOADED_BEFORE, DUPLICATE, CONFLICT, REJECTED, QUARANTINED)]
        con.execute("INSERT INTO etl_mutabakat VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [run, key, int((read["_kaynak_dosya"] == name).sum()), *values])


def store_changes(con, run: int, new: pd.DataFrame, clean: pd.DataFrame) -> None:
    """Yazılan satırların düzeltme kayıtları ve uyarıları."""
    rows = []
    for index, row in clean[clean["duzeltmeler"] != ""].iterrows():
        source = new.loc[index]
        pairs = {"tarih": (source["tarih"], row["tarih"], "DQ-02"),
                 "sube_kodu": (source["sube_kodu"], row["sube_kodu"], "DQ-03"),
                 "birim_fiyat": (source["birim_fiyat"], row["birim_fiyat"], "K2"),
                 "musteri_id": (source["musteri_id"], source["_musteri"], "K17"),
                 "satir_no": (dict(zip(RAW_COLUMNS, source["_ham"]))["satir_no"], row["satir_no"], "K17")}
        for field in row["duzeltmeler"].split(", "):
            old, value, rule = pairs[field]
            rows.append({"calistirma_key": run, "tablo": "fact_satis",
                         "kayit_kimligi": row["icerik_ozeti"], "alan": field, "eski_deger": old,
                         "yeni_deger": value, "kural_id": rule})
    _insert_missing(con, "etl_duzeltme", pd.DataFrame(rows),
                    ["tablo", "kayit_kimligi", "alan", "eski_deger", "yeni_deger"])

    flagged = clean[(clean["uyari_seviyesi"] != NORMAL) | (clean["musteri_key"] == -2)] \
        if len(clean) else clean
    warnings = []
    for row in flagged.itertuples():
        key = con.execute("SELECT max(satis_key) FROM fact_satis WHERE icerik_ozeti = ?",
                          [row.icerik_ozeti]).fetchone()[0]
        if row.uyari_seviyesi != NORMAL:
            rule = "IADE" if str(row.inceleme_notu).startswith("İade") else "K6"
            warnings.append((run, row.uyari_seviyesi, rule, row.inceleme_notu or "Uyarı", key))
        if row.musteri_key == -2:
            warnings.append((run, "inceleme", "E3",
                             f"CRM'de olmayan müşteri numarası: {row.musteri_no}", key))
    if warnings:
        con.executemany("INSERT INTO etl_uyari (calistirma_key, seviye, kural_id, aciklama, "
                        "satis_key) VALUES (?, ?, ?, ?, ?)", warnings)
