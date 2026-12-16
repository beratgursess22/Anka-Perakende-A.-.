"""Keşif ve kalite kontrolleri için kaynakları bir araya getirir (ambara yazmaz)."""
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from src.extract.discovery import discover_files
from src.extract.readers import read_csv, read_customers, read_sheet
from src.transform.entity_resolution import build_customer_map
from src.transform.normalize import (match_key, normalize_branch, normalize_email,
                                     normalize_phone, parse_date)
from src.transform.price_correction import correct_prices
from src.validation.quarantine import classify, load_rules

SALES_KEY = ["siparis_no", "satir_no", "islem_tipi"]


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


def load_dataset(input_dir: Path, rules_path: Path | None = None) -> Dataset:
    """Girdi klasöründeki tüm eşleşen dosyaları okur."""
    files = discover_files(input_dir)
    missing = [name for name, paths in files.items() if not paths]
    if missing:
        raise FileNotFoundError(f"Eksik kaynak(lar): {', '.join(missing)}")

    products = _concat([read_sheet(p, "Urunler", "urun_kodu") for p in files["urunler"]])
    branches = _concat([read_sheet(p, "Subeler", "sube_kodu") for p in files["urunler"]])
    # Kaynak satır numarası: başlık 1. satır, ilk veri 2. satır.
    sales = _concat([read_csv(p).assign(_kaynak_dosya=p.name,
                                        _kaynak_satir=lambda f: f.index + 2)
                     for p in files["satislar"]])
    customers = pd.json_normalize([r for p in files["musteriler"] for r in read_customers(p)])

    customers = _enrich_customers(customers)
    sales = _enrich_sales(sales, branches)
    sales["_urun_tanimli"] = sales["urun_kodu"].isin(products["urun_kodu"])
    types = dict(zip(customers["_no"].astype(str), customers["_segment"]))
    status = classify(sales, types, load_rules(rules_path))
    sales = sales.join(status.add_prefix("_"))

    return Dataset(
        files=files,
        sales=sales,
        customers=customers,
        products=products,
        branches=branches,
        holidays=_concat([read_csv(p) for p in files["resmi_tatiller"]]),
        rates=_concat([read_csv(p) for p in files["doviz_kurlari"]]),
    )


def _enrich_sales(sales: pd.DataFrame, branches: pd.DataFrame) -> pd.DataFrame:
    """Ham sütunlar korunur; yardımcı sütunlar ``_`` ile başlar."""
    raw_columns = [c for c in sales.columns if not c.startswith("_")]
    out = sales.copy()
    parsed = out["tarih"].map(parse_date)
    out["_zaman"] = pd.to_datetime([p[0] if p else None for p in parsed])
    out["_bicim"] = [p[1] if p else "taninmadi" for p in parsed]
    out["_gun"] = out["_zaman"].dt.normalize()
    names = dict(zip(branches["sube_adi"], branches["sube_kodu"]))
    out["_sube"] = out["sube_kodu"].map(lambda v: normalize_branch(v, names))
    out["_adet"] = pd.to_numeric(out["adet"], errors="coerce")
    out["_fiyat"] = pd.to_numeric(out["birim_fiyat"], errors="coerce")
    out["_indirim"] = pd.to_numeric(out["indirim_orani"], errors="coerce")
    # Birebir kopya, ya da aynı satırın farklı yazımla (tarih biçimi, şube adı) gelmiş kopyası.
    same_line = ["siparis_no", "satir_no", "islem_tipi", "_gun", "_sube", "musteri_id",
                 "urun_kodu", "_adet", "_fiyat", "_indirim", "odeme_tipi", "para_birimi"]
    out["_tekrar"] = out.duplicated(raw_columns) | out.duplicated(same_line)
    # Aynı ürün ve aydaki medyan fiyat: aykırı fiyat tespitinin referansı.
    month = out["_zaman"].dt.to_period("M")
    out["_fiyat_orani"] = out["_fiyat"] / out.groupby([out["urun_kodu"], month])["_fiyat"].transform("median")
    sign = out["islem_tipi"].map({"SATIS": 1, "IADE": -1})
    out["_net"] = sign * out["_adet"] * out["_fiyat"] * (1 - out["_indirim"])
    # Ham fiyat (_fiyat, _net) korunur; düzeltme ayrı sütunlardadır.
    prices = correct_prices(out[~out["_tekrar"]])
    out["_fiyat_duzeltilmis"] = prices["birim_fiyat_duzeltilmis"].reindex(out.index).fillna(out["_fiyat"])
    out["_fiyat_durumu"] = prices["fiyat_durumu"].reindex(out.index).fillna("tekrar")
    out["_duzeltme_gerekcesi"] = prices["duzeltme_gerekcesi"].reindex(out.index).fillna("")
    out["_referans_satir"] = prices["referans_satir"].reindex(out.index).fillna(0).astype(int)
    out["_net_duzeltilmis"] = sign * out["_adet"] * out["_fiyat_duzeltilmis"] * (1 - out["_indirim"])
    return out


def _enrich_customers(customers: pd.DataFrame) -> pd.DataFrame:
    out = customers.copy()
    out["_no"] = out["musteri_no"].str.extract(r"(\d+)$", expand=False).astype(int)
    out["_eposta"] = out["iletisim.eposta"].map(normalize_email)
    out["_telefon"] = out["iletisim.telefon"].fillna("").map(normalize_phone)
    out["_ad"] = out["ad_soyad"].map(match_key)
    out["_sehir"] = out["adres.sehir"].map(match_key)
    out["_segment"] = out["segment"].map(match_key)
    out["_kisi"] = build_customer_map(out)["kisi_no"]
    return out
