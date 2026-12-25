from app.models.schema import Entity, FieldDefinition
from app.services.registry_manager.schema_evolver import SchemaEvolver


def analysis(*fields):
    return {
        "registry_config": {"registry_code": "MVS", "variants": []},
        "proposed_fields": [
            {"entity": entity, "system_name": name, "type": "string", "description": "d"}
            for entity, name in fields
        ],
    }


def field_names(entity):
    return [f.name for f in entity.properties]


def test_new_fields_extend_a_copy_of_the_entity():
    vin = FieldDefinition(system_name="vin", description="d", type="string")
    current = [Entity(entity_name="Vehicle", properties=[vin])]

    updated, config = SchemaEvolver.evolve(analysis(("Vehicle", "vin"), ("Vehicle", "color")), current)

    assert field_names(updated[0]) == ["vin", "color"]
    assert field_names(current[0]) == ["vin"]
    assert config.registry_code == "MVS"


def test_unknown_entity_is_created():
    updated, _ = SchemaEvolver.evolve(analysis(("Permit", "number")), [])

    assert [(e.entity_name, field_names(e)) for e in updated] == [("Permit", ["number"])]
