"""K2 fiyat düzeltmesi ve K3 eşleştirme kuralları (sentetik örneklerle)."""
import pandas as pd

from src.transform.entity_resolution import MERGED, REVIEW, SINGLE, build_customer_map
from src.transform.price_correction import CORRECTED, UNVERIFIED, VALID, correct_prices


def _sales(rows):
    frame = pd.DataFrame(rows, columns=["siparis_no", "satir_no", "islem_tipi", "_zaman",
                                        "_fiyat", "para_birimi"])
    frame["urun_kodu"] = "P0001"
    frame["_zaman"] = pd.to_datetime(frame["_zaman"])
    return frame


def test_price_is_corrected_only_with_same_month_and_currency_reference():
    result = correct_prices(_sales([
        ["A", "1", "SATIS", "2024-01-05", 50.0, "TRY"],
        ["B", "1", "SATIS", "2024-01-06", 5000.0, "TRY"],
        ["B", "1", "IADE", "2024-02-06", 5000.0, "TRY"],
        ["C", "1", "SATIS", "2024-01-07", 7000.0, "TRY"],
        ["D", "1", "SATIS", "2024-01-08", 5000.0, "USD"],
        ["E", "1", "SATIS", "2024-03-08", 5000.0, "TRY"],
    ]))
    assert result["fiyat_durumu"].tolist() == [VALID, CORRECTED, CORRECTED, UNVERIFIED, VALID, VALID]
    assert result["birim_fiyat_ham"].tolist()[1] == 5000.0
    assert result["birim_fiyat_duzeltilmis"].tolist()[1:4] == [50.0, 50.0, 7000.0]
    assert "gözlendi" in result.at[1, "duzeltme_gerekcesi"]


def _customers(rows):
    return pd.DataFrame(rows, columns=["_no", "_ad", "_segment", "dogum_yili", "cinsiyet",
                                       "_telefon", "_eposta"])


def test_consistent_records_merge_and_missing_values_are_not_conflicts():
    result = build_customer_map(_customers([
        [1, "ali kaya", "bireysel", 1990.0, "E", "5550000001", "a@x.com"],
        [2, "ali kaya", "bireysel", None, None, "", "a@x.com"],
        [3, "veli can", "bireysel", 1980.0, "E", "5550000003", "v@x.com"],
    ]))
    assert result["musteri_no"].tolist() == [1, 2, 3]
    assert result["kisi_no"].tolist() == [1, 1, 3]
    assert result["eslesme_durumu"].tolist() == [MERGED, MERGED, SINGLE]


def test_shared_contact_with_different_identity_is_not_merged():
    result = build_customer_map(_customers([
        [1, "ali kaya", "bireysel", 1990.0, "E", "5550000001", "a@x.com"],
        [2, "ayse kaya", "bireysel", 1992.0, "K", "5550000001", "b@x.com"],
    ]))
    assert result["kisi_no"].tolist() == [1, 2]
    assert set(result["eslesme_durumu"]) == {REVIEW}
    assert "ad_soyad" in result.at[0, "celiski_alanlari"]


def test_transitive_conflict_blocks_the_whole_cluster():
    result = build_customer_map(_customers([
        [1, "ali kaya", "bireysel", 1990.0, "E", "", "a@x.com"],
        [2, "ali kaya", "bireysel", None, "E", "5550000001", "a@x.com"],
        [3, "ali kaya", "bireysel", 1960.0, "E", "5550000001", ""],
    ]))
    assert result["kisi_no"].tolist() == [1, 2, 3]
