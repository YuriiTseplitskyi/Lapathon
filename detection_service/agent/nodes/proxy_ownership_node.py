from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from agent.config import AgentConfig
from agent.json_output import parse_json_from_text
from agent.llm import create_chat_model
from agent.prompts import PROXY_OWNERSHIP_ANALYZER_PROMPT
from agent.react import build_react_agent
from agent.state import CorruptionAgentState
from agent.tools import make_search_graph_db_tool


def create_proxy_ownership_node(cfg: AgentConfig) -> Callable[[CorruptionAgentState], dict[str, Any]]:
    """
    Create proxy ownership analyzer node with ReAct sub-agent.

    This node detects proxy/nominee ownership patterns where assets are registered
    to low-income family members to hide actual beneficial owners.
    It uses a ReAct agent with search_graph_db tool to query Neo4j and analyze patterns.

    Architecture:
    - Internal ReAct loop of LLM and search_graph_db tool (agent.react)
    - LLM decides what queries to run and how to analyze results
    - Returns structured JSON with proxy ownership assessment
    """

    proxy_ownership_agent = build_react_agent(create_chat_model(cfg), [make_search_graph_db_tool(cfg)])

    def proxy_ownership_node(state: CorruptionAgentState) -> dict[str, Any]:
        """
        Outer node function that integrates with main corruption agent graph.
        Takes family network and income/assets analysis from state and detects proxy ownership patterns.
        """
        person_ids = state.get("person_ids", [])
        target_query = state.get("target_person_query", "")
        family_relationships = state.get("family_relationships", {})
        income_assets_analysis = state.get("income_assets_analysis", {})

        if not person_ids:
            return {
                "proxy_ownership_analysis": {
                    "error": "No person_ids available from family builder",
                    "proxy_ownership_detected": False,
                    "confidence_level": "UNKNOWN"
                },
                "messages": [HumanMessage(content="Proxy ownership analysis skipped: no person_ids")]
            }

        # Create messages for ReAct agent
        system_message = SystemMessage(content=PROXY_OWNERSHIP_ANALYZER_PROMPT)

        # Prepare context from previous analyses
        context = f"""Analyze proxy ownership patterns for: {target_query}

Family member person_ids to analyze: {person_ids}

CONTEXT FROM PREVIOUS ANALYSES:

Family Relationships Summary:
{json.dumps(family_relationships, indent=2, ensure_ascii=False)[:2000]}

Income vs Assets Analysis Summary:
{json.dumps(income_assets_analysis, indent=2, ensure_ascii=False)[:2000]}

Remember: person_id fields in the graph are stored as lists,
so use 'WHERE $person_id IN p.person_id' in your queries.

Please:
1. Identify proxy candidates (low-income persons with high-value assets)
2. Find potential beneficial owners (family members with government/business employment)
3. Analyze asset distribution patterns across the family network
4. Cross-reference acquisition timing with employment/income changes
5. Return your analysis as JSON following the output format in your instructions
"""

        user_message = HumanMessage(content=context)

        initial_state = {"messages": [system_message, user_message]}

        # Invoke ReAct agent
        result = proxy_ownership_agent.invoke(initial_state)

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
                "proxy_ownership_detected": False,
                "confidence_level": "UNKNOWN"
            }

        return {
            "proxy_ownership_analysis": analysis_json,
            "messages": [HumanMessage(content="Proxy ownership analysis complete.")]
        }

    return proxy_ownership_node
