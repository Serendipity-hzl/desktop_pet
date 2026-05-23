"""AI 对话引擎 — 上下文管理 + LLM 调度 + 角色人设."""

from __future__ import annotations

from PySide6.QtCore import QObject, QThread, Signal

from src.ai.llm_adapter import BaseLLMAdapter, LLMConfig, LLMResponse, create_adapter
from src.ai.memory import ConversationMemory
from src.config import config_manager
from src.utils.logger import logger


class ChatWorker(QObject):
    """在后台线程中调用 LLM API 的工作器."""

    finished = Signal(object)  # LLMResponse

    def __init__(self, adapter: BaseLLMAdapter, messages: list[dict[str, str]],
                 parent: QObject | None = None):
        super().__init__(parent)
        self._adapter = adapter
        self._messages = messages

    def run(self) -> None:
        response = self._adapter.chat(self._messages)
        self.finished.emit(response)


class ChatEngine(QObject):
    """AI 对话引擎 — 管理一次对话会话.

    职责:
    - 持有角色人设 (persona) 作为 system prompt
    - 管理对话上下文 (ConversationMemory)
    - 委托 LLM 适配器进行实际推理
    - 通过 QThread 实现非阻塞对话
    """

    # 信号
    typing_started = Signal()
    response_ready = Signal(str)   # 回复文本
    error_occurred = Signal(str)   # 错误信息

    def __init__(self, persona: str | None = None,
                 memory: ConversationMemory | None = None,
                 parent: QObject | None = None):
        super().__init__(parent)
        self._persona = persona or self._default_persona()
        self._memory = memory or ConversationMemory()
        self._adapter: BaseLLMAdapter | None = None
        self._thread: QThread | None = None
        self._worker: ChatWorker | None = None

        self._init_adapter()
        self._memory.add_system(self._persona)

    # ---- 初始化 ----

    def _default_persona(self) -> str:
        return config_manager.get(
            "ai.persona",
            "你是一只可爱的桌面宠物，性格活泼开朗。用简短可爱的语气回复，偶尔加些颜文字。回复控制在1-2句话。",
        )

    def _init_adapter(self) -> None:
        try:
            provider = config_manager.get("ai.provider", "openai")
            llm_config = LLMConfig(
                model=config_manager.get("ai.model", "gpt-4o-mini"),
                temperature=config_manager.get("ai.temperature", 0.8),
                max_tokens=config_manager.get("ai.max_tokens", 256),
                api_key=config_manager.get("ai.api_key", ""),
                base_url=config_manager.get("ai.base_url", ""),
            )
            self._adapter = create_adapter(provider, llm_config)
            logger.info(f"对话引擎初始化: provider={provider}, model={llm_config.model}")
        except Exception as e:
            logger.warning(f"AI 适配器初始化失败: {e}，对话功能暂不可用")
            self._adapter = None

    # ---- 对话 ----

    def chat(self, user_message: str) -> str:
        """同步对话 — 会阻塞 UI，仅用于测试."""
        if self._adapter is None:
            return "(对话引擎未初始化)"

        self._memory.add_user(user_message)
        messages = self._memory.get_context()
        response = self._adapter.chat(messages)
        self._memory.add_assistant(response.content)
        return response.content

    def chat_async(self, user_message: str) -> None:
        """异步对话 — 后台线程执行，通过信号返回结果.

        流程:
        1. 发送 typing_started 信号
        2. 在 QThread 中调用 LLM API
        3. 完成后发送 response_ready(content) 信号
        """
        if self._adapter is None:
            self.error_occurred.emit("对话引擎未初始化")
            return

        # 清理上一次的线程
        self._cleanup_thread()

        self._memory.add_user(user_message)
        messages = self._memory.get_context()

        self.typing_started.emit()
        logger.debug(f"开始对话: '{user_message[:30]}...'")

        # 创建工作线程
        self._thread = QThread()
        self._worker = ChatWorker(self._adapter, messages)

        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_response)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(lambda: setattr(self, '_thread', None))

        self._thread.start()

    def _on_response(self, response: LLMResponse) -> None:
        """LLM 返回后的回调（在主线程执行）."""
        text = response.content.strip() if response.content else "(宠物没有说话...)"

        # 出错不计入记忆
        if response.model != "error":
            self._memory.add_assistant(text)
        else:
            logger.warning(f"LLM 返回错误: {text}")

        self.response_ready.emit(text)
        logger.debug(f"对话完成: '{text[:40]}...'")

    def _cleanup_thread(self) -> None:
        if self._thread is not None:
            old_thread = self._thread
            old_worker = self._worker
            # 断开旧信号，防止 stale 回调
            if old_worker:
                old_worker.finished.disconnect()
            if old_thread.isRunning():
                old_thread.quit()
                if not old_thread.wait(3000):
                    old_thread.terminate()
                    old_thread.wait(3000)
            old_thread.deleteLater()
            if old_worker:
                old_worker.deleteLater()
            self._thread = None
            self._worker = None

    # ---- 上下文管理 ----

    def reset_context(self) -> None:
        """重置对话上下文 (保留人设)."""
        self._memory.clear()
        self._memory.add_system(self._persona)
        logger.info("对话上下文已重置")

    def save_memory(self) -> None:
        self._memory.save()

    def load_memory(self) -> None:
        self._memory.load()
        # 确保 system prompt 存在
        if not any(m["role"] == "system" for m in self._memory.get_context()):
            self._memory.add_system(self._persona)

    # ---- 属性 ----

    @property
    def persona(self) -> str:
        return self._persona

    @persona.setter
    def persona(self, value: str) -> None:
        self._persona = value
        self._memory.add_system(value)

    @property
    def memory(self) -> ConversationMemory:
        return self._memory

    @property
    def adapter(self) -> BaseLLMAdapter | None:
        return self._adapter

    def cleanup(self) -> None:
        self._cleanup_thread()


__all__ = ["ChatEngine", "ChatWorker"]
