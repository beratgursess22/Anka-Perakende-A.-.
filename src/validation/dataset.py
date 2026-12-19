"""Keşif ve kalite kontrolleri için kaynakları bir araya getirir (ambara yazmaz)."""
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.extract.discovery import discover_files
from src.extract.readers import read_csv, read_customers, read_sheet
from src.transform.entity_resolution import build_customer_map
from src.transform.identity import KEY as SALES_KEY, RAW_COLUMNS, customer_key, mark_repeats
from src.transform.normalize import (match_key, normalize_branch, normalize_email,
                                     normalize_phone, parse_date)
from src.transform.price_correction import correct_prices
from src.validation.field_rules import field_errors
from src.validation.quarantine import CONFLICT, QUARANTINED, REJECTED, classify, load_rules


@dataclass
class Dataset:
    """Ham tablolar ve karşılaştırma için eklenen yardımcı sütunlar."""

    files: dict[str, list[Path]]
    sales: pd.DataFrame
    customers: pd.DataFrame
    products: pd.DataFrame
    branches: pd.DataFrame
    holidays: pd.DataFrame
    rates: pd.DataFrame


def _concat(frames: list[pd.DataFrame | None]) -> pd.DataFrame:
    present = [f for f in frames if f is not None]
    return pd.concat(present, ignore_index=True) if present else pd.DataFrame()


# Referans kaynakları: (anahtar sütunlar, dosya yoksa kullanılacak boş tablonun sütunları)
REFERENCES = {
    "urunler": (["urun_kodu"], ["urun_kodu"]),
    "subeler": (["sube_kodu"], ["sube_kodu", "sube_adi"]),
    "musteriler": (["musteri_no"], []),
    "doviz_kurlari": (["donem"], ["donem", "usd_try_ortalama"]),
    "resmi_tatiller": (["tarih", "tatil_adi"], ["tarih", "tatil_adi", "tur"]),
}
INT_MAX = 2_147_483_647
REQUIRED = ["satislar", "musteriler", "urunler"]


def _with_known(name: str, new: pd.DataFrame, known: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Ambarda bilinen referanslara yenilerini ekler; aynı anahtarda yeni gelen geçerlidir."""
    keys, columns = REFERENCES[name]
    old = known.get(name)
    if old is None or old.empty:
        return new if len(new.columns) else pd.DataFrame(columns=columns)
    if new.empty:
        return old.reset_index(drop=True)
    stale = old.set_index(keys).index.isin(new.set_index(keys).index)
    return pd.concat([old[~stale], new], ignore_index=True)


def load_dataset(input_dir: Path, rules_path: Path | None = None,
                 known: dict[str, pd.DataFrame] | None = None,
                 pending: pd.DataFrame | None = None) -> Dataset:
    """Tüm dosyaları keşfeder, önce referansları, sonra satışları işler (karar K11).

    ``known``: ambarda zaten bulunan referans tabloları (anahtarlar ``REFERENCES``).
    ``pending``: daha önce eksik referans yüzünden reddedilen satırlar (``pending_rows``);
    yeni referanslarla yeniden değerlendirilir.
    """
    known = known or {}
    files = discover_files(input_dir)
    supplied = set(known) | ({"satislar"} if pending is not None else set())
    missing = [name for name in REQUIRED if not files[name] and name not in supplied]
    if missing:
        raise FileNotFoundError(f"Eksik kaynak(lar): {', '.join(missing)}")

    products = _with_known("urunler", _concat(
        [read_sheet(p, "Urunler", "urun_kodu") for p in files["urunler"]]), known)
    branches = _with_known("subeler", _concat(
        [read_sheet(p, "Subeler", "sube_kodu") for p in files["urunler"]]), known)
    rates = _with_known("doviz_kurlari", _concat(
        [read_csv(p) for p in files["doviz_kurlari"]]), known)
    rates = rates[finite(rates["usd_try_ortalama"]).between(0.0001, 100_000)]
    holidays = _with_known("resmi_tatiller", _concat(
        [read_csv(p) for p in files["resmi_tatiller"]]), known)
    customers = _with_known("musteriler", pd.json_normalize(
        [r for p in files["musteriler"] for r in read_customers(p)]), known)
    customers = _enrich_customers(customers)

    # Kaynak satır numarası: başlık 1. satır, ilk veri 2. satır.
    # Sıra önceliktir (K12): ambar geçmişi, yeni dosyalar, en son referans bekleyen satırlar.
    waiting = None
    if pending is not None and "_ham_ozet" in pending:
        held = pending["_ham_ozet"].notna()
        pending, waiting = pending[~held], pending[held]
    sales = _concat([pending] + [read_csv(p).assign(_kaynak_dosya=p.name,
                                                    _kaynak_satir=lambda f: f.index + 2)
                                 for p in files["satislar"]] + [waiting])
    # Normalizasyondan önceki ham değerler; denetim kayıtları bunları kullanır.
    sales["_ham"] = list(sales.reindex(columns=RAW_COLUMNS).itertuples(index=False, name=None))
    for column in ("siparis_no", "urun_kodu", "islem_tipi"):
        sales[column] = sales[column].str.strip()
    sales["_musteri"] = sales["musteri_id"].map(customer_key)
    sales["_gecmis"] = sales["_gecmis"].eq(True) if "_gecmis" in sales else False
    number = pd.to_numeric(sales["satir_no"], errors="coerce")
    whole = number.between(1, INT_MAX) & (number % 1 == 0)
    sales.loc[whole, "satir_no"] = number[whole].astype("int64").astype(str)  # "01" -> "1"
    sales = _enrich_sales(sales, branches)
    sales["_urun_tanimli"] = sales["urun_kodu"].isin(products["urun_kodu"])
    sales["_sube_tanimli"] = sales["_sube"].isin(branches["sube_kodu"])
    month = sales["_zaman"].dt.strftime("%Y-%m")
    sales["_kur_var"] = (sales["para_birimi"] == "TRY") | (
        (sales["para_birimi"] == "USD") & month.isin(rates["donem"]))
    errors = field_errors(sales)
    sales["_hata_kural"], sales["_hata"] = errors["kural"], errors["gerekce"]
    people = dict(zip(customers["_no"].astype(str), customers["_kisi"]))
    types = dict(zip(customers["_no"].astype(str), customers["_segment"]))
    status = _resolve(sales, types, load_rules(rules_path), people)
    sales = sales.join(status.add_prefix("_"))

    return Dataset(files=files, sales=sales, customers=customers, products=products,
                   branches=branches, holidays=holidays, rates=rates)


def pending_rows(sales: pd.DataFrame) -> pd.DataFrame:
    """Reddedilen satırların ham hâli; referans gelince ``load_dataset(pending=...)`` ile işlenir."""
    columns = [c for c in sales.columns if not c.startswith("_")]
    held = sales[sales["_durum"] == REJECTED]
    return held[columns + ["_kaynak_dosya", "_kaynak_satir"]].copy()


def finite(values: pd.Series) -> pd.Series:
    """Sayıya çevirir; sayı olmayan, NaN ve sonsuz değerler boş kalır."""
    number = pd.to_numeric(values, errors="coerce").astype(float)
    return number.where(number.abs() < float("inf"))


def _enrich_sales(sales: pd.DataFrame, branches: pd.DataFrame) -> pd.DataFrame:
    """Ham sütunlar korunur; yardımcı sütunlar ``_`` ile başlar."""
    out = sales.copy()
    parsed = out["tarih"].map(parse_date)
    out["_zaman"] = pd.to_datetime([p[0] if p else None for p in parsed])
    out["_bicim"] = [p[1] if p else "taninmadi" for p in parsed]
    out["_gun"] = out["_zaman"].dt.normalize()
    names = dict(zip(branches["sube_adi"], branches["sube_kodu"]))
    out["_sube"] = out["sube_kodu"].map(lambda v: normalize_branch(v, names))
    out["_adet"] = finite(out["adet"])
    out["_fiyat"] = finite(out["birim_fiyat"])
    out["_indirim"] = finite(out["indirim_orani"])
    # Aynı ürün ve aydaki medyan fiyat: aykırı fiyat tespitinin referansı.
    month = out["_zaman"].dt.to_period("M")
    out["_fiyat_orani"] = out["_fiyat"] / out.groupby([out["urun_kodu"], month])["_fiyat"].transform("median")
    sign = out["islem_tipi"].map({"SATIS": 1, "IADE": -1})
    out["_net"] = sign * out["_adet"] * out["_fiyat"] * (1 - out["_indirim"])
    return out


def _resolve(sales: pd.DataFrame, types: dict, rules: dict, people: dict) -> pd.DataFrame:
    """Reddedilen ya da karantinadaki bir satır, sonraki düzeltilmiş kaydı "çakışma" diye
    engelleyemez: engelleyen satır kimlik karşılaştırmasından çıkarılıp yeniden sınıflandırılır.
    Ambardaki kayıtlar her zaman yerinde kalır (K12).
    """
    excluded = pd.Series(False, index=sales.index)
    while True:
        _mark_identity(sales, excluded)
        _correct(sales)
        status = classify(sales, types, rules, people)
        failed = status["durum"].isin([REJECTED, QUARANTINED]) & ~sales["_gecmis"] & ~excluded
        blocking = set(sales.loc[status["durum"] == CONFLICT, "_eslesen"])
        blockers = failed & sales.index.isin(list(blocking))
        if not blockers.any():
            return status
        excluded |= blockers


def _mark_identity(sales: pd.DataFrame, excluded: pd.Series) -> None:
    """Tekrar/çakışma yalnız geçerli satırlar arasında aranır; geçersiz satır "ilk kayıt" olamaz."""
    raw = [c for c in sales.columns if not c.startswith("_")]
    valid = (sales["_hata_kural"] == "") & ~excluded
    repeats = mark_repeats(sales[valid])
    sales["_tekrar"] = False
    sales.loc[repeats.index, "_tekrar"] = repeats["tekrar"]
    sales.loc[~valid, "_tekrar"] = sales.loc[~valid, raw].duplicated()
    sales["_cakisma"], sales["_eslesen"] = "", None
    sales.loc[repeats.index, "_cakisma"] = repeats["cakisma"]
    sales.loc[repeats.index, "_eslesen"] = repeats["eslesen"]


def _correct(out: pd.DataFrame) -> None:
    """Ham fiyat (_fiyat, _net) korunur; düzeltme ayrı sütunlardadır."""
    prices = correct_prices(out[~out["_tekrar"] & (out["_cakisma"] == "") & (out["_hata_kural"] == "")])
    sign = out["islem_tipi"].map({"SATIS": 1, "IADE": -1})
    out["_fiyat_duzeltilmis"] = prices["birim_fiyat_duzeltilmis"].reindex(out.index).fillna(out["_fiyat"])
    out["_fiyat_durumu"] = prices["fiyat_durumu"].reindex(out.index).fillna("tekrar")
    out["_duzeltme_gerekcesi"] = prices["duzeltme_gerekcesi"].reindex(out.index).fillna("")
    out["_referans_satir"] = prices["referans_satir"].reindex(out.index).fillna(0).astype(int)
    out["_net_duzeltilmis"] = sign * out["_adet"] * out["_fiyat_duzeltilmis"] * (1 - out["_indirim"])


def _enrich_customers(customers: pd.DataFrame) -> pd.DataFrame:
    number = finite(customers["musteri_no"].astype(str).str.extract(r"(\d+)$", expand=False))
    valid = number.between(1, INT_MAX)
    out = customers[valid].copy()
    out.attrs["gecersiz"] = [str(v) for v in customers.loc[~valid, "musteri_no"]]
    out["_no"] = number[valid].astype(int)
    out["_eposta"] = out["iletisim.eposta"].map(normalize_email)
    out["_telefon"] = out["iletisim.telefon"].fillna("").map(normalize_phone)
    out["_ad"] = out["ad_soyad"].map(match_key)
    out["_sehir"] = out["adres.sehir"].map(match_key)
    out["_segment"] = out["segment"].map(match_key)
    out["_kisi"] = build_customer_map(out)["kisi_no"]
    return out
