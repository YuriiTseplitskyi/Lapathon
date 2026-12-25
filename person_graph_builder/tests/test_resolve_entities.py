"""Merging of duplicate entities by the generated rules."""
import json

import pytest

from person_graph_builder.config import Config
from person_graph_builder.resolve_entities import ResolutionEngine
from person_graph_builder.storage.json_store import JSONStore

RULES = {"Person": {"identity_strategies": [
    {"type": "exact", "keys": ["tax_id"], "confidence": 1.0},
    {"type": "composite", "keys": ["name", "birth_date"], "confidence": 0.9},
]}}


@pytest.fixture
def resolve(tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "BASE_DIR", str(tmp_path))
    run_dir = tmp_path / "outputs" / "run"

    def run(nodes, relationships):
        store = JSONStore(str(run_dir / "output"))
        for node in nodes:
            store.upsert_node("Person", node)
        for rel in relationships:
            store.upsert_relationship(rel)
        store.close()
        (run_dir / "schemas").mkdir()
        (run_dir / "schemas" / "resolution_rules.json").write_text(json.dumps(RULES), encoding="utf-8")
        ResolutionEngine("run").run()
        return json.loads((run_dir / "resolved_graph" / "index.json").read_text("utf-8"))

    return run


def test_duplicates_merge_and_relationships_follow(resolve):
    index = resolve(
        [
            {"id": "111", "tax_id": "111", "name": "Test"},
            {"id": "test-1980", "tax_id": "111", "birth_date": "1980"},
            {"id": "222", "tax_id": "222", "name": "Other"},
        ],
        [{"type": "KNOWS", "from_id": "222", "to_id": "test-1980"}],
    )

    assert set(index["entities"]) == {"111", "222"}
    assert index["relationships"] == [{"type": "KNOWS", "from_id": "222", "to_id": "111"}]


def test_incomplete_composite_key_does_not_merge(resolve):
    index = resolve([{"id": "a", "name": "Test"}, {"id": "b", "name": "Test"}], [])

    assert set(index["entities"]) == {"a", "b"}
