from __future__ import annotations

import json
import re
from typing import Any

from neo4j import READ_ACCESS, WRITE_ACCESS, GraphDatabase

from agent.config import AgentConfig

_WRITE_KEYWORDS = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|FOREACH|CALL|LOAD\s+CSV|APOC)\b",
    re.IGNORECASE,
)
_UNICODE_ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")
# String literals, quoted names and comments: a keyword inside them is not a command
_QUOTED = re.compile(
    r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`[^`]*`|//[^\n]*|/\*.*?\*/",
    re.DOTALL,
)


def find_write_keyword(query: str) -> str | None:
    """Return the first write or procedure keyword of a Cypher query, or None if it only reads."""
    # Neo4j decodes \uXXXX before it parses the query, so the check does the same
    decoded = _UNICODE_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)), query)
    match = _WRITE_KEYWORDS.search(_QUOTED.sub(" ", decoded))
    return match.group(1).upper() if match else None


class Neo4jGraphService:
    """
    Thin wrapper around the Neo4j driver to execute read-only Cypher queries.

    Unless allow_write_queries is on, write keywords are refused here and the driver
    session is opened in read mode, so the server refuses writes as well.
    """

    def __init__(self, cfg: AgentConfig):
        self.cfg = cfg
        self._fetch = cfg.query_runner or self._fetch_from_neo4j

    def run_query(self, query: str) -> str:
        q = (query or "").strip()
        if not q:
            return json.dumps({"error": "Empty query"}, ensure_ascii=False)

        if not self.cfg.allow_write_queries:
            keyword = find_write_keyword(q)
            if keyword:
                return json.dumps(
                    {
                        "error": f"Write/procedure queries are disabled for this agent: {keyword}",
                        "hint": "Use MATCH/RETURN (read-only) queries.",
                    },
                    ensure_ascii=False,
                )

        try:
            # default=str: Neo4j dates and points are not JSON types
            return json.dumps(self._fetch(q), ensure_ascii=False, default=str)
        except Exception as exc:
            # The LLM reads the error and can correct its query
            return json.dumps({"error": f"Neo4j query failed: {exc}"}, ensure_ascii=False)

    def _fetch_from_neo4j(self, query: str) -> list[dict[str, Any]]:
        auth = (self.cfg.neo4j_user, self.cfg.neo4j_password)
        access_mode = WRITE_ACCESS if self.cfg.allow_write_queries else READ_ACCESS
        with GraphDatabase.driver(self.cfg.neo4j_uri, auth=auth) as driver:
            with driver.session(
                database=self.cfg.neo4j_database or None, default_access_mode=access_mode
            ) as session:
                return [record.data() for record in session.run(query)]
