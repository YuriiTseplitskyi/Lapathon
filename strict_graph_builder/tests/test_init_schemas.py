"""The schemas that init_schemas.py writes to MongoDB load into the pipeline's models."""
from collections import defaultdict

from strict_graph_builder.app.models.schemas import EntitySchema, RegisterSchema, RelationshipSchema
from strict_graph_builder.scripts import init_schemas


class FakeCollection:
    def __init__(self):
        self.docs = {}

    def delete_many(self, query):
        self.docs.clear()

    def drop(self):
        self.docs.clear()

    def replace_one(self, query, doc, upsert):
        self.docs[tuple(query.values())] = doc


def test_all_schemas_are_valid():
    db = defaultdict(FakeCollection)
    init_schemas.init_entities(db)
    init_schemas.init_relationships(db)
    init_schemas.init_registers(db)

    entities = [EntitySchema.model_validate(d) for d in db["entity_schemas"].docs.values()]
    relationships = [RelationshipSchema.model_validate(d) for d in db["relationship_schemas"].docs.values()]
    registers = [RegisterSchema.model_validate(d) for d in db["register_schemas"].docs.values()]

    assert (len(entities), len(relationships), len(registers)) == (21, 25, 11)
