"""Stand-in for the LLM: sends prepared queries and gives prepared answers."""
from __future__ import annotations

import ast
import re
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from agent import prompts
from demo import answers
from demo.graph_stand_in import (
    ASSET_COUNT, BIRTHS, INCOME, PAYERS, PERSONS, PROPERTY, VEHICLES,
)

# System prompt of a node -> the rounds of queries it sends, then its final answer
SCRIPT: dict[str, tuple[list[list[str]], str]] = {
    prompts.FAMILY_RELATIONSHIP_BUILDER_PROMPT: ([[PERSONS], [BIRTHS]], answers.FAMILY),
    prompts.INCOME_ASSETS_ANALYZER_PROMPT: ([[INCOME, PROPERTY, VEHICLES]], answers.INCOME_ASSETS),
    prompts.PROXY_OWNERSHIP_ANALYZER_PROMPT: ([[ASSET_COUNT], [INCOME]], answers.PROXY_OWNERSHIP),
    prompts.SHELL_COMPANY_ANALYZER_PROMPT: ([[PAYERS]], answers.SHELL_COMPANY),
    prompts.CORRUPTION_SUMMARY_PROMPT: ([], answers.SUMMARY),
}


class ScriptedChatModel(BaseChatModel):
    """
    A LangChain chat model without a model behind it. It recognises the node by its system
    prompt, asks for that node's queries round by round and then returns the prepared answer.
    It analyses nothing.
    """

    @property
    def _llm_type(self) -> str:
        return "scripted-stand-in"

    def bind_tools(self, tools: Any, **kwargs: Any) -> ScriptedChatModel:
        return self

    def _generate(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any
    ) -> ChatResult:
        rounds, answer = SCRIPT[messages[0].content]

        for message in messages:
            if isinstance(message, ToolMessage) and '"error"' in message.content:
                raise RuntimeError(f"The script expects every query to succeed: {message.content}")

        done = sum(isinstance(m, AIMessage) for m in messages)
        if done == len(rounds):
            reply = AIMessage(content=answer)
        else:
            ids = _person_ids(messages[1].content)
            reply = AIMessage(content="", tool_calls=[
                {
                    "name": "search_graph_db",
                    "args": {"query": query.replace("{ids}", ids)},
                    "id": f"call-{done}-{i}",
                }
                for i, query in enumerate(rounds[done])
            ])
        return ChatResult(generations=[ChatGeneration(message=reply)])


def _person_ids(prompt: str) -> str:
    """The list of person IDs that the node put into its prompt, as a Cypher list."""
    match = re.search(r"person_ids to analyze: (\[.*?\])", prompt)
    return repr(ast.literal_eval(match.group(1))) if match else "[]"
