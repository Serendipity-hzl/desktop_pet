"""本地模型适配器 — Ollama / 兼容 OpenAI 接口的本地服务."""

from __future__ import annotations

import json

import requests

from src.ai.llm_adapter import BaseLLMAdapter, LLMConfig, LLMResponse
from src.utils.logger import logger

DEFAULT_OLLAMA_URL = "http://localhost:11434/v1"


class LocalAdapter(BaseLLMAdapter):
    """本地模型适配器.

    默认连接 Ollama 的 OpenAI 兼容端点 (http://localhost:11434/v1)。
    也可通过 base_url 配置其他本地推理服务。
    """

    def __init__(self, config: LLMConfig):
        super().__init__(config)
        if not config.base_url:
            config.base_url = DEFAULT_OLLAMA_URL
        self._endpoint = f"{config.base_url.rstrip('/')}/chat/completions"
        self._session = requests.Session()
        self._session.headers.update({"Content-Type": "application/json"})

    @property
    def provider_name(self) -> str:
        return "local"

    def chat(self, messages: list[dict[str, str]]) -> LLMResponse:
        """调用本地模型 API (Ollama OpenAI 兼容端点)."""
        payload = {
            "model": self._config.model,
            "messages": messages,
            "temperature": self._config.temperature,
            "max_tokens": self._config.max_tokens,
        }
        # 合并 extra 配置
        payload.update(self._config.extra)

        try:
            resp = self._session.post(
                self._endpoint,
                data=json.dumps(payload),
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()

            choice = data["choices"][0]
            usage_raw = data.get("usage", None)
            usage = None
            if usage_raw:
                usage = {
                    "prompt_tokens": usage_raw.get("prompt_tokens", 0),
                    "completion_tokens": usage_raw.get("completion_tokens", 0),
                    "total_tokens": usage_raw.get("total_tokens", 0),
                }

            return LLMResponse(
                content=choice["message"].get("content", "") or "",
                model=data.get("model", self._config.model),
                finish_reason=choice.get("finish_reason", "stop"),
                usage=usage,
            )
        except requests.exceptions.ConnectionError:
            logger.warning("无法连接本地模型服务，请确认 Ollama 已启动")
            return LLMResponse(
                content="(本地模型未启动，请先运行 Ollama 或检查连接)",
                model="local",
            )
        except Exception as e:
            logger.error(f"本地模型调用失败: {e}")
            return LLMResponse(content=f"(本地模型出错: {e})", model="error")


__all__ = ["LocalAdapter"]
