"""OpenAI API 适配器."""

from __future__ import annotations

import httpx
from openai import OpenAI

from src.ai.llm_adapter import BaseLLMAdapter, LLMConfig, LLMResponse
from src.utils.logger import logger


class OpenAIAdapter(BaseLLMAdapter):
    """OpenAI (及兼容 API) 适配器.

    支持 OpenAI 官方 API 及任何兼容 OpenAI 接口的服务
    （如 vLLM、LocalAI、DeepSeek 等）。
    """

    def __init__(self, config: LLMConfig):
        super().__init__(config)
        client_kwargs: dict = {}
        if config.api_key:
            client_kwargs["api_key"] = config.api_key
        if config.base_url:
            client_kwargs["base_url"] = config.base_url
        # 禁用系统代理检测 (trust_env=False)，避免 Windows 系统代理干扰 TLS 连接
        client_kwargs["http_client"] = httpx.Client(trust_env=False)
        self._client = OpenAI(**client_kwargs)

    @property
    def provider_name(self) -> str:
        return "openai"

    def chat(self, messages: list[dict[str, str]]) -> LLMResponse:
        """调用 OpenAI Chat Completions API."""
        try:
            response = self._client.chat.completions.create(
                model=self._config.model,
                messages=messages,
                temperature=self._config.temperature,
                max_tokens=self._config.max_tokens,
            )
            choice = response.choices[0]
            usage = None
            if response.usage:
                usage = {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens,
                }

            return LLMResponse(
                content=choice.message.content or "",
                model=response.model,
                finish_reason=choice.finish_reason or "stop",
                usage=usage,
            )
        except Exception as e:
            logger.error(f"OpenAI API 调用失败: {e}")
            return LLMResponse(content=f"(AI 暂时无法回应: {e})", model="error")


__all__ = ["OpenAIAdapter"]
