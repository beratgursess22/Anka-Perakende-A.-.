"""K1 karantina kuralı (sentetik örneklerle)."""
import pandas as pd
import pytest

from src.validation.quarantine import ACCEPTED, DUPLICATE, QUARANTINED, classify, load_rules

TYPES = {"1": "bireysel", "2": "kurumsal"}


def _sales(rows):
    frame = pd.DataFrame(rows, columns=["siparis_no", "satir_no", "islem_tipi", "musteri_id",
                                        "_adet", "_tekrar"])
    return frame.assign(_zaman=pd.Timestamp("2025-07-01"), _sube="SB01", _fiyat=10.0)


ROWS = [["A", "1", "SATIS", "1", 999, False], ["A", "1", "IADE", "1", 2, False],
        ["B", "1", "SATIS", "1", 16, False], ["C", "1", "SATIS", "2", 40, False],
        ["D", "1", "SATIS", "2", 15, False], ["A", "1", "SATIS", "1", 999, True]]


def test_only_listed_values_are_quarantined_and_high_quantities_are_flagged():
    result = classify(_sales(ROWS), TYPES, load_rules())
    assert result["durum"].tolist() == [QUARANTINED, QUARANTINED, ACCEPTED, ACCEPTED,
                                        ACCEPTED, DUPLICATE]
    assert [bool(n) for n in result["inceleme_notu"]] == [False, False, True, True, False, False]


def test_decision_can_be_reversed_from_configuration():
    rules = load_rules()
    rules["karantina"]["eylem"] = ACCEPTED
    assert (classify(_sales(ROWS), TYPES, rules)["durum"] != QUARANTINED).all()


def test_single_record_override_also_releases_its_return():
    rules = load_rules()
    rules["kayit_kararlari"] = [
        {"siparis_no": "A", "satir_no": 1, "eylem": ACCEPTED, "gerekce": "fiş görüldü"}]
    result = classify(_sales(ROWS), TYPES, rules)
    assert result["durum"].tolist()[:2] == [ACCEPTED, ACCEPTED]


def test_unknown_action_is_an_error(tmp_path):
    path = tmp_path / "kural.json"
    path.write_text('{"miktar": {"karantina": {"eylem": "sil"}, "kayit_kararlari": []}}')
    with pytest.raises(ValueError):
        load_rules(path)
