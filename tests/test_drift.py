from decimal import Decimal

import pytest

from batchshift.drift import compare, ks_distance, total_variation
from batchshift.ingest import InputError, parse_csv


def score(left, right, threshold=0.2):
    return compare(parse_csv(left), parse_csv(right), threshold).features[0]


def test_ks_ties_and_unequal_sizes():
    assert ks_distance(list(map(Decimal, "112")), list(map(Decimal, "12"))) == 1 / 6


def test_tv_shared_and_novel_categories():
    assert total_variation(list("aabb"), list("bbcc")) == 0.5


def test_boundary_with_large_integers():
    f = score("x\n9007199254740992\n", "x\n9007199254740993\n", 1)
    assert (f.distance, f.reasons) == (1, ["Distribution"])


def test_missing_rate_threshold_is_inclusive():
    f = score('x\na\n""\n""\n""\n""\n', 'x\na\na\n""\n""\n""\n')
    assert (f.distance, f.reasons) == (0, ["Missing rate"])


@pytest.mark.parametrize("value", ["abc", "Infinity", "NaN"])
def test_numeric_type_mismatch(value):
    f = score("x\n10", f"x\n{value}")
    assert f.distance is None
    assert f.reasons == ["Type mismatch"]


def test_all_empty_is_insufficient():
    assert score('x\n""', 'x\n""').status == "insufficient"


def test_empty_reference_and_populated_current():
    f = score('x\n""', "x\n12")
    assert (f.kind, f.status, f.reasons) == ("unknown", "review", ["Missing rate"])


def test_reordered_columns_and_rows_are_stable():
    report = compare(parse_csv("a,b\n2,y\n1,z"), parse_csv("b,a\nz,1\ny,2"))
    assert [f.distance for f in report.features] == [0, 0]


def test_schema_change_rejected():
    with pytest.raises(InputError, match="column names"):
        score("a\n1", "b\n1")


@pytest.mark.parametrize("t", [True, 0, -1, 1.1, float("nan"), "0.2"])
def test_invalid_threshold(t):
    with pytest.raises(InputError):
        score("a\n1", "a\n1", t)
