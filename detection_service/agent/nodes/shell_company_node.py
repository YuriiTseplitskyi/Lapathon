from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from agent.config import AgentConfig
from agent.json_output import parse_json_from_text
from agent.llm import create_chat_model
from agent.prompts import SHELL_COMPANY_ANALYZER_PROMPT
from agent.react import build_react_agent
from agent.state import CorruptionAgentState
from agent.tools import make_search_graph_db_tool


def create_shell_company_node(cfg: AgentConfig) -> Callable[[CorruptionAgentState], dict[str, Any]]:
    """
    Create shell company analyzer node with ReAct sub-agent.

    This node detects shell companies and business entities used for corruption.
    It uses a ReAct agent with search_graph_db tool to query Neo4j and analyze data.

    Architecture:
    - Internal ReAct loop of LLM and search_graph_db tool (agent.react)
    - LLM decides what queries to run and how to analyze results
    - Returns structured JSON with shell company detection and risk assessment
    """

    shell_company_agent = build_react_agent(create_chat_model(cfg), [make_search_graph_db_tool(cfg)])

    def shell_company_node(state: CorruptionAgentState) -> dict[str, Any]:
        """
        Outer node function that integrates with main corruption agent graph.
        Takes family network from state and analyzes shell company patterns.
        """
        person_ids = state.get("person_ids", [])
        target_query = state.get("target_person_query", "")
        income_assets_analysis = state.get("income_assets_analysis", {})
        proxy_ownership_analysis = state.get("proxy_ownership_analysis", {})

        if not person_ids:
            return {
                "shell_company_analysis": {
                    "error": "No person_ids available from family builder",
                    "shell_companies_detected": False,
                    "confidence_level": "UNKNOWN"
                },
                "messages": [HumanMessage(content="Shell company analysis skipped: no person_ids")]
            }

        # Create messages for ReAct agent
        system_message = SystemMessage(content=SHELL_COMPANY_ANALYZER_PROMPT)

        # Provide context from previous analyses
        context_info = "Previous analysis context:\n"
        context_info += f"- Income/assets analysis available: {bool(income_assets_analysis and not income_assets_analysis.get('error'))}\n"
        context_info += f"- Proxy ownership analysis available: {bool(proxy_ownership_analysis and not proxy_ownership_analysis.get('error'))}\n"

        user_message = HumanMessage(
            content=f"Analyze shell company patterns for: {target_query}\n\n"
                    f"Family member person_ids to analyze: {person_ids}\n\n"
                    f"{context_info}\n"
                    f"Remember: person_id fields in the graph are stored as lists, "
                    f"so use 'WHERE $person_id IN p.person_id' in your queries.\n\n"
                    f"Please:\n"
                    f"1. Find organizations paying income to family members (check for self-named entities)\n"
                    f"2. Identify organizations with minimal employees (0-1 employees)\n"
                    f"3. Find organizations owning assets but with no business activity\n"
                    f"4. Check which family members receive income from these organizations\n"
                    f"5. Cross-reference with proxy ownership findings if available\n"
                    f"6. Return your analysis as JSON following the output format in your instructions"
        )

        initial_state = {"messages": [system_message, user_message]}

        # Invoke ReAct agent
        result = shell_company_agent.invoke(initial_state)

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
                "shell_companies_detected": False,
                "confidence_level": "UNKNOWN"
            }

        return {
            "shell_company_analysis": analysis_json,
            "messages": [HumanMessage(content="Shell company analysis complete.")]
        }

    return shell_company_node
