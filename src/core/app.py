"""桌面宠物应用主类 — 编排所有子系统."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from src.ai.chat_engine import ChatEngine
from src.ai.memory import ConversationMemory
from src.config import config_manager
from src.core.event_bus import event_bus, EVENT_TICK
from src.core.game_loop import GameLoop
from src.interaction.keyboard_handler import KeyboardHandler
from src.interaction.mouse_handler import PettingDetector
from src.pet.animation import AnimationState
from src.pet.behavior import BehaviorEngine
from src.pet.pet_widget import PetWidget
from src.pet.state import PetState
from src.ui.dialogs import ChatInputDialog
from src.ui.speech_bubble import SpeechBubble
from src.ui.tray_icon import TrayManager
from src.utils.helpers import data_path
from src.utils.logger import logger, setup_logger

AUTO_SAVE_INTERVAL_MS = 30_000


class PetApp:
    """桌面宠物应用主类."""

    def __init__(self, qapp: QApplication):
        self._qapp = qapp
        self._game_loop: GameLoop | None = None
        self._pets: list[PetWidget] = []
        self._behaviors: dict[PetWidget, BehaviorEngine] = {}
        self._states: dict[PetWidget, PetState] = {}
        self._chat_engines: dict[PetWidget, ChatEngine] = {}
        self._bubbles: dict[PetWidget, SpeechBubble] = {}
        self._petting_detectors: dict[PetWidget, PettingDetector] = {}
        self._auto_save_timer: QTimer | None = None
        self._tray: TrayManager | None = None
        self._keyboard: KeyboardHandler | None = None
        self._shutting_down: bool = False

        self._init_logger()
        self._init_config()
        self._init_game_loop()
        self._init_tray()
        self._init_pet()
        self._init_auto_save()
        self._init_keyboard()

        self._qapp.aboutToQuit.connect(self._on_quit)

    # ===== 初始化 =====

    def _init_logger(self) -> None:
        log_dir = Path(__file__).resolve().parent.parent.parent / "logs"
        setup_logger(log_dir=log_dir)
        logger.info("日志系统已初始化")

    def _init_config(self) -> None:
        config_manager.load()
        logger.info("配置已加载")

    def _init_game_loop(self) -> None:
        self._game_loop = GameLoop(fps=30)
        self._game_loop.start()
        event_bus.subscribe(EVENT_TICK, self._on_tick)
        logger.info("游戏主循环已启动")

    def _init_pet(self) -> None:
        name = config_manager.get("pet.name", "小宠")
        self._create_pet(name)

    def _init_auto_save(self) -> None:
        self._auto_save_timer = QTimer(self._qapp)
        self._auto_save_timer.timeout.connect(self._auto_save)
        self._auto_save_timer.start(AUTO_SAVE_INTERVAL_MS)

    def _init_tray(self) -> None:
        if not config_manager.get("system.tray_icon", True):
            return
        callbacks = {
            "toggle_visible": self._toggle_all_visibility,
            "feed": self._feed_all,
            "play": self._play_all,
            "settings": self._open_settings,
            "quit": self.shutdown,
        }
        self._tray = TrayManager(callbacks=callbacks, parent=self._qapp)
        logger.info("系统托盘已创建")

    def _init_keyboard(self) -> None:
        callbacks = {
            "feed": self._feed_all,
            "play": self._play_all,
            "toggle_visible": self._toggle_all_visibility,
            "settings": self._open_settings,
            "quit": self.shutdown,
        }
        self._keyboard = KeyboardHandler(callbacks=callbacks, parent=self._qapp)
        logger.info("键盘快捷键已注册")

    # ===== 宠物生命周期 =====

    def _create_pet(self, name: str) -> PetWidget:
        # 状态
        state = PetState()
        state.load()

        # 对话记忆
        memory = ConversationMemory()
        memory.load()

        # 聊天引擎
        chat = ChatEngine(memory=memory)
        chat.load_memory()

        # 宠物部件
        widget = PetWidget(name)
        widget.bind_state(state)

        # 加载自定义皮肤
        skin = config_manager.get("pet.skin", "default")
        if skin != "default":
            skin_path = data_path(f"skins/{skin}")
            if skin_path.exists():
                scale = config_manager.get("pet.scale", 1.0)
                target_size = int(128 * scale)
                loaded = widget.set_skin(skin_path, target_size=target_size)
                logger.info(f"皮肤 '{skin}' 加载了 {loaded} 张图片 (size={target_size})")
                # 同步托盘图标为皮肤图片
                if self._tray and loaded > 0:
                    idle_sprite = widget.sprite_set.get(
                        widget.direction, widget.animation.state)
                    if idle_sprite and idle_sprite.current_frame:
                        self._tray.update_icon_from_pixmap(idle_sprite.current_frame)

        widget.show()

        # 自主行为
        behavior = BehaviorEngine(widget)
        widget.bind_behavior(behavior)

        # 对话气泡
        bubble = SpeechBubble()
        bubble.dismissed.connect(lambda w=widget: self._on_bubble_dismissed(w))

        # 抚摸检测
        detector = PettingDetector(widget)
        detector.petted.connect(lambda w=widget: self._on_petted(w))

        # 连接点击 → 对话
        widget.clicked.connect(lambda w=widget: self._on_pet_clicked(w))

        # 连接退出请求
        widget.quit_requested.connect(self.shutdown)

        # 连接主动搭话
        behavior.want_to_talk.connect(lambda msg, w=widget: self._on_proactive_talk(w, msg))

        # 连接聊天信号 → 气泡
        chat.typing_started.connect(lambda w=widget: self._on_typing(w))
        chat.response_ready.connect(lambda text, w=widget: self._on_response(w, text))
        chat.error_occurred.connect(lambda err, w=widget: self._on_chat_error(w, err))

        # 注册
        self._pets.append(widget)
        self._behaviors[widget] = behavior
        self._states[widget] = state
        self._chat_engines[widget] = chat
        self._bubbles[widget] = bubble
        self._petting_detectors[widget] = detector

        logger.info(f"宠物 '{name}' 已创建 (mood={state.mood.value})")
        return widget

    def add_pet(self, name: str | None = None) -> PetWidget:
        pet_name = name or config_manager.get("pet.name", "小宠")
        return self._create_pet(pet_name)

    # ===== 主循环 tick =====

    def _on_tick(self, dt: float) -> None:
        for pet in self._pets:
            pet.update_all(dt)
            bh = self._behaviors.get(pet)
            if bh:
                bh.update(dt)
            bubble = self._bubbles.get(pet)
            if bubble and bubble.isVisible():
                bubble.move_near(pet)

    # ===== 对话事件 =====

    def _on_pet_clicked(self, pet: PetWidget) -> None:
        chat = self._chat_engines.get(pet)
        if chat is None:
            return

        state = pet.state
        if state:
            mood = state.mood.value
            mood_text = {"happy": "开心", "sad": "难过",
                         "angry": "气鼓鼓", "neutral": ""}.get(mood, "")
        else:
            mood_text = ""

        user_msg, ok = ChatInputDialog.get_text(pet.name, parent=pet)
        if ok and user_msg:
            pass  # 使用用户输入
        elif mood_text:
            user_msg = f"(主人{mood_text}地点了我一下)"
        else:
            user_msg = "(主人点了我一下)"

        logger.info(f"触发对话: pet={pet.name}")
        chat.chat_async(user_msg)

    def _on_proactive_talk(self, pet: PetWidget, message: str) -> None:
        """宠物主动搭话."""
        chat = self._chat_engines.get(pet)
        if chat is None:
            return
        logger.info(f"宠物主动搭话: pet={pet.name}, msg='{message}'")
        # 把宠物的心里话作为 user message 发给 AI，让它生成回复
        state = pet.state
        mood = state.mood.value if state else "neutral"
        context = f"(宠物{mood}地自言自语: '{message}'，主人还没回应)"
        chat.chat_async(context)

    def _on_typing(self, pet: PetWidget) -> None:
        bubble = self._bubbles.get(pet)
        if bubble:
            bubble.show_typing(anchor=pet)

    def _on_response(self, pet: PetWidget, text: str) -> None:
        bubble = self._bubbles.get(pet)
        if bubble:
            bubble.show_text(text, anchor=pet, duration_ms=8000)

    def _on_chat_error(self, pet: PetWidget, error: str) -> None:
        bubble = self._bubbles.get(pet)
        if bubble:
            bubble.show_text(f"(AI 出小差了: {error})", anchor=pet, duration_ms=4000)

    def _on_bubble_dismissed(self, pet: PetWidget) -> None:
        pass

    # ===== 抚摸检测 =====

    def _on_petted(self, pet: PetWidget) -> None:
        """鼠标滑动抚摸触发."""
        if pet.state:
            pet.state.stroke(amount=5)  # 轻抚 +5 亲密度
        pet.play_interaction(AnimationState.HAPPY, duration_ms=1500)
        logger.debug(f"宠物 '{pet.name}' 被抚摸")

    # ===== 全局操作 =====

    def _feed_all(self) -> None:
        for pet in self._pets:
            pet.feed_pet()
        if self._tray:
            self._tray.show_message("喂食", "宠物们都吃饱了~")

    def _play_all(self) -> None:
        for pet in self._pets:
            pet.play_pet()
        if self._tray:
            self._tray.show_message("玩耍", "来一起玩吧！")

    def _toggle_all_visibility(self) -> None:
        for pet in self._pets:
            pet.setVisible(not pet.isVisible())

    def _open_settings(self) -> None:
        logger.info("打开设置窗口 (Phase 5)")

    # ===== 保存 =====

    def _auto_save(self) -> None:
        for pet, state in self._states.items():
            if state.dirty:
                state.save()
        for _pet, chat in self._chat_engines.items():
            chat.save_memory()

    def _on_quit(self) -> None:
        logger.info("正在保存状态...")
        for _pet, state in self._states.items():
            state.save()
        for _pet, chat in self._chat_engines.items():
            chat.save_memory()
        config_manager.save()
        logger.info("应用已关闭")

    # ===== 运行 =====

    def run(self) -> int:
        logger.info("应用启动")
        return self._qapp.exec()

    def shutdown(self) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        logger.info("应用正在关闭...")

        # 断开 aboutToQuit 防止 _on_quit 被重复调用
        try:
            self._qapp.aboutToQuit.disconnect(self._on_quit)
        except Exception:
            pass

        if self._game_loop:
            self._game_loop.stop()
        if self._auto_save_timer:
            self._auto_save_timer.stop()
        if self._keyboard:
            self._keyboard.unregister_all()
        self._on_quit()
        for pet in self._pets:
            chat = self._chat_engines.get(pet)
            if chat:
                chat.cleanup()
            bubble = self._bubbles.get(pet)
            if bubble:
                bubble.cleanup()
        for w in self._pets:
            w.close()
        event_bus.clear()

        # 退出 Qt 事件循环
        self._qapp.quit()

    # ===== 属性 =====

    @property
    def qapp(self) -> QApplication:
        return self._qapp

    @property
    def game_loop(self) -> GameLoop | None:
        return self._game_loop

    @property
    def pets(self) -> list[PetWidget]:
        return self._pets


__all__ = ["PetApp"]
