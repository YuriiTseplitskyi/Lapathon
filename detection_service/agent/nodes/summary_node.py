from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from agent.config import AgentConfig
from agent.json_output import parse_json_from_text
from agent.llm import create_chat_model
from agent.prompts import CORRUPTION_SUMMARY_PROMPT
from agent.state import CorruptionAgentState

# Characters of each section that reach the summary prompt
MAX_SECTION_CHARS = 2000


def format_sections(sections: dict[str, Any]) -> str:
    """
    Format the results of the previous nodes for the summary prompt. Every section is cut
    on its own, so a large family tree cannot push the findings out of the prompt.
    """
    return "\n\n".join(
        f"{name}:\n{json.dumps(value, ensure_ascii=False, indent=2)[:MAX_SECTION_CHARS]}"
        for name, value in sections.items()
    )


def create_summary_node(cfg: AgentConfig) -> Callable[[CorruptionAgentState], dict[str, Any]]:
    """
    Create a summary node that consolidates corruption pattern findings into Ukrainian summaries.

    The node reads previous analysis outputs and returns a JSON object where each corruption
    pattern name is the key and the formatted summary text is the value.
    """

    llm = create_chat_model(cfg)

    def summary_node(state: CorruptionAgentState) -> dict[str, Any]:
        income_assets_analysis = state.get("income_assets_analysis") or {}
        proxy_ownership_analysis = state.get("proxy_ownership_analysis") or {}
        shell_company_analysis = state.get("shell_company_analysis") or {}
        family_relationships = state.get("family_relationships") or {}
        target_query = state.get("target_person_query", "")

        system_message = SystemMessage(content=CORRUPTION_SUMMARY_PROMPT)
        context_payload = {
            "target_person_query": target_query,
            "family_relationships": family_relationships,
            "income_assets_analysis": income_assets_analysis,
            "proxy_ownership_analysis": proxy_ownership_analysis,
            "shell_company_analysis": shell_company_analysis,
        }

        user_message = HumanMessage(
            content=(
                "Зроби підсумкові резюме по схемах для цього розслідування.\n\n"
                "Дані для узагальнення (JSON):\n"
                f"{format_sections(context_payload)}"
            )
        )

        response = llm.invoke([system_message, user_message])
        summary_text = response.content if hasattr(response, "content") else str(response)

        try:
            summary_json = parse_json_from_text(summary_text)
        except Exception as e:
            error_summary = (
                "Оцінка: ризик корупційної причетності — даних недостатньо\n"
                f"Опис схеми: не вдалося сформувати резюме (помилка парсингу: {e}).\n"
                "Головний підозрюваний: даних недостатньо\n"
                f"Ключові особи: даних недостатньо. Сира відповідь: {summary_text[:300]}"
            )
            summary_json = {
                "income_vs_assets": error_summary,
                "proxy_ownership": error_summary,
                "shell_company": error_summary,
            }

        return {
            "corruption_summary": summary_json,
            "messages": [HumanMessage(content="Підсумкові резюме по схемах сформовано.")],
        }

    return summary_node
