import json
from datetime import date

import pytest

from agent.config import AgentConfig
from agent.neo4j import service
from agent.neo4j.service import find_write_keyword
from agent.tools import make_search_graph_db_tool


def call_tool(query, runner, **settings):
    tool = make_search_graph_db_tool(AgentConfig(query_runner=runner, **settings))
    return json.loads(tool.invoke({"query": query}))


@pytest.mark.parametrize("query", [
    "CREATE (p:Person)",
    "MATCH (p) SET p.name = 'x' RETURN p",
    "match (p) detach delete p",
    "MATCH (p) REMOVE p.name",
    "MERGE (p:Person {id: 1})",
    "LOAD  CSV FROM 'file:///x' AS row RETURN row",
    "CALL db.labels()",
    "RETURN apoc.text.join(['a'], '')",
    "MATCH (p) /* note */SET/**/ p.x = 1",
    r"MATCH (p) \u0053ET p.x = 1",
    r"MATCH (p {name: '\u0027}) SET p.x = 1 //'",
])
def test_write_queries_are_refused_before_they_reach_the_database(query):
    executed = []
    answer = call_tool(query, executed.append)

    assert "disabled" in answer["error"]
    assert executed == []


@pytest.mark.parametrize("query", [
    # From the agent's own prompts: "SET" is a part of these names
    "MATCH (p)-[:HAS_RIGHT]->(r) RETURN count(r) AS asset_count",
    "MATCH (org)-[:HAS_RIGHT]->(r)-[:RIGHT_TO]->(asset) RETURN labels(asset)",
    "MATCH (p) RETURN p.created_at SKIP 1",
    "MATCH (p {name: 'SET'}) RETURN p",
    "MATCH (p) RETURN p // then CREATE a report",
])
def test_read_queries_pass(query):
    assert find_write_keyword(query) is None
    assert call_tool(query, lambda q: [{"ok": 1}]) == [{"ok": 1}]


def test_writes_pass_only_when_allowed():
    answer = call_tool("CREATE (p) RETURN 1 AS x", lambda q: [{"x": 1}], allow_write_queries=True)
    assert answer == [{"x": 1}]


@pytest.mark.parametrize("allow_writes, mode", [(False, service.READ_ACCESS), (True, service.WRITE_ACCESS)])
def test_session_access_mode_follows_the_setting(monkeypatch, allow_writes, mode):
    opened = {}

    class Fake:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def session(self, **kwargs):
            opened.update(kwargs)
            return self

        def run(self, query):
            return []

    monkeypatch.setattr(service.GraphDatabase, "driver", lambda uri, auth: Fake())

    assert call_tool("MATCH (n) RETURN n", None, allow_write_queries=allow_writes) == []
    assert opened["default_access_mode"] == mode


def test_empty_query_and_database_errors_are_answers_not_exceptions():
    def fail(query):
        raise RuntimeError("no connection")

    assert call_tool("  ", fail) == {"error": "Empty query"}
    assert "no connection" in call_tool("MATCH (n) RETURN n", fail)["error"]


def test_dates_are_serialised():
    assert call_tool("MATCH (n) RETURN n", lambda q: [{"d": date(2022, 6, 15)}]) == [{"d": "2022-06-15"}]
