from __future__ import annotations

from typing import Annotated, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode


class ReactState(TypedDict):
    """Internal state of one tool-calling sub-agent."""
    messages: Annotated[list, add_messages]


def build_react_agent(chat_model: BaseChatModel, tools: list[BaseTool]):
    """
    Build the loop every analysis node runs: the LLM asks for tool calls, the tools
    answer, and the loop ends with the first LLM message without a tool call.
    """
    llm = chat_model.bind_tools(tools)

    def llm_node(state: ReactState) -> dict:
        return {"messages": [llm.invoke(state["messages"])]}

    def should_continue(state: ReactState) -> str:
        last_message = state["messages"][-1]
        if isinstance(last_message, AIMessage) and last_message.tool_calls:
            return "tools"
        return END

    graph = StateGraph(ReactState)
    graph.add_node("llm", llm_node)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "llm")
    graph.add_conditional_edges("llm", should_continue, {"tools": "tools", END: END})
    graph.add_edge("tools", "llm")
    return graph.compile()
