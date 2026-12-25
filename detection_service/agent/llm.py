from __future__ import annotations

from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

from agent.config import AgentConfig


def create_chat_model(cfg: AgentConfig) -> BaseChatModel:
    """Return the chat model of the config, or build one from its settings."""
    if cfg.chat_model is not None:
        return cfg.chat_model

    if cfg.agent_type == "openai":
        return ChatOpenAI(
            model=cfg.openai_model_name,
            api_key=cfg.openai_api_key,
            temperature=cfg.temperature,
        )
    if cfg.agent_type == "lapa":
        if not cfg.base_url:
            raise ValueError("AGENT_TYPE=lapa needs BASE_URL")
        return ChatOpenAI(
            model=cfg.lapa_model_name,
            api_key=cfg.lapa_api_key,
            base_url=cfg.base_url,
            temperature=cfg.temperature,
        )
    raise ValueError(f"Unknown AGENT_TYPE: {cfg.agent_type!r} (use 'openai' or 'lapa')")
