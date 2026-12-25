"""The whole agent graph with the stand-ins of the demo."""
import json
import re

from agent.config import AgentConfig
from agent.corruption_agent import CorruptionDetectionAgent
from agent.json_output import parse_json_from_text
from demo import answers, run_demo
from demo.graph_stand_in import ASSET_COUNT, INCOME, FamilyGraph, load_family
from demo.llm_stand_in import ScriptedChatModel
from demo.load_neo4j import build_statements


def run_agent():
    graph = FamilyGraph()
    agent = CorruptionDetectionAgent(AgentConfig(chat_model=ScriptedChatModel(), query_runner=graph))
    return agent.invoke(run_demo.TARGET), graph


def test_whole_graph_fills_the_state():
    result, graph = run_agent()

    assert result["person_ids"] == ["D1", "D2", "D3", "D4", "D5", "D6"]
    assert result["income_assets_analysis"] == parse_json_from_text(answers.INCOME_ASSETS)
    assert result["proxy_ownership_analysis"]["proxy_ownership_detected"] is True
    assert result["shell_company_analysis"]["shell_companies_detected"] is True
    assert set(result["corruption_summary"]) == {"income_vs_assets", "proxy_ownership", "shell_company"}
    assert len(result["messages"]) == 6
    # The IDs found by the first node reach the queries of the next ones
    assert INCOME.replace("{ids}", "['D1', 'D2', 'D3', 'D4', 'D5', 'D6']") in graph.queries


def test_prepared_answers_match_the_family_data():
    graph = FamilyGraph()
    everyone = "['D1', 'D2', 'D3', 'D4', 'D5']"

    income = {}
    for row in graph(INCOME.replace("{ids}", everyone)):
        key = row["person_id"][0]
        income[key] = income.get(key, 0) + int(row["income_amount"])
    declared = parse_json_from_text(answers.INCOME_ASSETS)["total_declared_income"]
    assert income == {p["person_id"][0]: p["total_income"] for p in declared["breakdown_by_person"]}
    assert sum(income.values()) == declared["amount_uah"]

    owners = [r["person_id"] for r in graph(ASSET_COUNT.replace("{ids}", everyone)) if r["asset_count"]]
    proxy = parse_json_from_text(answers.PROXY_OWNERSHIP)["proxy_owners"][0]
    assert owners == [proxy["person_id"]]
    assert proxy["income_asset_ratio"] == proxy["total_asset_value"] / income["D2"]


def test_demo_says_that_it_uses_stand_ins(capsys, monkeypatch):
    monkeypatch.setattr("sys.stdout.reconfigure", lambda **kwargs: None, raising=False)
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    run_demo.main()
    out = capsys.readouterr().out

    assert "DEMO WITH STAND-INS" in out
    assert "not a result of the agent" in out


def test_neo4j_loader_covers_the_family():
    family = load_family()
    statements = build_statements(family)

    rows = [row for _, rows in statements for row in rows]
    assert len(rows) == len(family["nodes"]) + len(family["relationships"])
    keys = {n["key"] for n in family["nodes"]}
    assert all({r["from"], r["to"]} <= keys for r in family["relationships"])
    assert all(re.search(r"CREATE \((n:|a\))", cypher) for cypher, _ in statements)
    json.dumps(rows)
