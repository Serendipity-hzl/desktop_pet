"""LLM 适配层 — 抽象基类 + 工厂."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class LLMResponse:
    """LLM 返回的统一响应."""
    content: str
    model: str = ""
    finish_reason: str = "stop"
    usage: dict | None = None


@dataclass
class LLMConfig:
    """LLM 调用参数."""
    model: str = "gpt-4o-mini"
    temperature: float = 0.8
    max_tokens: int = 256
    api_key: str = ""
    base_url: str = ""
    extra: dict = field(default_factory=dict)


class BaseLLMAdapter(ABC):
    """LLM 适配器抽象基类 — 定义统一接口.

    所有 LLM 提供商（OpenAI、Ollama、Claude 等）都实现此接口，
    方便 ChatEngine 无差别切换。
    """

    def __init__(self, config: LLMConfig):
        self._config = config

    @abstractmethod
    def chat(self, messages: list[dict[str, str]]) -> LLMResponse:
        """同步发送对话，返回 LLMResponse."""
        ...

    @property
    def config(self) -> LLMConfig:
        return self._config

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...


def create_adapter(provider: str, config: LLMConfig) -> BaseLLMAdapter:
    """工厂 — 根据 provider 名称创建对应的适配器.

    Args:
        provider: "openai" | "local" | "ollama"
        config: LLM 配置参数
    """
    if provider == "openai":
        from src.ai.openai_adapter import OpenAIAdapter
        return OpenAIAdapter(config)
    elif provider in ("local", "ollama"):
        from src.ai.local_adapter import LocalAdapter
        return LocalAdapter(config)
    else:
        raise ValueError(f"未知的 LLM provider: {provider}")


__all__ = ["BaseLLMAdapter", "LLMResponse", "LLMConfig", "create_adapter"]
