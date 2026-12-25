import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agent.json_output import parse_json_from_text
from agent.nodes.family_builder import extract_family_json, extract_person_ids


@pytest.mark.parametrize("text", [
    '{"a": {"b": 1}}',
    'Here it is:\n```json\n{"a": {"b": 1}}\n```\nDone.',
    '```\n{"a": {"b": 1}}\n```',
    'Result {see note} is {"a": {"b": 1}} and nothing else.',
])
def test_json_is_found(text):
    assert parse_json_from_text(text) == {"a": {"b": 1}}


def test_braces_inside_strings_do_not_count():
    assert parse_json_from_text(r'x {"a": "} \" {"} y') == {"a": '} " {'}


def test_broken_fenced_block_falls_back_to_the_next_object():
    assert parse_json_from_text('```json\n{"a": }\n```\nCorrected: {"a": 2}') == {"a": 2}


@pytest.mark.parametrize("text", [
    "",
    "no json here",
    '{"a": 1,}',
    '["a list"]',
    # Cut off: the complete inner object must not pass for the answer
    '{"risk_level": "HIGH", "evidence": {"income": 1}, "summary": "cut',
    '```json\n{"evidence": {"income": 1}, "summary": "cut',
])
def test_no_valid_object_raises(text):
    with pytest.raises(ValueError):
        parse_json_from_text(text)


def test_family_json_comes_from_the_last_ai_message_that_has_one():
    messages = [
        AIMessage(content='{"target_person": {"person_id": "old"}}'),
        AIMessage(content='{"query": "x"} {"target_person": {"person_id": "new"}}'),
        HumanMessage(content='{"target_person": {"person_id": "not an answer"}}'),
        AIMessage(content="Done."),
    ]
    assert extract_family_json(messages)["target_person"]["person_id"] == "new"


def test_missing_family_json_gives_an_empty_family_with_an_error():
    family = extract_family_json([AIMessage(content="I could not find this person.")])

    assert "error" in family
    assert extract_person_ids(family) == []


def test_person_ids_are_collected_from_all_levels():
    family = {
        "target_person": {"person_id": ["P1", "P7"]},
        "immediate_family": {"mother": {"person_id": "P2"}, "children": [{"person_id": 3}, {"person_id": "P2"}]},
        "in_laws": {"father_in_law": {"person_id": None}},
    }
    assert extract_person_ids(family) == ["3", "P1", "P2", "P7"]
