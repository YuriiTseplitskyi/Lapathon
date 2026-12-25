"""
Run the real agent graph on an invented family, without a key and without Neo4j.

    python detection_service/demo/run_demo.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.config import AgentConfig  # noqa: E402
from agent.corruption_agent import CorruptionDetectionAgent  # noqa: E402
from demo.graph_stand_in import FamilyGraph  # noqa: E402
from demo.llm_stand_in import ScriptedChatModel  # noqa: E402

TARGET = "ПРИКЛАДЕНКО ТЕСТ ЗРАЗКОВИЧ"

NOTICE = """\
DEMO WITH STAND-INS
  LLM:      stand-in, the queries and answers were written by hand
  Database: stand-in, an invented family from demo/family.json
  Real:     the LangGraph graph, its nodes, prompts, state, query guard and JSON parsing
  The findings below are part of the script. They are not a result of the agent."""


def main() -> None:
    # The report is in Ukrainian; the Windows console default encoding cannot print it
    sys.stdout.reconfigure(encoding="utf-8")
    # The demo stays offline even when the shell has LangSmith tracing switched on
    os.environ["LANGSMITH_TRACING"] = "false"

    graph = FamilyGraph()
    agent = CorruptionDetectionAgent(AgentConfig(chat_model=ScriptedChatModel(), query_runner=graph))

    print(NOTICE)
    print(f"\nTarget: {TARGET}\n")

    result = agent.invoke(TARGET)

    print("Messages of the nodes")
    for message in result["messages"]:
        print(f"  {message.content}")

    income = result["income_assets_analysis"]
    proxy = result["proxy_ownership_analysis"]
    shell = result["shell_company_analysis"]
    print(f"\nCypher queries sent through the tool: {len(graph.queries)}")
    print(f"Person IDs in the family network:     {', '.join(result['person_ids'])}")
    print(f"Income vs assets, risk level:         {income['risk_level']}")
    print(f"Proxy ownership, confidence level:    {proxy['confidence_level']}")
    print(f"Shell companies, confidence level:    {shell['confidence_level']}")

    print("\nReport (scripted)")
    for pattern, text in result["corruption_summary"].items():
        print(f"\n[{pattern}]\n{text}")


if __name__ == "__main__":
    main()
