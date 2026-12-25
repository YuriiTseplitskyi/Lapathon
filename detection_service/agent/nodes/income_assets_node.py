from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from agent.config import AgentConfig
from agent.json_output import parse_json_from_text
from agent.llm import create_chat_model
from agent.prompts import INCOME_ASSETS_ANALYZER_PROMPT
from agent.react import build_react_agent
from agent.state import CorruptionAgentState
from agent.tools import make_search_graph_db_tool


def create_income_assets_node(cfg: AgentConfig) -> Callable[[CorruptionAgentState], dict[str, Any]]:
    """
    Create income vs assets analyzer node with ReAct sub-agent.

    This node analyzes income vs assets patterns for corruption detection.
    It uses a ReAct agent with search_graph_db tool to query Neo4j and analyze data.

    Architecture:
    - Internal ReAct loop of LLM and search_graph_db tool (agent.react)
    - LLM decides what queries to run and how to analyze results
    - Returns structured JSON with risk assessment
    """

    income_assets_agent = build_react_agent(create_chat_model(cfg), [make_search_graph_db_tool(cfg)])

    def income_assets_node(state: CorruptionAgentState) -> dict[str, Any]:
        """
        Outer node function that integrates with main corruption agent graph.
        Takes family network from state and analyzes income vs assets.
        """
        person_ids = state.get("person_ids", [])
        target_query = state.get("target_person_query", "")

        if not person_ids:
            return {
                "income_assets_analysis": {
                    "error": "No person_ids available from family builder",
                    "risk_level": "UNKNOWN"
                },
                "messages": [HumanMessage(content="Income/Assets analysis skipped: no person_ids")]
            }

        # Create messages for ReAct agent
        system_message = SystemMessage(content=INCOME_ASSETS_ANALYZER_PROMPT)
        user_message = HumanMessage(
            content=f"Analyze income vs assets for: {target_query}\n\n"
                    f"Family member person_ids to analyze: {person_ids}\n\n"
                    f"Remember: person_id fields in the graph are stored as lists, "
                    f"so use 'WHERE $person_id IN p.person_id' in your queries.\n\n"
                    f"Please:\n"
                    f"1. Query income data for all person_ids\n"
                    f"2. Query property assets for all person_ids\n"
                    f"3. Query vehicle assets for all person_ids\n"
                    f"4. Aggregate and analyze the data\n"
                    f"5. Return your analysis as JSON following the output format in your instructions"
        )

        initial_state = {"messages": [system_message, user_message]}

        # Invoke ReAct agent
        result = income_assets_agent.invoke(initial_state)

        # Extract analysis from final message
        final_message = result["messages"][-1]
        analysis_text = final_message.content if hasattr(final_message, 'content') else str(final_message)

        # Parse JSON from response
        try:
            analysis_json = parse_json_from_text(analysis_text)
        except Exception as e:
            # If JSON parsing fails, return raw output with error
            analysis_json = {
                "error": f"Failed to parse JSON: {e}",
                "raw_output": analysis_text[:1000],  # Limit to first 1000 chars
                "risk_level": "UNKNOWN"
            }

        return {
            "income_assets_analysis": analysis_json,
            "messages": [HumanMessage(content="Income/Assets analysis complete.")]
        }

    return income_assets_node
