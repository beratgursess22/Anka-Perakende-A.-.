"""K1 karantina kuralı (sentetik örneklerle)."""
import pandas as pd
import pytest

from src.validation.audit import load_impact
from src.validation.quarantine import (ACCEPTED, CRITICAL, DUPLICATE, NORMAL, QUARANTINED,
                                       WARNING, classify, load_rules)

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
    assert [bool(n) for n in result["inceleme_notu"]] == [True, False, True, True, False, False]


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
    path.write_text('{"miktar": {"karantina": {"eylem": "sil"}, "kritik": {"eylem": "kabul"},'
                    ' "kayit_kararlari": []}}')
    with pytest.raises(ValueError):
        load_rules(path)


@pytest.mark.parametrize("customer, quantity, level", [
    ("1", 5, NORMAL), ("1", 6, WARNING), ("1", 50, WARNING), ("1", 51, CRITICAL),
    ("1", 9, WARNING), ("1", 9999, CRITICAL), ("2", 9, NORMAL), ("2", 40, WARNING),
    ("2", 99, CRITICAL), ("2", 151, CRITICAL),
])
def test_severity_levels(customer, quantity, level):
    rows = [["X", "1", "SATIS", customer, quantity, False]]
    result = classify(_sales(rows), TYPES, load_rules())
    assert result["seviye"].tolist() == [level]
    assert result["durum"].tolist() == [ACCEPTED]


def test_critical_rows_can_be_quarantined_by_configuration():
    rules = load_rules()
    rules["kritik"]["eylem"] = QUARANTINED
    rows = [["X", "1", "SATIS", "1", 9999, False], ["Y", "1", "SATIS", "2", 40, False]]
    assert classify(_sales(rows), TYPES, rules)["durum"].tolist() == [QUARANTINED, ACCEPTED]


def test_load_impact_shows_critical_share_of_new_rows():
    rows = _sales([["X", "1", "SATIS", "1", 9999, False], ["Y", "1", "SATIS", "1", 2, False]])
    rows = rows.join(classify(rows, TYPES, load_rules()).add_prefix("_"))
    rows["_net_duzeltilmis"] = rows["_adet"] * rows["_fiyat"]
    result = load_impact(pd.Series({"2025-07": 100.0}), rows).iloc[0]
    assert (result["onceki"], result["eklenen"], result["sonraki"]) == (100.0, 100010.0, 100110.0)
    assert result["kritik_eklenen"] == 99990.0
