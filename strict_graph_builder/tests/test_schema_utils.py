import pytest

from strict_graph_builder.app.services.schema.transform import apply_transformation
from strict_graph_builder.app.services.schema.utils import eval_predicate, jp_first, jp_values

DOC = {"a": {"items": [{"n": 1}, {"n": 2}], "single": {"n": 3}}}


@pytest.mark.parametrize("path, expected", [
    ("$.a.items[*].n", [1, 2]),
    ("$.a.items[1].n", [2]),
    ("$.a.items[9].n", []),
    # XML with one child has no list, [*] treats it as a list of one
    ("$.a.single[*].n", [3]),
])
def test_json_path(path, expected):
    assert jp_values(DOC, path) == expected


def test_json_path_first_of_nothing():
    assert jp_first(DOC, "$.missing") is None


@pytest.mark.parametrize("predicate, matched", [
    ({"all": [{"type": "json_equals", "path": "$.a.single.n", "value": 3}]}, True),
    ({"all": [{"type": "json_equals", "path": "$.a.single.n", "value": 4}]}, False),
    ({"all": [{"type": "json_exists", "path": "$.a"}],
      "none": [{"type": "json_exists", "path": "$.a.items"}]}, False),
])
def test_predicate(predicate, matched):
    assert eval_predicate(DOC, predicate)[0] is matched


@pytest.mark.parametrize("value, transform, expected", [
    ("born 1980-01-01", {"type": "regex", "pattern": r"(\d{4})"}, "1980"),
    ("no digits", {"type": "regex", "pattern": r"(\d{4})"}, None),
    ("a, b", {"type": "split", "index": 1}, "b"),
    ("1", {"type": "map", "mapping": {"1": "male"}}, "male"),
    ("  a   b ", {"type": "clean"}, "a b"),
])
def test_transform(value, transform, expected):
    assert apply_transformation(value, transform) == expected
