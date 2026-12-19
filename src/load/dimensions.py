"""Referans tabloları ve boyutlar. Yalnız girdi dosyalarında gelen değerler yazılır."""
from pathlib import Path

import duckdb
import pandas as pd

from src.extract.readers import read_csv, read_sheet
from src.transform import cleaning
from src.transform.entity_resolution import build_customer_map
from src.validation.dataset import Dataset, finite


def upsert(con, table: str, frame: pd.DataFrame, keys: list[str], casts: dict[str, str],
           stamp: bool = False) -> None:
    """Yeni anahtarları ekler, değişen satırların anahtar olmayan sütunlarını günceller."""
    if frame.empty:
        return
    con.register("stg", frame[list(casts)])
    select = ", ".join(f"CAST({c} AS {t}) AS {c}" for c, t in casts.items())
    match = " AND ".join(f"{table}.{k} = s.{k}" for k in keys)
    values = [c for c in casts if c not in keys]
    if values:
        sets = ", ".join(f"{c} = s.{c}" for c in values)
        if stamp:
            sets += ", guncellenme_zamani = current_timestamp"
        differs = " OR ".join(f"{table}.{c} IS DISTINCT FROM s.{c}" for c in values)
        con.execute(f"UPDATE {table} SET {sets} FROM (SELECT {select} FROM stg) s "
                    f"WHERE {match} AND ({differs})")
    con.execute(f"INSERT INTO {table} ({', '.join(casts)}) SELECT * FROM (SELECT {select} FROM stg) s "
                f"WHERE NOT EXISTS (SELECT 1 FROM {table} WHERE {match})")
    con.unregister("stg")


def _sheets(paths: list[Path], sheet: str, key: str) -> pd.DataFrame:
    frames = [f for f in (read_sheet(p, sheet, key) for p in paths) if f is not None]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def load_products_and_branches(con, files: dict[str, list[Path]], reference: dict) -> list[str]:
    """Döndürdüğü liste tanınmayan kategori uyarılarıdır."""
    warnings = []
    products = _sheets(files["urunler"], "Urunler", "urun_kodu")
    if not products.empty:
        for column in ("baz_fiyat_tl", "baz_maliyet_tl"):
            number = finite(products[column])
            number = number.where(number.between(0, 1e12))
            bad = products[column].notna() & (products[column].astype(str).str.strip() != "") & number.isna()
            warnings += [f"Geçersiz {column} boş bırakıldı: {code} '{value}'"
                         for code, value in zip(products.loc[bad, "urun_kodu"], products.loc[bad, column])]
            products[column] = number
        clean = cleaning.clean_products(products, reference)
        warnings += [f"Tanınmayan kategori: {r.urun_kodu} '{r.kategori}'"
                    for r in clean[clean["taninmayan"] != ""].itertuples()]
        upsert(con, "dim_urun", clean, ["urun_kodu"], {
            "urun_kodu": "VARCHAR", "urun_adi": "VARCHAR", "kategori": "VARCHAR",
            "kategori_ham": "VARCHAR", "alt_kategori": "VARCHAR", "marka": "VARCHAR",
            "baz_fiyat_tl": "DECIMAL(18,2)", "baz_maliyet_tl": "DECIMAL(18,2)",
            "lansman_tarihi": "DATE", "durum": "VARCHAR"}, stamp=True)
    branches = _sheets(files["urunler"], "Subeler", "sube_kodu")
    if not branches.empty:
        clean = cleaning.clean_branches(branches, "1900-01-01")
        upsert(con, "dim_sube", clean, ["sube_kodu"], {
            "sube_kodu": "VARCHAR", "sube_adi": "VARCHAR", "sehir": "VARCHAR",
            "ilce": "VARCHAR", "bolge": "VARCHAR", "acilis_tarihi": "DATE"}, stamp=True)
    return warnings


def load_rates(con, files: dict[str, list[Path]]) -> list[str]:
    """Kur güncellenir; yüklenmiş satışların ``kur`` değeri değişmez (K15)."""
    frames = [read_csv(p).assign(kaynak_dosya=p.name) for p in files["doviz_kurlari"]]
    if not frames:
        return []
    everything = pd.concat(frames, ignore_index=True)
    value = finite(everything["usd_try_ortalama"])
    valid = value.between(0.0001, 100_000) & everything["donem"].str.fullmatch(r"\d{4}-\d{2}")
    warnings = [f"Geçersiz kur satırı atlandı: {r.kaynak_dosya} {r.donem} '{r.usd_try_ortalama}'"
                for r in everything[~valid].itertuples()]
    if not valid.any():
        return warnings
    rates = cleaning.clean_rates(everything[valid])
    rates = rates.rename(columns={"usd_try_ortalama": "usd_try"})
    con.register("stg", rates)
    changed = con.execute("""
        SELECT r.donem, r.usd_try, CAST(s.usd_try AS DECIMAL(10,4)) FROM stg s JOIN ref_kur r USING (donem)
        WHERE r.usd_try <> CAST(s.usd_try AS DECIMAL(10,4))
          AND EXISTS (SELECT 1 FROM fact_satis f WHERE f.para_birimi = 'USD'
                      AND strftime(f.islem_zamani, '%Y-%m') = r.donem)""").fetchall()
    con.unregister("stg")
    upsert(con, "ref_kur", rates, ["donem"], {
        "donem": "VARCHAR", "usd_try": "DECIMAL(10,4)", "kaynak_dosya": "VARCHAR"}, stamp=True)
    return warnings + [f"Kur güncellendi ({month}: {old} -> {new}); yüklenmiş USD satışlar değiştirilmedi"
                       for month, old, new in changed]


def load_calendar(con, files: dict[str, list[Path]], data: Dataset) -> None:
    """Tatilleri birleştirir ve satış/tatil yıllarını kapsayan kesintisiz takvim kurar."""
    frames = [read_csv(p).assign(kaynak_dosya=p.name) for p in files["resmi_tatiller"]]
    if frames:
        holidays = pd.concat(frames, ignore_index=True)
        holidays["tarih"] = holidays["tarih"].map(cleaning.iso_date)
        holidays["tatil_adi"] = holidays["tatil_adi"].str.strip()
        holidays = holidays[(holidays["tarih"] != "") & (holidays["tatil_adi"] != "")]
        holidays = holidays.drop_duplicates(["tarih", "tatil_adi"], keep="last")
        upsert(con, "ref_tatil", holidays, ["tarih", "tatil_adi"], {
            "tarih": "DATE", "tatil_adi": "VARCHAR", "tur": "VARCHAR", "kaynak_dosya": "VARCHAR"})

    years = [d.year for d in data.sales["_gun"].dropna()]
    low, high = con.execute("SELECT min(year(x)), max(year(x)) FROM (SELECT tarih x FROM ref_tatil "
                            "UNION ALL SELECT tarih FROM dim_tarih)").fetchone()
    years += [y for y in (low, high) if y is not None]
    if not years:
        return
    columns = ("tarih_key, tarih, yil, ceyrek, ay, ay_baslangic, ay_adi, gun, haftanin_gunu, "
               "hafta_sonu")
    con.execute(f"INSERT INTO dim_tarih ({columns}) SELECT * FROM takvim(?, ?) t "
                "WHERE NOT EXISTS (SELECT 1 FROM dim_tarih d WHERE d.tarih_key = t.tarih_key)",
                [f"{min(years)}-01-01", f"{max(years)}-12-31"])
    con.execute("""
        UPDATE dim_tarih SET resmi_tatil = TRUE, tatil_adi = v.tatil_adi,
               tatil_turu = v.tatil_turu, tatil_sayisi = v.tatil_sayisi
        FROM v_tatil_gunluk v
        WHERE dim_tarih.tarih = v.tarih AND (dim_tarih.tatil_adi IS DISTINCT FROM v.tatil_adi
              OR dim_tarih.tatil_turu IS DISTINCT FROM v.tatil_turu)""")


ATTRIBUTES = ["ad_soyad", "segment", "sehir", "ulke", "eposta", "telefon", "kayit_tarihi",
              "dogum_yili", "cinsiyet"]


def _person(members: pd.DataFrame, person_no: int) -> dict:
    """Kişi niteliği: önce kişi numaralı kayıt, boşsa diğerleri; kayıt tarihi en erkeni."""
    ordered = members.assign(_first=members["musteri_no"] != person_no).sort_values(
        ["_first", "musteri_no"])
    values = {}
    for column in ATTRIBUTES:
        filled = [v for v in ordered[column] if pd.notna(v) and v != ""]
        if column == "kayit_tarihi" and filled:
            filled = sorted(filled)
        values[column] = filled[0] if filled else None
    return values


def load_customers(con: duckdb.DuckDBPyConnection, data: Dataset, reference: dict) -> list[str]:
    """CRM kayıtlarını kişilere bağlar. Verilmiş kişi anahtarı hiçbir zaman değişmez."""
    invalid = [f"Numarası geçersiz CRM kaydı atlandı: '{v}'" for v in data.customers.attrs.get("gecersiz", [])]
    if data.customers.empty:
        return invalid
    records = cleaning.clean_customers(data.customers, reference)
    proposed = build_customer_map(data.customers.drop_duplicates("_no", keep="last"))
    existing = dict(con.execute("SELECT musteri_no, musteri_key FROM musteri_esleme").fetchall())
    keys, warnings = dict(existing), invalid
    status = dict(zip(proposed["musteri_no"], proposed["eslesme_durumu"]))

    def next_key() -> int:
        return con.execute("SELECT nextval('seq_musteri')").fetchone()[0]

    for _, cluster in proposed.groupby("kisi_no", sort=True):
        numbers = sorted(cluster["musteri_no"])
        new = [n for n in numbers if n not in existing]
        if not new:
            continue
        found = {existing[n] for n in numbers if n in existing}
        if len(found) > 1:  # iki mevcut kişiyi birleştirmez
            for n in new:
                keys[n], status[n] = next_key(), "inceleme"
                warnings.append(f"Kayıt {n} birden fazla mevcut kişiyle eşleşiyor; incelemede")
        else:
            key = found.pop() if found else next_key()
            keys.update({n: key for n in new})

    records = records.assign(musteri_key=records["musteri_no"].map(keys))
    person_no = dict(con.execute("SELECT musteri_key, kisi_no FROM dim_musteri "
                                 "WHERE kisi_no IS NOT NULL").fetchall())
    people = []
    for key, members in records.groupby("musteri_key", sort=True):
        number = person_no.get(key, int(members["musteri_no"].min()))
        people.append({"musteri_key": key, "kisi_no": number, "uye_turu": "KAYITLI",
                       **_person(members, number)})
    _update_people(con, people)

    links = proposed.set_index("musteri_no")
    mapping = records.assign(
        eslesme_durumu=records["musteri_no"].map(status),
        eslesme_kurali=records["musteri_no"].map(links["eslesme_kurali"]),
        celiski_alanlari=records["musteri_no"].map(links["celiski_alanlari"]))
    casts = {"musteri_no": "INTEGER", "musteri_key": "INTEGER", "eslesme_durumu": "VARCHAR",
             "eslesme_kurali": "VARCHAR", "celiski_alanlari": "VARCHAR", "ad_soyad_ham": "VARCHAR",
             "segment_ham": "VARCHAR", "sehir_ham": "VARCHAR", "ulke": "VARCHAR",
             "eposta_ham": "VARCHAR", "telefon_ham": "VARCHAR", "kayit_tarihi_ham": "VARCHAR",
             "dogum_yili": "INTEGER", "cinsiyet": "VARCHAR"}
    old = mapping["musteri_no"].isin(existing)
    upsert(con, "musteri_esleme", mapping[~old], ["musteri_no"], casts)
    # Var olan kayıtta kişi anahtarı güncellenmez (FK sütunu UPDATE listesine girmez).
    upsert(con, "musteri_esleme", mapping[old], ["musteri_no"],
           {c: t for c, t in casts.items() if c != "musteri_key"}, stamp=True)
    return warnings


def _update_people(con, people: list[dict]) -> None:
    """Yeni kişiler eklenir; var olanların kisi_no değeri sabit kalır."""
    frame = pd.DataFrame(people).astype(object)
    known = {r[0] for r in con.execute("SELECT musteri_key FROM dim_musteri").fetchall()}
    casts = {"musteri_key": "INTEGER", "kisi_no": "INTEGER", "uye_turu": "VARCHAR",
             "ad_soyad": "VARCHAR", "segment": "VARCHAR", "sehir": "VARCHAR", "ulke": "VARCHAR",
             "eposta": "VARCHAR", "telefon": "VARCHAR", "kayit_tarihi": "DATE",
             "dogum_yili": "INTEGER", "cinsiyet": "VARCHAR"}
    old = frame["musteri_key"].isin(known)
    upsert(con, "dim_musteri", frame[~old], ["musteri_key"], casts)
    upsert(con, "dim_musteri", frame[old], ["musteri_key"],
           {c: t for c, t in casts.items() if c not in ("kisi_no", "uye_turu")}, stamp=True)
