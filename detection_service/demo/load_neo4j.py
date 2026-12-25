"""
Load the invented family of family.json into Neo4j, to run the agent with a real LLM.

    python detection_service/demo/load_neo4j.py

Only nodes that carry the property demo_key are deleted or written.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402
from neo4j import GraphDatabase  # noqa: E402

from agent.config import AgentConfig  # noqa: E402
from demo.graph_stand_in import load_family  # noqa: E402


def build_statements(family: dict[str, Any]) -> list[tuple[str, list[dict[str, Any]]]]:
    """Return (Cypher, rows) pairs: one per node label, then one per relationship type."""
    nodes = defaultdict(list)
    for node in family["nodes"]:
        nodes[node["label"]].append({"props": node["properties"] | {"demo_key": node["key"]}})
    rels = defaultdict(list)
    for rel in family["relationships"]:
        rels[rel["type"]].append(
            {"from": rel["from"], "to": rel["to"], "props": rel.get("properties", {})}
        )

    statements = [
        (f"UNWIND $rows AS row CREATE (n:{label}) SET n = row.props", rows)
        for label, rows in nodes.items()
    ]
    statements += [
        (
            "UNWIND $rows AS row "
            "MATCH (a {demo_key: row.from}) MATCH (b {demo_key: row.to}) "
            f"CREATE (a)-[r:{rel_type}]->(b) SET r = row.props",
            rows,
        )
        for rel_type, rows in rels.items()
    ]
    return statements


def main() -> None:
    load_dotenv()
    cfg = AgentConfig.from_env()
    family = load_family()
    with GraphDatabase.driver(cfg.neo4j_uri, auth=(cfg.neo4j_user, cfg.neo4j_password)) as driver:
        with driver.session(database=cfg.neo4j_database) as session, session.begin_transaction() as tx:
            tx.run("MATCH (n) WHERE n.demo_key IS NOT NULL DETACH DELETE n").consume()
            for cypher, rows in build_statements(family):
                tx.run(cypher, rows=rows).consume()
            tx.commit()
    print(f"Loaded {len(family['nodes'])} nodes and {len(family['relationships'])} relationships")


if __name__ == "__main__":
    main()
