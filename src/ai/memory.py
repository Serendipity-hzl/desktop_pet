"""对话记忆系统 — 上下文窗口管理 + 持久化."""

from __future__ import annotations

from pathlib import Path

from src.utils.helpers import data_path
from src.utils.storage import read_json, write_json
from src.utils.logger import logger


class ConversationMemory:
    """对话记忆 — 管理消息历史、控制上下文窗口长度.

    特性:
    - 保留最近 N 条消息 (默认 40，约 20 轮对话)
    - 支持 system prompt 固定在首位
    - JSON 持久化
    """

    DEFAULT_MAX_MESSAGES = 40

    def __init__(self, max_messages: int = DEFAULT_MAX_MESSAGES):
        self._messages: list[dict[str, str]] = []
        self._max_messages = max_messages

    # ---- 消息操作 ----

    def add(self, role: str, content: str) -> None:
        """添加一条消息."""
        self._messages.append({"role": role, "content": content})
        self._trim()

    def add_user(self, content: str) -> None:
        self.add("user", content)

    def add_assistant(self, content: str) -> None:
        self.add("assistant", content)

    def add_system(self, content: str) -> None:
        """设置 system prompt — 始终放在第一条."""
        # 移除已有的 system 消息
        self._messages = [m for m in self._messages if m["role"] != "system"]
        self._messages.insert(0, {"role": "system", "content": content})

    def get_messages(self) -> list[dict[str, str]]:
        """获取当前消息列表（不含 system prompt)."""
        return [
            m for m in self._messages
            if m["role"] in ("user", "assistant")
        ]

    def get_context(self) -> list[dict[str, str]]:
        """获取完整上下文（含 system prompt），用于发给 LLM."""
        return list(self._messages)

    def _trim(self) -> None:
        """裁剪消息历史 — system prompt 不计入限制."""
        system_msgs = [m for m in self._messages if m["role"] == "system"]
        other_msgs = [m for m in self._messages if m["role"] != "system"]
        if len(other_msgs) > self._max_messages:
            trimmed = other_msgs[-self._max_messages:]
            self._messages = system_msgs + trimmed
            logger.debug(f"对话历史裁剪: {len(other_msgs)} → {len(trimmed)}")

    def clear(self) -> None:
        """清空对话历史（保留 system prompt)."""
        system_msgs = [m for m in self._messages if m["role"] == "system"]
        self._messages = system_msgs

    def estimated_tokens(self) -> int:
        """粗略估算 token 数 (1 汉字 ≈ 1.5 tokens, 1 英文单词 ≈ 1.3 tokens)."""
        total = 0
        for m in self._messages:
            content = m["content"]
            # 简单估算：中文按字符数×0.8，英文按空格分词
            chinese_chars = sum(1 for c in content if '一' <= c <= '鿿')
            english_words = len(content.split()) - chinese_chars // 2
            total += int(chinese_chars * 1.5 + max(0, english_words) * 1.3)
        return total

    # ---- 持久化 ----

    def save(self, filepath: Path | None = None) -> None:
        fp = filepath or data_path("memory.json")
        data = {
            "messages": self._messages,
            "max_messages": self._max_messages,
        }
        write_json(fp, data)

    def load(self, filepath: Path | None = None) -> None:
        fp = filepath or data_path("memory.json")
        data = read_json(fp)
        if data and "messages" in data:
            self._messages = data["messages"]
            self._max_messages = data.get("max_messages", self._max_messages)
            self._trim()

    # ---- 属性 ----

    @property
    def message_count(self) -> int:
        return len([m for m in self._messages if m["role"] != "system"])

    @property
    def max_messages(self) -> int:
        return self._max_messages

    @max_messages.setter
    def max_messages(self, value: int) -> None:
        self._max_messages = max(2, value)
        self._trim()


__all__ = ["ConversationMemory"]
