"""The ingestion pipeline on JSON backends: no MongoDB, Neo4j or MinIO."""
import json

import pytest

from strict_graph_builder.app.core.settings import Settings
from strict_graph_builder.app.services.pipeline import IngestionPipeline

RESULT = "$.data.root.result"


def mapping(entity, prop, path):
    return {
        "scope": {"foreach": RESULT},
        "source": {"json_path": path},
        "targets": [{"entity": entity, "property": prop}],
    }


SCHEMAS = {
    "Person.json": {
        "entity_name": "Person",
        "neo4j": {"labels": ["Person"], "primary_key": "id"},
        "identity_keys": [],
        "properties": [{"name": "rnokpp", "type": "string"}],
        "merge_policy": {},
    },
    "EIS.json": {
        "registry_code": "EIS",
        "schema_match": {"canonical_header_fields": {}},
        "variants": [{
            "variant_id": "eis_v1",
            "match_predicate": {"all": [{"type": "json_exists", "path": f"{RESULT}.rnokpp"}]},
            "mappings": [
                mapping("Person", "rnokpp", "$.rnokpp"),
                mapping("Person", "first_name", "$.first_name"),
                mapping("Vehicle", "vin", "$.car.vin"),
            ],
        }],
    },
    "OWNS.json": {
        "relationship_name": "Person_OWNS_Vehicle",
        "neo4j": {"type": "OWNS_VEHICLE", "from_label": "Person", "to_label": "Vehicle"},
        "endpoints": {"from_entity": "Person", "to_entity": "Vehicle"},
        "creation_rules": [{
            "rule_id": "r1",
            "when": {},
            "bind": {"from": {"entity_ref": "Person"}, "to": {"entity_ref": "Vehicle"}},
        }],
        "uniqueness": {},
    },
}


@pytest.fixture
def ingest(tmp_path):
    schemas = tmp_path / "schemas"
    schemas.mkdir()
    for name, schema in SCHEMAS.items():
        (schemas / name).write_text(json.dumps(schema), encoding="utf-8")

    def run(*contents):
        out = tmp_path / "out"
        pipeline = IngestionPipeline(Settings(
            _env_file=None, schema_backend="json", log_backend="json", graph_sink="json",
            schemas_dir=schemas, out_dir=out,
        ))
        results = []
        for i, content in enumerate(contents):
            path = tmp_path / f"answer_{i}.json"
            path.write_text(content, encoding="utf-8")
            results.append(pipeline.ingest_file(str(path)))
        pipeline.close()
        return results, json.loads((out / "graph_snapshot.json").read_text("utf-8")), pipeline

    return run


def document(**result):
    return json.dumps({"root": {"result": result}})


def test_document_becomes_nodes_and_a_relationship(ingest):
    results, graph, pipeline = ingest(document(rnokpp="1", first_name="Test", car={"vin": "V1"}))

    assert results[0]["status"] == "success"
    assert {n["label"] for n in graph["nodes"]} == {"Person", "Vehicle"}
    assert [r["type"] for r in graph["relationships"]] == ["OWNS_VEHICLE"]
    assert pipeline.run_record.metrics.relationships_created == 1


def test_same_tax_number_gives_the_same_node_id(ingest):
    _, graph, _ = ingest(document(rnokpp="1", first_name="A"), document(rnokpp="1", first_name="B"))

    ids = [n["id"] for n in graph["nodes"] if n["label"] == "Person"]
    assert len(ids) == 2 and len(set(ids)) == 1


def test_unknown_format_is_quarantined(ingest):
    results, graph, _ = ingest(document(something="else"))

    assert results[0]["status"] == "quarantined"
    assert graph["nodes"] == []
