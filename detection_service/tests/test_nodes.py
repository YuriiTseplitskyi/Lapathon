"""Every node on its own, with chat models that answer a fixed text."""
import pytest
from langchain_core.language_models import FakeListChatModel

from agent.config import AgentConfig
from agent.llm import create_chat_model
from agent.nodes import (
    create_family_builder_node,
    create_income_assets_node,
    create_proxy_ownership_node,
    create_shell_company_node,
    create_summary_node,
)

ANALYSIS_NODES = [
    (create_income_assets_node, "income_assets_analysis", "risk_level"),
    (create_proxy_ownership_node, "proxy_ownership_analysis", "confidence_level"),
    (create_shell_company_node, "shell_company_analysis", "confidence_level"),
]


class FixedAnswer(FakeListChatModel):
    """Answers with fixed texts and never asks for a tool."""

    def bind_tools(self, tools, **kwargs):
        return self


class NeverCalled(FixedAnswer):
    responses: list[str] = []

    def _call(self, *args, **kwargs):
        raise AssertionError("the LLM must not be called")


def config(*answers):
    model = FixedAnswer(responses=list(answers)) if answers else NeverCalled()
    return AgentConfig(chat_model=model, query_runner=lambda q: [])


@pytest.mark.parametrize("create_node, key, level", ANALYSIS_NODES)
def test_analysis_is_skipped_without_person_ids(create_node, key, level):
    update = create_node(config())({"person_ids": [], "target_person_query": "X"})

    assert update[key]["error"] == "No person_ids available from family builder"
    # "NONE" would read as "checked, no risk"
    assert update[key][level] == "UNKNOWN"
    assert "skipped" in update["messages"][0].content


@pytest.mark.parametrize("create_node, key, level", ANALYSIS_NODES)
def test_analysis_returns_the_parsed_answer(create_node, key, level):
    node = create_node(config('```json\n{"%s": "HIGH"}\n```' % level))

    assert node({"person_ids": ["P1"], "target_person_query": "X"})[key] == {level: "HIGH"}


@pytest.mark.parametrize("create_node, key, level", ANALYSIS_NODES)
def test_analysis_keeps_an_unreadable_answer(create_node, key, level):
    update = create_node(config("I am not sure."))({"person_ids": ["P1"], "target_person_query": "X"})

    assert update[key]["raw_output"] == "I am not sure."
    assert update[key][level] == "UNKNOWN"


def test_family_builder_without_a_family():
    update = create_family_builder_node(config("Nobody found."))({"target_person_query": "X"})

    assert update["person_ids"] == []
    assert "error" in update["family_relationships"]


def test_summary_without_findings():
    answer = '{"income_vs_assets": "a", "proxy_ownership": "b", "shell_company": "c"}'
    update = create_summary_node(config(answer))({"person_ids": [], "target_person_query": "X"})

    assert set(update["corruption_summary"]) == {"income_vs_assets", "proxy_ownership", "shell_company"}


def test_unreadable_summary_says_that_data_is_missing():
    summary = create_summary_node(config("Hm."))({"target_person_query": "X"})["corruption_summary"]

    assert all("даних недостатньо" in text for text in summary.values())


def test_large_family_does_not_push_the_findings_out_of_the_summary_prompt():
    prompts = []

    class Recorder(FixedAnswer):
        def _call(self, messages, *args, **kwargs):
            prompts.append(messages[-1].content)
            return "{}"

    cfg = AgentConfig(chat_model=Recorder(responses=["{}"]))
    create_summary_node(cfg)({
        "target_person_query": "X",
        "family_relationships": {"cousins": ["x" * 50] * 500},
        "shell_company_analysis": {"summary": "found company O3"},
    })

    assert "found company O3" in prompts[0]


def test_chat_model_follows_the_agent_type():
    openai = create_chat_model(AgentConfig(openai_api_key="test", openai_model_name="m1"))
    lapa = create_chat_model(AgentConfig(
        agent_type="lapa", lapa_api_key="test", lapa_model_name="m2", base_url="http://llm.test/v1",
    ))

    assert openai.model_name == "m1"
    assert (lapa.model_name, lapa.openai_api_base) == ("m2", "http://llm.test/v1")
    with pytest.raises(ValueError, match="BASE_URL"):
        create_chat_model(AgentConfig(agent_type="lapa"))
    with pytest.raises(ValueError, match="AGENT_TYPE"):
        create_chat_model(AgentConfig(agent_type="other"))
