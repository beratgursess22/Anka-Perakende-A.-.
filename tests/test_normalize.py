from datetime import datetime

import pytest

from src.transform.entity_resolution import link_records
from src.transform.normalize import (match_key, normalize_branch, normalize_email,
                                     normalize_phone, parse_date)

BRANCHES = {"Beşiktaş": "SB07", "Karşıyaka": "SB01"}


@pytest.mark.parametrize("value", ["SB07", "sb07", "Şube 7", "Beşiktaş", "BEŞİKTAŞ"])
def test_branch_spellings_map_to_code(value):
    assert normalize_branch(value, BRANCHES) == "SB07"


def test_unknown_branch_is_not_guessed():
    assert normalize_branch("Kadıköy", BRANCHES) is None


@pytest.mark.parametrize("value, expected", [
    ("2023-01-02 13:30:05", datetime(2023, 1, 2, 13, 30, 5)),
    ("02.01.2023 13:30", datetime(2023, 1, 2, 13, 30)),
    ("2 Ocak 2023", datetime(2023, 1, 2)),
    ("8 Şubat 2023", datetime(2023, 2, 8)),
    ("2023-01-02", datetime(2023, 1, 2)),
])
def test_supported_date_formats(value, expected):
    assert parse_date(value)[0] == expected


@pytest.mark.parametrize("value", ["", "31.02.2023", "01/02/2023", "3 Foo 2023"])
def test_invalid_dates_return_none(value):
    assert parse_date(value) is None


def test_turkish_city_spellings_share_a_key():
    assert len({match_key(v) for v in ["İzmir", "izmir", "İZMİR", "Izmir"]}) == 1


def test_contact_normalisation():
    assert {normalize_phone(v) for v in
            ["+90 500 000 00 01", "05000000001", "(500) 000 0001"]} == {"5000000001"}
    assert normalize_phone(None) == ""
    assert normalize_email(" A.B@X.COM ") == "a.b@x.com"


def test_linking_is_transitive_and_ignores_empty_values():
    ids = link_records(["a", "a", "", ""], ["1", "2", "2", ""])
    assert ids[0] == ids[1] == ids[2] != ids[3]
