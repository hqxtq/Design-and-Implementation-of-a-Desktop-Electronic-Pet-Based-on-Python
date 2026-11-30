"""桌宠主窗口：窗口、状态机、行为规则、存档。"""

from __future__ import annotations

import math
import os
import random
import time
from functools import partial
from pathlib import Path

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    Property,
    QPropertyAnimation,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QIcon,
    QMovie,
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
    QWidget,
)

from PySide6.QtWidgets import QLabel
from .assets import UI_ACC_RATIO, app_icon, ui_asset
from .bag import BagWindow
from .characters import (
    Character,
    build_character_gif,
    load_characters,
    normalize_sprite_source,
    save_characters,
)
from .config import (
    _env_scale,
    _read_json,
    _write_json,
    is_autostart_on,
    load_config,
    save_config,
    set_autostart,
    stats_path,
)
from .constants import (
    ACTION_PHASES,
    ACTION_TOTAL,
    AFFECTION_PER_LEVEL,
    APP_NAME,
    APP_VERSION,
    BATHE_FULL,
    BATHE_LINES,
    CLICK_LINES,
    DIRTY_LINES,
    DISCARD_LINES,
    DIZZY_LINES,
    DRAG_LINES,
    EAT_LINES,
    EMPTY_BAG,
    EMPTY_TOY,
    EQUIP_LINES,
    FEED_FULL,
    FOCUS_LINES,
    GIFT_LINES,
    IDLE_LINES,
    LEVEL_COIN_BONUS,
    LOVE_LINES,
    NAME_MAX,
    PANEL_UI_SCALES,
    PET_LINES,
    PLAY_LINES,
    PLAY_TIRED,
    POOR_LINES,
    REPLY_DIRTY,
    REPLY_HAPPY,
    REPLY_HUNGRY,
    REPLY_SAD,
    REPLY_TIRED,
    REPLY_WORK,
    REST_LINES,
    SAD_LINES,
    STAT_KEYS,
    STAT_MAX,
    TIRED_LINES,
    UNEQUIP_LINES,
    WAKE_LINES,
    WORK_COIN_MAX,
    WORK_COIN_MIN,
    WORK_ENERGY_COST,
    WORK_FATIGUE,
    WORK_HUNGER_COST,
    WORK_LEVEL_BONUS,
    WORK_LINES,
    WORK_MOOD_COST,
    WORK_MOOD_REQ,
    WORK_ROUND_SEC,
    _SCALE_STEPS,
    _nearest_step,
)
from .content import (
    ACCESSORY_DRAW,
    ACHIEVEMENTS,
    CHECKIN_REWARDS,
    DAILY_ALL_BONUS,
    DAILY_TASKS,
    SHOP_ITEMS,
)
from .dialogs import CharacterChooser, SettingsDialog, TextEditorDialog
from .game import GameData
from .panel import MainPanel
from .sprite import PetSprite
from .stats import PetStats
from .texts import load_texts
from .theme import PALETTES, STYLES, theme_current, theme_set
from .widgets import Bubble


class Pet(QWidget):
    """透明置顶的桌宠窗口。"""

    statsChanged = Signal()
    gameChanged = Signal()
    accessoryChanged = Signal()
    motionChanged = Signal()
    wanderChanged = Signal()
    actionsChanged = Signal()
    themeChanged = Signal()
    speedsChanged = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.cfg = load_config()

        self.scale = float(self.cfg.get("scale", _env_scale))

        # 角色：决定用哪套形象（也决定默认昵称）
        self.characters = load_characters()
        env_gif = os.environ.get("DESHPET_GIF")
        if env_gif:
            self.gif_path = Path(env_gif)
        else:
            saved_cid = self.cfg.get("character")
            if isinstance(saved_cid, str):
                self.characters.current = saved_cid
            self.gif_path = Path(self.characters.cur.gif)
        # 名字规则：
        #  · config 里有玩家自己改过的昵称 → 一直用它（跨角色通用，不会被切换顶掉）
        #  · 没改过 → 用当前角色的默认名
        # 角色记录里的 name 只表示"这个角色自己的名字"，不存玩家昵称，
        # 否则角色列表会显示成一堆玩家昵称。
        cur = self.characters.cur
        saved_name = str(self.cfg.get("name") or "").strip()
        if saved_name and saved_name != cur.default_name:
            self._name_custom = True
            self.name = saved_name
        else:
            self._name_custom = False
            self.name = cur.default_name
            if str(self.cfg.get("name") or "") != self.name:
                self.cfg["name"] = self.name
                save_config(self.cfg)
        cur.name_custom = self._name_custom
        self._last_default_name = cur.default_name

        # 数值与存档
        fresh = os.environ.get("DESHPET_RESET") == "1"
        saved = {} if fresh else _read_json(stats_path())
        self.stats = PetStats()
        self.game = GameData()
        self.stats.load(saved)
        self.game.load(saved)
        self.stats.offline(self.game.rate_bonus)
        self.game.roll_daily()

        # 自定义台词
        self.texts = load_texts()

        # 主题：风格 × 配色（要在建面板之前设定，QSS 才会用上）
        theme_set(
            str(self.cfg.get("style") or "soft"),
            str(self.cfg.get("palette") or "dream"),
        )

        # 外观开关：柔光光晕已移除，只剩呼吸起伏与自动游走
        self.motion_enabled = (
            self.cfg.get("motion", True) is not False
            and os.environ.get("DESHPET_NO_MOTION") != "1"
        )
        self.wander_enabled = (
            self.cfg.get("wander", True) is not False
            and os.environ.get("DESHPET_NO_WANDER") != "1"
        )

        self.working = False
        self.resting = False
        self.pomodoro_mode = False
        self.focus_phase = True
        self._quitting = False  # 退出幂等标记
        self._movie_paused = False
        self._squash = 0.0  # 点击时的"压扁"程度（0=正常）

        # ---- 动作风格（纯绘制变换，不移动窗口）----
        self._flip = 1  # 1 正面 / -1 镜像（转身）
        self._flip_scale = 1.0  # 转身过程中的横向压缩 0~1
        self._tilt = 0.0  # 倾斜角度
        self._bob = 0  # 竖直浮动像素
        self._routine_active = False
        self._routine_t0 = 0.0
        self._routine_t = 0.0
        self._routine_phase = 0
        self._routine_switched = False
        self.actions_enabled = self.cfg.get("actions", True) is not False

        # 三个外观行为的速度倍率，以及台词气泡显示时长（秒）
        self.motion_speed = float(self.cfg.get("motion_speed", 1.0) or 1.0)
        self.wander_speed = float(self.cfg.get("wander_speed", 1.0) or 1.0)
        self.actions_speed = float(self.cfg.get("actions_speed", 1.0) or 1.0)
        self.bubble_sec = float(self.cfg.get("bubble_sec", 2.4) or 2.4)
        self.last_reply = "按 Ctrl+O 打开主界面，点「喂食」就能挑吃的啦～"

        self._setup_window()
        self._setup_movie()
        self._setup_state()

        self._bubble = Bubble()
        self._toast = Bubble("toast")
        self._coin_fx = Bubble("coin")
        self._accessories: list[QWidget] = []
        self._build_accessories()
        self.panel = MainPanel(self)
        self.bag_window = BagWindow(self)

        # 拖动状态
        self._drag_offset: QPoint | None = None
        self._drag_moved = 0

        self._restore_geometry()
        if os.environ.get("DESHPET_NO_TRAY") != "1":
            self._setup_tray()
        self._setup_work_ui()
        self._setup_shortcuts()

        self._autosave = QTimer(self)
        self._autosave.setInterval(20000)
        self._autosave.timeout.connect(self.save_stats)
        self._autosave.start()

        # 呼吸起伏：靠移动窗口实现，不靠 GIF 逐帧重画。
        # 这样素材可以只做"轻微摆动"（帧数少、体积小），起伏幅度还能随大小缩放。
        self._breath = QTimer(self)
        self._breath.setInterval(30)  # ≈33fps
        self._breath.timeout.connect(self._motion_tick)
        self._breath.start()
        self._breath_t0 = time.time()

        self._minute_timer = QTimer(self)
        self._minute_timer.setInterval(5000)
        self._minute_timer.timeout.connect(self._tick)
        self._minute_timer.start()

        self._second_timer = QTimer(self)
        self._second_timer.setInterval(1000)
        self._second_timer.timeout.connect(self._second_tick)
        self._second_timer.start()

        if os.environ.get("DESHPET_NO_PANEL") != "1":
            QTimer.singleShot(900, self._welcome)

    def _welcome(self) -> None:
        self.say("我出来啦～按 Ctrl+O 打开主界面")
        self.panel.popup()
        self.checkin(manual=False)

    # ---------------- 构建 ----------------
    def _setup_window(self) -> None:
        icon = app_icon()
        if icon is not None:
            self.setWindowIcon(icon)
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool  # 不占任务栏 / 不进 Alt+Tab
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(f"{APP_NAME} · {self.name}")
        self.setCursor(Qt.OpenHandCursor)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_menu)

    # ---------------- 快捷键 ----------------
    def _setup_shortcuts(self) -> None:
        """一组快捷键，装在 qApp 上，所以哪个窗口有焦点都管用。

        （QShortcut 的 WindowShortcut 只在所属窗口有焦点时生效，
        而宠物/主界面/背包是三个独立窗口，装哪边都会漏。）
        """
        self._shortcuts: dict[tuple, callable] = {
            (Qt.ControlModifier, Qt.Key_O): self.toggle_panel,
            (Qt.ControlModifier, Qt.Key_B): lambda: self.toggle_bag(),
            (Qt.ControlModifier, Qt.Key_Comma): self.open_settings,
            (Qt.ControlModifier, Qt.Key_S): self.open_settings,  # 备选
            (Qt.ControlModifier, Qt.Key_T): self.open_text_editor,
            (Qt.ControlModifier, Qt.Key_R): self.reset_ui_pos,
            (Qt.ControlModifier, Qt.Key_F): self.start_pomodoro,
            (Qt.ControlModifier, Qt.Key_Q): self._quit,
            (Qt.ControlModifier, Qt.Key_Equal): partial(self._nudge_scale, 1),
            (Qt.ControlModifier, Qt.Key_Plus): partial(self._nudge_scale, 1),
            (Qt.ControlModifier, Qt.Key_Minus): partial(self._nudge_scale, -1),
            (Qt.ControlModifier, Qt.Key_0): partial(self.set_scale, 1.0),
            (Qt.ControlModifier, Qt.Key_BracketRight): partial(self._nudge_ui_scale, 1),
            (Qt.ControlModifier, Qt.Key_BracketLeft): partial(self._nudge_ui_scale, -1),
            (Qt.ControlModifier, Qt.Key_1): self.chat,
            (Qt.ControlModifier, Qt.Key_2): self.feed,
            (Qt.ControlModifier, Qt.Key_3): self.play,
            (Qt.ControlModifier, Qt.Key_4): self.toggle_work,
            (Qt.ControlModifier, Qt.Key_5): self.toggle_rest,
            (Qt.ControlModifier, Qt.Key_6): self.bathe,
            (Qt.ControlModifier, Qt.Key_7): lambda: self.checkin(manual=True),
            (Qt.ControlModifier, Qt.Key_M): lambda: self.set_scale(
                _SCALE_STEPS[(_nearest_step(self.scale) + 1) % len(_SCALE_STEPS)]
            ),
        }
        QApplication.instance().installEventFilter(self)

    def eventFilter(self, obj, e) -> bool:  # noqa: N802
        if e.type() == QEvent.KeyPress:
            for (mods, key), fn in self._shortcuts.items():
                if e.key() == key and (e.modifiers() & mods) == mods:
                    fn()
                    return True
        return super().eventFilter(obj, e)

    def _nudge_scale(self, direction: int) -> None:
        """Ctrl+= / Ctrl+- ：在档位之间跳。"""
        idx = _nearest_step(self.scale)
        idx = max(0, min(len(_SCALE_STEPS) - 1, idx + direction))
        self.set_scale(_SCALE_STEPS[idx])

    def _nudge_ui_scale(self, direction: int) -> None:
        """Ctrl+] / Ctrl+[ ：缩放主界面。"""
        cur = self.panel.ui_scale
        idx = min(
            range(len(PANEL_UI_SCALES)), key=lambda i: abs(PANEL_UI_SCALES[i] - cur)
        )
        idx = max(0, min(len(PANEL_UI_SCALES) - 1, idx + direction))
        self.panel.set_ui_scale(PANEL_UI_SCALES[idx])

    def shortcut_help(self) -> str:
        return (
            "快捷键（任意窗口有焦点时都生效）：\n"
            "  Ctrl+O 主界面 / Ctrl+B 背包 / Ctrl+, 设置 / Ctrl+T 台词\n"
            "  Ctrl+= 放大宠物 / Ctrl+- 缩小 / Ctrl+0 恢复 100%\n"
            "  Ctrl+M 循环档位\n"
            "  Ctrl+] 放大界面 / Ctrl+[ 缩小界面\n"
            "  Ctrl+F 专注 25 分 / Ctrl+1 说话 / Ctrl+2 喂食 / Ctrl+3 游玩\n"
            "  Ctrl+4 工作 / Ctrl+5 休息 / Ctrl+6 洗澡 / Ctrl+7 签到\n"
            "  Ctrl+R 重置界面位置 / Ctrl+Q 退出"
        )

    # ---------------- 角色切换 ----------------
    def load_character_asset(self, c: Character, announce: bool = True) -> bool:
        """把某个角色的动图装进 QMovie（切换角色 / 上传新角色都走这里）。"""
        movie = QMovie(str(c.gif))
        if not movie.isValid():
            self.toast(f"角色素材读不出来：{c.gif.name}", 3000)
            return False
        movie.setCacheMode(QMovie.CacheAll)

        old = getattr(self, "movie", None)
        self.movie = movie
        self.gif_path = Path(c.gif)
        self.label.setMovie(movie)
        movie.frameChanged.connect(lambda _=0: self.sprite.update())
        movie.start()
        if old is not None:
            try:
                old.frameChanged.disconnect()
            except (RuntimeError, TypeError):
                pass
            old.stop()

        self._apply_scale()
        self.sprite.raise_()
        self._layout_accessories()
        if hasattr(self, "panel"):
            self.panel.preview.refresh_frame()
            self.panel.sync_preview_scale()
        if announce:
            self.say(f"我是{c.name}，请多指教～", 2600)
        return True

    def switch_character(self, cid: str, announce: bool = True) -> bool:
        c = self.characters.get(cid)
        if c is None or c.id != cid:
            return False
        if c.id == self.characters.current and self.movie.isValid():
            return False
        if not self.load_character_asset(c, announce=announce):
            return False
        self.characters.current = c.id
        # 昵称策略：玩家自己改过昵称就一直用它；没改过才跟着角色的默认名走。
        # （角色是用来换形象的，昵称不该因为换形象而被重置）
        if self._name_custom:
            self.apply_name(self.name, quiet=True)
        else:
            self.apply_name(c.default_name, quiet=True, auto=True)
        self._last_default_name = c.default_name
        self.cfg["character"] = c.id
        save_config(self.cfg)
        save_characters(self.characters)
        self.panel.refresh()
        return True

    def upload_character(self) -> None:
        """选一张自己的图片，转成角色并立即切换过去。"""
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(
            self.panel if self.panel.isVisible() else self,
            "选择宠物图片",
            str(Path.home()),
            "图片文件 (*.png *.webp *.jpg *.jpeg *.bmp *.gif)",
        )
        if not path:
            return
        self.add_character_from_file(Path(path))

    def add_character_from_file(
        self, path: Path, name: str | None = None
    ) -> Character | None:
        """把一张图片做成角色并切换过去（不弹文件框，便于测试/脚本调用）。

        name 给 None 时会弹输入框问名字。
        """
        from PySide6.QtWidgets import QInputDialog

        src = Path(path)
        if not src.exists():
            self.toast("找不到这个图片文件", 2500)
            return None
        try:
            self.characters.custom_dir.mkdir(parents=True, exist_ok=True)
            stamp = int(time.time() * 1000)
            keep_src = self.characters.custom_dir / f"custom_{stamp}.png"
            keep_gif = self.characters.custom_dir / f"custom_{stamp}.gif"
            # 规范化后直接写进自定义目录（不污染用户图片所在目录）
            normalize_sprite_source(src, keep_src)
        except Exception as ex:  # noqa: BLE001
            self.toast(f"图片读取失败：{type(ex).__name__}", 3000)
            return None

        self.toast("正在生成角色，请稍候…", 1500)
        QApplication.processEvents()
        try:
            build_character_gif(keep_src, keep_gif)
        except Exception as ex:  # noqa: BLE001
            self.toast(f"生成失败：{type(ex).__name__}", 3000)
            return None

        default_name = src.stem[:NAME_MAX] or "新角色"
        if name is None:
            name, ok = QInputDialog.getText(
                self.panel if self.panel.isVisible() else self,
                "给新角色起名",
                "名字：",
                QLineEdit.Normal,
                default_name,
            )
            if not ok:
                return None
        final_name = (name or default_name).strip()[:NAME_MAX] or default_name
        # default_name 用文件名：以后把昵称改回默认值，它又会跟着角色走。
        # NAME_MAX 会截断长文件名，这里做一次显式说明。
        c = self.characters.add(
            final_name, keep_gif, default_name=default_name, source=keep_src
        )
        # 玩家人为起了名 → 算"改过"；没弹框（名字=文件名）→ 跟着角色走
        c.name_custom = bool(name and name.strip() and name.strip() != default_name)
        save_characters(self.characters)
        self.switch_character(c.id, announce=False)
        self.toast(f"已添加角色「{c.name}」并切换过去", 3000)
        if hasattr(self, "panel"):
            self.panel.set_log(f"新角色「{c.name}」已加入，可在设置里随时切换")
        return c

    def delete_character(self, cid: str) -> bool:
        if self.characters.is_builtin(cid):
            self.toast("内置角色不能删除", 2000)
            return False
        was_current = cid == self.characters.current
        if not self.characters.remove(cid):
            return False
        if was_current:
            # 注意：切换失败时（比如 current 恰好已经是 blue）不会落盘，
            # 所以这里显式再存一次，避免配置里留着已删除的角色 id
            self.switch_character(self.characters.current)
            self.cfg["character"] = self.characters.current
            save_config(self.cfg)
        save_characters(self.characters)
        self.toast("角色已删除", 2000)
        return True

    def open_character_chooser(self) -> None:
        CharacterChooser(self).exec()

    def _setup_movie(self) -> None:
        self.label = QLabel(self)
        self.movie = QMovie(str(self.gif_path))
        if not self.movie.isValid():
            raise SystemExit(f"素材无法读取: {self.gif_path}")
        self.movie.setCacheMode(QMovie.CacheAll)  # 不加这句 CPU 会很高
        self.label.setMovie(self.movie)
        self.label.setScaledContents(True)
        self.label.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.label.hide()  # 真正的显示交给 sprite
        self.sprite = PetSprite(self)
        self.movie.frameChanged.connect(lambda _=0: self.sprite.update())
        self.movie.start()
        # 上次关掉了呼吸起伏的话，这次也要保持静止
        if not getattr(self, "motion_enabled", True):
            self.movie.setPaused(True)
            self._movie_paused = True
        self._apply_scale()
        self.sprite.raise_()

    def _frame_size(self) -> tuple[int, int]:
        s = self.movie.currentPixmap().size()
        if s.isEmpty():
            s = self.movie.scaledSize()
        if s.isEmpty():
            s = self.movie.frameRect().size()
        return max(1, s.width()), max(1, s.height())

    def _apply_scale(self) -> None:
        w, h = self._frame_size()
        w, h = int(w * self.scale), int(h * self.scale)
        self.label.resize(w, h)
        if hasattr(self, "sprite"):
            self.sprite.resize(w, h)
            self.sprite.invalidate()  # 尺寸变了要重算缩放缓存
        self.setFixedSize(w, h)
        self._layout_accessories()

    # ---------------- 装扮 ----------------
    def _build_accessories(self) -> None:
        """每个装扮一个小窗口。

        默认画 emoji；如果 assets/ui/accessories/<key>.png 存在，
        就用那张图（尺寸跟着宠物缩放比例走）。
        """
        for key, (emoji, _, _) in ACCESSORY_DRAW.items():
            lbl = QLabel(emoji)
            lbl.setWindowFlags(
                Qt.FramelessWindowHint
                | Qt.WindowStaysOnTopHint
                | Qt.Tool
                | Qt.WindowTransparentForInput
            )
            # 去掉背景：不设 WA_TranslucentBackground 的话 Qt 会给窗口填一层
            # 不透明底色，叠在桌面上就是一个方块
            lbl.setAttribute(Qt.WA_TranslucentBackground)
            lbl.setAttribute(Qt.WA_NoSystemBackground)
            lbl.setAutoFillBackground(False)
            lbl.setStyleSheet(
                "background: transparent; border: none;"
                " font-size: 26px; padding: 0px; margin: 0px;"
            )
            lbl.adjustSize()
            lbl.hide()
            lbl.setProperty("acc_key", key)
            # 有自定义图案就标记出来，_layout_accessories 里按宠物尺寸缩放
            lbl.setProperty("acc_img", ui_asset("accessories", key) is not None)
            self._accessories.append(lbl)
        self._layout_accessories()
        self.accessoryChanged.connect(self._sync_accessories)

    def _layout_accessories(self) -> None:
        # _setup_movie() → _apply_scale() 会先于 _build_accessories() 调用，用 getattr 保护
        flipped = float(getattr(self, "_flip", 1) or 1) < 0
        edge_on = float(getattr(self, "_flip_scale", 1.0) or 1.0) < 0.45
        for lbl in getattr(self, "_accessories", []):
            key = lbl.property("acc_key")
            _, rx, ry = ACCESSORY_DRAW[key]
            if flipped:
                rx = 1.0 - rx  # 镜像时左右位置也要换边
            if lbl.property("acc_img"):
                # 自定义图案：边长随宠物大小走，超采样后缩放保证清晰
                side = max(16, int(self.width() * UI_ACC_RATIO))
                path = ui_asset("accessories", key)
                if path is not None:
                    pm = QPixmap(str(path))
                    if not pm.isNull():
                        lbl.setPixmap(
                            pm.scaled(
                                side, side, Qt.KeepAspectRatio, Qt.SmoothTransformation
                            )
                        )
                        lbl.adjustSize()
            x = self.x() + int(self.width() * rx) - lbl.width() // 2
            y = self.y() + int(self.height() * ry)
            lbl.move(x, y)
            # 转身转到几乎侧对屏幕时，装饰跟着藏起来（否则会浮在空中）
            if edge_on and lbl.isVisible():
                lbl.setVisible(False)
            elif (
                not edge_on
                and lbl.property("acc_key") == self.game.accessory
                and self.isVisible()
            ):
                lbl.setVisible(True)

    def _sync_accessories(self) -> None:
        acc = self.game.accessory
        for lbl in self._accessories:
            show = (lbl.property("acc_key") == acc) and self.isVisible()
            lbl.setVisible(show)
            if show:
                self._layout_accessories()
                lbl.raise_()

    # ---------------- 状态机 ----------------
    def _setup_state(self) -> None:
        self.state = "idle"
        self._target: QPoint | None = None

        self._walk_timer = QTimer(self)
        self._walk_timer.setInterval(40)  # 25fps 的移动
        self._walk_timer.timeout.connect(self._walk_step)

        self._act_timer = QTimer(self)
        self._act_timer.timeout.connect(self._random_act)
        self._act_timer.start(random.randint(3500, 6000))

        self._routine_timer = QTimer(self)
        self._routine_timer.setInterval(16)
        self._routine_timer.timeout.connect(self._routine_tick)

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(1200)
        self._save_timer.timeout.connect(self._save_geometry)

    def _random_act(self) -> None:
        if self.working or self.resting or self.state != "idle":
            self._act_timer.start(random.randint(4000, 7000))
            return

        need = self.stats.top_need
        if need == "hunger":
            self.say(random.choice(["肚子饿了…", "有没有吃的呀"]), 2400)
            self._act_timer.start(random.randint(5000, 9000))
            return
        if need == "energy" and random.random() < 0.5:
            self.say(random.choice(TIRED_LINES), 2400)
            self._act_timer.start(random.randint(5000, 9000))
            return
        if need == "clean" and random.random() < 0.4:
            self.say(random.choice(DIRTY_LINES), 2400)
            self._act_timer.start(random.randint(5000, 9000))
            return

        roll = random.random()
        # 动作风格：偶尔来一套"转身 + 走两步 + 跳"（比单纯跳一下更有戏）
        if self.actions_enabled and roll < 0.18:
            self.play_action_routine()
            self._act_timer.start(random.randint(8000, 14000))
            return

        # 「自动游走」关掉后就只在原地动：跳一下 / 说句话，各占一半
        hop_edge = 0.75 if self.wander_enabled else 0.50
        if self.wander_enabled and roll < 0.55:  # 溜达
            scr = self.screen().availableGeometry()
            tx = random.randint(
                scr.left() + 20, max(scr.left() + 21, scr.right() - self.width() - 20)
            )
            ty = random.randint(
                scr.top() + 40, max(scr.top() + 41, scr.bottom() - self.height() - 20)
            )
            ty = min(max(ty, self.y() - 60), self.y() + 60)
            self._start_walk(QPoint(tx, ty))
        elif roll < hop_edge:  # 跳一下
            self._hop()
        else:  # 发呆说话
            self.say(
                self.pick_line(IDLE_LINES, kind="idle"),
                int(max(0.6, self.bubble_sec) * 1000),
            )

        self._act_timer.start(random.randint(4000, 7000))

    def pick_line(self, pool, kind: str = "") -> str:
        """按状态挑台词。

        如果玩家在设置里给这一类写了自定义台词，就优先从里面抽
        （kind="click" 就是"点击宠物"那一类）。
        """
        need = self.stats.top_need
        if need == "hunger" and random.random() < 0.45:
            return random.choice(["肚子饿了…", "想吃点东西", "有没有零食呀"])
        if need == "clean" and random.random() < 0.35:
            return random.choice(DIRTY_LINES)
        if need == "mood" and random.random() < 0.4:
            return random.choice(SAD_LINES)
        custom = self.texts.pick(kind) if kind else None
        return custom if custom else random.choice(pool)

    def _start_walk(self, target: QPoint) -> None:
        """开始走到 target。关掉「自动游走」时直接忽略（手动拖动不受影响）。"""
        if not self.wander_enabled:
            return
        self.state = "walk"
        self._target = target
        self.setCursor(Qt.ClosedHandCursor)
        self._walk_timer.start()

    def set_wander(self, on: bool) -> None:
        """开关「自动游走」。关掉时立刻停在原地，正在走的那段也取消。"""
        self.wander_enabled = bool(on)
        self.cfg["wander"] = bool(on)
        save_config(self.cfg)
        if not on:
            if self.state == "walk":
                self._stop_walk()
            self.toast("已关闭自动游走：会一直待在原地", 2200)
        else:
            self.toast("已开启自动游走", 2000)
        self.wanderChanged.emit()

    def _walk_step(self) -> None:
        if self._target is None:
            self._stop_walk()
            return
        cur = self.pos()
        dx = self._target.x() - cur.x()
        dy = self._target.y() - cur.y()
        if abs(dx) <= 3 and abs(dy) <= 3:
            self._stop_walk()
            return
        step = max(1, int(round(3 * max(0.3, self.wander_speed))))
        self.move(
            cur.x() + max(-step, min(step, dx)), cur.y() + max(-step, min(step, dy))
        )

    def resume_movie(self) -> None:
        """恢复动画；但"呼吸起伏"关掉时保持静止。"""
        self.label.setMovie(self.movie)
        self.movie.start()
        if not self.motion_enabled:
            self.movie.setPaused(True)
            self._movie_paused = True

    def _stop_walk(self) -> None:
        self._walk_timer.stop()
        self._target = None
        self.state = "idle"
        self.setCursor(Qt.OpenHandCursor)
        self.resume_movie()
        self._queue_save()

    def _animate_squash(
        self, keys: list[tuple[float, float]], duration: int, reset_at_end: bool = False
    ) -> None:
        """跑一段压扁动画。

        ⚠️ 每次都先把上一条**直接打断**（stop），不排队、不等待——
        这样连点时每一击都立刻生效，不会出现"点了没反应"的缓冲感。
        """
        old = getattr(self, "_squash_anim", None)
        if old is not None:
            old.stop()  # 打断上一条：立即让位给这次按压
        a = QPropertyAnimation(self, b"squashValue", self)
        a.setDuration(max(30, duration))
        a.setEasingCurve(QEasingCurve.OutQuad)
        for pos, val in keys:
            a.setKeyValueAt(pos, val)
        a.valueChanged.connect(lambda _=None: self.sprite.update())
        if reset_at_end:
            a.finished.connect(self._reset_squash)
        self._squash_anim = a
        a.start()

    def press_squash(self) -> None:
        """按下：快速压扁并**保持**（松手才回弹）。

        可以从任意压缩量重新开始，所以按住连点会一直扁着，
        不会有"一次没弹完就不能再按"的缓冲。
        """
        # 用户按下时打断正在播的动作（转身/走路/跳），避免两套姿态打架
        self._cancel_routine()
        self._animate_squash([(0.0, float(self._squash)), (1.0, 1.0)], 90)

    def release_squash(self) -> None:
        """松手：从当前压缩量弹回，带一次过冲（略微拉长）再落回原位。"""
        self._animate_squash(
            [
                (0.00, float(self._squash)),
                (0.45, -0.24),  # 弹过头，稍微拉长
                (0.75, 0.09),
                (1.00, 0.0),
            ],
            260,
            reset_at_end=True,
        )

    def squash(self) -> None:
        """完整的一次"按压 → 回弹"（给没有真实按下事件的地方用）。"""
        self.press_squash()
        QTimer.singleShot(95, self.release_squash)

    def _reset_squash(self) -> None:
        self._squash = 0.0
        if hasattr(self, "sprite"):
            self.sprite.update()

    def _get_squash(self) -> float:
        return self._squash

    def _set_squash(self, value: float) -> None:
        self._squash = float(value)
        if hasattr(self, "sprite"):
            self.sprite.update()

    squashValue = Property(float, _get_squash, _set_squash)

    def _ground_pos(self) -> QPoint:
        """宠物落地的位置。呼吸和跳跃都以它为基准。"""
        base = getattr(self, "_breath_base", None)
        if base is None:
            base = (self.x(), self.y())
            self._breath_base = base
        return QPoint(int(base[0]), int(base[1]))

    def _hop(self) -> None:
        """跳一下。

        ⚠️ 两个关键点，缺一个就会连点越跳越高：
          1. 落点必须是**地面基准**，不能是起点。连点时上一跳可能被打断在空中，
             若把当前空中位置当成起点并落回起点，每次就永久上移几十像素。
          2. 跳跃期间的 move() 不能更新 _breath_base（见 moveEvent 里的 _in_hop），
             否则基准会被抬到最高点，下一次又从那起跳。
        """
        ground = self._ground_pos()
        start = self.pos()
        up = QPoint(ground.x(), ground.y() - random.randint(16, 30))
        # 连点时先停掉上一条，否则几个 pos 动画同时跑会互相拉扯
        old = getattr(self, "_anim", None)
        if old is not None and old.state() == QPropertyAnimation.Running:
            old.stop()
        anim = QPropertyAnimation(self, b"pos", self)
        anim.setDuration(260)
        anim.setEasingCurve(QEasingCurve.OutQuad)
        anim.setKeyValueAt(0.0, start)
        anim.setKeyValueAt(0.5, up)
        anim.setKeyValueAt(1.0, ground)  # 永远落到地面，而不是起飞点
        anim.finished.connect(self._land)
        self._anim = anim
        self._in_hop = True
        anim.start()

    def _land(self) -> None:
        """跳跃结束：对齐到地面基准，清掉空中标记。"""
        self._in_hop = False
        ground = self._ground_pos()
        self._in_breathe = True
        try:
            self.move(ground.x(), ground.y())
        finally:
            self._in_breathe = False
        self._breath_base = (ground.x(), ground.y())
        self._layout_accessories()

    # ---------------- 动作风格（转身 / 走两步 / 跳）----------------
    def set_actions(self, on: bool) -> None:
        """开关"动作风格"。关掉时如果正在做动作，立刻收势。"""
        self.actions_enabled = bool(on)
        self.cfg["actions"] = bool(on)
        save_config(self.cfg)
        if not on:
            self._cancel_routine()
            self.toast("已关闭动作风格", 2000)
        else:
            self.toast("已开启动作风格：会转身、走两步、跳一下", 2400)
        self.actionsChanged.emit()

    def set_motion_speed(self, value: float) -> None:
        """呼吸起伏速度倍率（0.6 慢 / 1.0 标准 / 1.5 快 / 2.2 很快）。"""
        self.motion_speed = max(0.2, min(3.0, float(value)))
        self.cfg["motion_speed"] = self.motion_speed
        save_config(self.cfg)
        self.speedsChanged.emit()

    def set_wander_speed(self, value: float) -> None:
        """自动游走的移动速度倍率。"""
        self.wander_speed = max(0.2, min(3.0, float(value)))
        self.cfg["wander_speed"] = self.wander_speed
        save_config(self.cfg)

    def set_actions_speed(self, value: float) -> None:
        """动作风格（转身/走两步/跳）的播放速度倍率。"""
        self.actions_speed = max(0.2, min(3.0, float(value)))
        self.cfg["actions_speed"] = self.actions_speed
        save_config(self.cfg)

    def set_bubble_sec(self, value: float) -> None:
        """台词气泡显示多久（秒）。"""
        self.bubble_sec = max(0.6, min(10.0, float(value)))
        self.cfg["bubble_sec"] = self.bubble_sec
        save_config(self.cfg)

    def play_action_routine(self) -> None:
        """播一遍完整动作：转身 → 停顿 → 原地走两步 → 跳 → 转回来。

        全程只改绘制参数（_flip/_flip_scale/_tilt/_bob/_squash），
        **不移动窗口**，所以不会出现连点漂移那类问题。
        """
        if not getattr(self, "actions_enabled", True):
            return
        if self._routine_active or self._drag_offset is not None:
            return
        if self.state == "walk" or self.working or self.resting:
            return
        if not self.isVisible():
            return
        self._cancel_routine()
        self._routine_active = True
        self._routine_ground = self._ground_pos()
        self._applied_bob = 0
        self._routine_t0 = time.time()
        self._routine_t = 0.0
        self._routine_phase = 0
        self._routine_switched = False
        self._routine_timer.start(16)

    def _cancel_routine(self) -> None:
        if getattr(self, "_routine_timer", None) is not None:
            self._routine_timer.stop()
        was_active = getattr(self, "_routine_active", False)
        self._routine_active = False
        self._flip_scale = 1.0
        self._tilt = 0.0
        self._bob = 0
        if was_active:
            self._restore_ground()
        if abs(self._squash) < 0.9:  # 别把用户按压的压扁抹掉
            self._squash = 0.0
        if hasattr(self, "sprite"):
            self.sprite.update()
            self._layout_accessories()

    def _routine_tick(self) -> None:
        # 速度倍率直接作用在"经过时间"上：>1 播得更快，<1 更慢
        t = (time.time() - self._routine_t0) * max(0.2, self.actions_speed)
        prev = self._routine_t
        self._routine_t = t
        if t >= ACTION_TOTAL:
            self._end_routine()
            return

        # 找到当前阶段
        acc = 0.0
        idx, local = 0, 0.0
        for i, (_name, dur) in enumerate(ACTION_PHASES):
            if t < acc + dur:
                idx, local = i, (t - acc) / max(1e-6, dur)
                break
            acc += dur
        name = ACTION_PHASES[idx][0]

        # 每次进入新的 turn 阶段，重置"已换向"标记
        if idx != self._routine_phase:
            self._routine_phase = idx
            if name == "turn":
                self._routine_switched = False

        if name == "turn":
            # 1 → 0 → 1 的横向压缩；到一半时真正把镜像翻过去，
            # 这样视觉上就是"转过去"，而且没有跳变（0 宽时换向看不出来）
            self._flip_scale = abs(math.cos(math.pi * local))
            if local >= 0.5 and not self._routine_switched:
                self._flip = -self._flip
                self._routine_switched = True
            self._tilt = 0.0
            self._bob = 0
            self._squash = 0.0
        elif name == "walk":
            # 两步：上下浮动 + 左右轻摆
            self._flip_scale = 1.0
            phase = local * 2.0 * math.pi * 2.0
            self._bob = -int(round(4 * abs(math.sin(phase))))
            self._tilt = 2.6 * math.sin(phase)
            self._squash = 0.04 * math.sin(phase * 2)
        elif name == "jump":
            self._flip_scale = 1.0
            if local < 0.22:  # 下蹲蓄力
                u = local / 0.22
                self._squash = 0.55 * u
                self._bob = 0
                self._tilt = 0.0
            elif local < 0.62:  # 起跳
                u = (local - 0.22) / 0.40
                self._bob = -int(round(26 * math.sin(math.pi * u)))
                self._squash = 0.55 - 0.90 * u
                self._tilt = 0.0
            elif local < 0.86:  # 落地压缩
                u = (local - 0.62) / 0.24
                self._bob = 0
                self._squash = -0.35 + 0.70 * u
            else:  # 回正
                u = (local - 0.86) / 0.14
                self._squash = 0.35 * (1 - u)
                self._bob = 0
        else:  # pause / settle
            self._flip_scale = 1.0 if name == "settle" else self._flip_scale
            self._tilt = 0.0
            self._bob = 0
            self._squash = 0.0

        # 上下浮动改成"移动窗口"：绘制层上移会把头顶裁掉，
        # 因为窗口高度和立绘一样高。窗口移动走 _in_hop 标记，
        # 不会污染地面基准（和修过的跳跃逻辑一致）。
        if self._bob != self._applied_bob:
            self._applied_bob = self._bob
            g = self._routine_ground  # QPoint，不能直接解包
            self._in_hop = True
            try:
                self.move(g.x(), g.y() + self._bob)
            finally:
                self._in_hop = False

        if hasattr(self, "sprite"):
            self.sprite.update()
        if abs(self._flip_scale - 1.0) > 0.45 or abs(self._tilt) > 0.5:
            self._layout_accessories()

        _ = prev
        _ = idx

    def _end_routine(self) -> None:
        self._routine_timer.stop()
        self._routine_active = False
        self._flip_scale = 1.0
        self._flip = 1  # 收势回到正面
        self._tilt = 0.0
        self._bob = 0
        self._squash = 0.0
        self._restore_ground()
        if hasattr(self, "sprite"):
            self.sprite.update()
            self._layout_accessories()

    def _restore_ground(self) -> None:
        """把窗口放回地面基准（动作里用窗口上浮，结束时必须归位）。"""
        ground = getattr(self, "_routine_ground", None)
        if ground is None:
            return
        self._in_hop = True
        try:
            self.move(ground.x(), ground.y())
        finally:
            self._in_hop = False
        self._applied_bob = 0

    def _motion_tick(self) -> None:
        """呼吸起伏：在窗口位置（或跳跃动画）之上叠加一个正弦偏移。

        用"移动窗口"而不是"重绘素材"来做起伏，好处是：
          · 素材只需极少帧，GIF 体积小很多
          · 幅度可以随宠物大小缩放，换素材也不用重做动画
        拖动、跳跃、工作/休息时都不叠加，免得跟手或打架。
        """
        if not getattr(self, "motion_enabled", True):
            return
        if self._drag_offset is not None or self.state == "walk":
            return
        if getattr(self, "_routine_active", False):
            return  # 动作播放期间由它接管窗口位置
        if self.resting or self.working:
            amp = 1.5  # 睡觉/工作时几乎不动
        else:
            amp = 3.5 * self.scale
        anim = getattr(self, "_anim", None)
        if anim is not None and anim.state() == QPropertyAnimation.Running:
            return
        t = time.time() - self._breath_t0
        period = 2.6 / max(0.2, self.motion_speed)
        offset = int(round(amp * math.sin(t * 2.0 * math.pi / period)))
        # 标记这次 move 是"呼吸"产生的：否则 moveEvent 会把基准位置更新成
        # 已经带偏移的坐标，下一帧再叠加偏移 → 位置会逐帧漂走
        self._in_breathe = True
        try:
            self.move(self._breath_base[0], self._breath_base[1] + offset)
        finally:
            self._in_breathe = False

    def moveEvent(self, e) -> None:
        super().moveEvent(e)
        # 记录"基准位置"：拖动/走动的落点，呼吸起伏以它为原点。
        # 呼吸位移和跳跃动画期间的移动都不算基准，否则基准会被抬高/漂走。
        if not getattr(self, "_in_breathe", False) and not getattr(
            self, "_in_hop", False
        ):
            self._breath_base = (self.x(), self.y())
        self._layout_accessories()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        QTimer.singleShot(0, self._sync_accessories)

    def hideEvent(self, e) -> None:
        super().hideEvent(e)
        for lbl in getattr(self, "_accessories", []):
            lbl.hide()

    # ---------------- 互动 ----------------
    def _body_path(self) -> QPainterPath:
        w, h = self.width(), self.height()
        path = QPainterPath()
        path.addEllipse(w * 0.16, h * 0.18, w * 0.68, h * 0.72)
        return path

    def _hit(self, pos: QPoint) -> bool:
        return self._body_path().contains(pos)

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.LeftButton and self._hit(e.position().toPoint()):
            self._drag_offset = (
                e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            self._drag_moved = 0
            self._walk_timer.stop()
            self._cancel_routine()
            # 被抓住时立刻停掉跳跃动画，并清掉空中标记，
            # 否则 _in_hop 一直是 True，拖动就不会更新地面基准了
            anim = getattr(self, "_anim", None)
            if anim is not None and anim.state() == QPropertyAnimation.Running:
                anim.stop()
            self._in_hop = False
            self.state = "drag"
            self.resume_movie()
            self.press_squash()  # 按下去立刻变扁，松手才回弹
            e.accept()
        else:
            e.ignore()

    def mouseMoveEvent(self, e) -> None:
        if self._drag_offset is not None and (e.buttons() & Qt.LeftButton):
            self.move(e.globalPosition().toPoint() - self._drag_offset)
            self._drag_moved += 1
            e.accept()

    def mouseReleaseEvent(self, e) -> None:
        if self._drag_offset is None:
            e.ignore()
            return
        moved = self._drag_moved
        self._drag_offset = None
        self.state = "idle"
        if moved < 4:
            self._on_click()
        else:
            self.release_squash()
            if moved > 25:
                self.say(random.choice(DRAG_LINES), msec=1600)
        self._queue_save()
        e.accept()

    def _on_click(self) -> None:
        """点一下宠物：回弹 + 说话 + 跳一下（自定义台词在这里生效）。

        按下时已经压扁了（mousePressEvent），这里只负责弹回来；
        如果是被程序直接调用的（没经过按下），就补一次完整的按压回弹。
        """
        if self._squash < 0.02:
            self.squash()
        else:
            self.release_squash()
        self.say(
            self.pick_line(CLICK_LINES, kind="click"),
            msec=int(max(0.6, self.bubble_sec) * 1000),
        )
        self._hop()
        self.add_affection(1, mood=1.5)

    def say(self, text: str, msec: int | None = None) -> None:
        """说一句话。

        显示时长以设置里的 `bubble_sec` 为基准：
          · 不传 msec → 用设置值
          · 传了更短的值 → 按设置值算（否则「喂食」这类互动会一闪就没）
        这样台词编辑器里改的时长对**所有**台词都生效，而不是只有点击台词。
        """
        # 时长完全由设置决定：调用方传的 msec 只作为兼容保留，不再参与计算。
        # （否则「喂食」写死的 2.4s 会盖过设置里的 1.5s）
        msec = int(max(0.6, getattr(self, "bubble_sec", 2.4)) * 1000)
        self.last_reply = text
        self._bubble.say(text, self, msec)
        if hasattr(self, "panel"):
            self.panel.refresh()

    def toast(self, text: str, msec: int = 2600) -> None:
        self._toast.say(text, self, msec, offset=QPoint(self.width() - 20, -34))

    def fly_text(self, text: str) -> None:
        self._coin_fx.say(text, self, 1500, offset=QPoint(self.width() // 2 - 16, -26))

    # ---------------- 数值 ----------------
    def notify_stats(self) -> None:
        self.stats.clamp()
        self.statsChanged.emit()

    def notify_game(self) -> None:
        self.gameChanged.emit()

    def add_coins(self, amount: int, reason: str = "", silent: bool = False) -> int:
        if amount <= 0:
            return 0
        gain = amount
        if self.game.double_active:
            gain *= 2
        self.stats.coins += gain
        if not silent:
            label = f"+{gain} 金币"
            if reason:
                label += f"（{reason}）"
            self.fly_text(label)
        self.check_achievements()
        self.notify_stats()
        return gain

    def add_affection(self, amount: float, mood: float = 0.0) -> bool:
        s = self.stats
        s.mood += mood
        s.affection += amount * (1.0 + 0.05 * (s.level - 1))
        leveled = False
        while s.affection >= AFFECTION_PER_LEVEL * s.level:
            s.level += 1
            s.coins += LEVEL_COIN_BONUS
            leveled = True
        self.notify_stats()
        if leveled:
            self.toast(f"🎉 升级！Lv.{s.level}　+{LEVEL_COIN_BONUS} 金币", 3200)
        self.check_achievements()
        return leveled

    def _tick(self) -> None:
        before = (self.working, self.resting)
        self.stats.tick(5.0, working=self.working, resting=self.resting)

        if self.working:
            self.stats.work_sec += 5.0
            if self.stats.work_sec >= WORK_ROUND_SEC:
                self.stats.work_sec -= WORK_ROUND_SEC
                self._finish_work_round()

        if self.working and (self.stats.energy <= 6 or self.stats.hunger <= 6):
            self.stop_work()
            self.notify_stats()
            self.say(random.choice(TIRED_LINES), 3000)
        elif self.resting and self.stats.energy >= STAT_MAX:
            self.toggle_rest(force_off=True)

        self.game.roll_daily()
        self.notify_stats()
        if before != (self.working, self.resting):
            self.panel.refresh()

    def _second_tick(self) -> None:
        if self.panel.isVisible() and (self.working or self.game.double_active):
            self.panel.refresh()

    def _work_cost(self, value: float) -> float:
        fatigue = 1.0 + WORK_FATIGUE * self.game.count("work_rounds")
        cut = 1.0 - min(0.5, self.game.work_discount)
        return value * fatigue * cut

    def _finish_work_round(self) -> None:
        s = self.stats
        # 只 bump 统计项：bump() 内部会按映射同步加 daily_work，
        # 这里再手动加一次会双倍计数
        self.bump("work_rounds")
        bonus = 1.0 + WORK_LEVEL_BONUS * (s.level - 1) + self.game.work_bonus
        coins = int(round(random.randint(WORK_COIN_MIN, WORK_COIN_MAX) * bonus))
        gained = self.add_coins(coins, "工作")
        s.energy = max(0.0, s.energy - self._work_cost(WORK_ENERGY_COST))
        s.mood = max(0.0, s.mood - self._work_cost(WORK_MOOD_COST))
        s.hunger = max(0.0, s.hunger - self._work_cost(WORK_HUNGER_COST))
        self.add_affection(3)
        self.say(f"干完一轮，赚到 {gained} 金币！", 2800)
        self.notify_stats()

    def save_stats(self) -> None:
        data = self.stats.to_dict()
        data.update(self.game.to_dict())
        _write_json(stats_path(), data)

    # ---------------- 成就 / 任务 ----------------
    def bump(self, counter: str, amount: int = 1) -> None:
        self.game.counters[counter] = self.game.count(counter) + amount
        daily_map = {
            "feed_count": "daily_feed",
            "work_rounds": "daily_work",
            "play_count": "daily_play",
            "chat_count": "daily_chat",
            "bathe_count": "daily_bathe",
        }
        dkey = daily_map.get(counter)
        if dkey:
            self.game.counters[dkey] = self.game.count(dkey) + amount
        self.check_achievements()
        self.check_daily_tasks()
        self.notify_game()

    def check_achievements(self) -> None:
        s, g = self.stats, self.game
        now = {
            "coins_now": s.coins,
            "level_now": s.level,
            "streak_now": g.streak,
            "food_kinds": g.food_kinds(),
            "perfect_now": 1 if all(getattr(s, k) >= 90 for k in STAT_KEYS) else 0,
            "daily_all": 1 if g.daily_all_awarded else 0,
        }
        for key, name, desc, counter, target, coins, reward in ACHIEVEMENTS:
            if g.has(key):
                continue
            if now.get(counter, g.count(counter)) >= target:
                self.unlock_achievement(key)

    def unlock_achievement(self, key: str) -> None:
        meta = next((a for a in ACHIEVEMENTS if a[0] == key), None)
        if not meta:
            return
        _, name, _, _, _, coins, reward = meta
        self.game.unlocked.append(key)
        self.stats.coins += coins
        if key == "work_30":
            self.game.work_bonus += 0.10
        elif key == "work_100":
            self.game.work_bonus += 0.25
        elif key == "rich_2":
            self.game.work_discount = max(self.game.work_discount, 0.10)
        elif key == "streak_7":
            self.game.shop_discount = max(self.game.shop_discount, 0.10)
        self.toast(f"🏆 成就解锁：{name}　+{coins} 金币", 3600)
        if reward:
            self.panel.set_log(f"成就「{name}」额外奖励：{reward}")
        self.notify_stats()
        self.notify_game()

    def check_daily_tasks(self) -> None:
        g = self.game
        for key, name, counter, target, reward in DAILY_TASKS:
            if key in g.daily_done:
                continue
            if g.count(counter) >= target:
                g.daily_done.append(key)
                self.add_coins(reward, f"任务·{name}", silent=True)
                self.toast(f"✅ 任务完成：{name}　+{reward} 金币", 3000)
        if len(g.daily_done) >= len(DAILY_TASKS) and not g.daily_all_awarded:
            g.daily_all_awarded = True
            self.add_coins(DAILY_ALL_BONUS, "每日任务全清", silent=True)
            self.toast(f"🎊 今日任务全清！+{DAILY_ALL_BONUS} 金币", 3600)
            self.check_achievements()
        self.notify_game()

    # ---------------- 签到 ----------------
    def checkin(self, manual: bool = True) -> bool:
        if not self.game.can_checkin():
            if manual:
                self.toast("今天已经签到过啦")
            return False
        self.game.do_checkin()
        reward = CHECKIN_REWARDS[min(self.game.streak, len(CHECKIN_REWARDS)) - 1]
        self.stats.coins += reward
        self.toast(f"📅 签到成功：第 {self.game.streak} 天　+{reward} 金币", 3400)
        self.say("今天也来啦，开心～", 2200)
        self.bump("checkin_count")
        self.notify_stats()
        self.notify_game()
        return True

    # ---------------- 背包 ----------------
    def open_bag(self, bag: str | None = None) -> None:
        self.bag_window.open_bag(bag)

    def toggle_bag(self) -> None:
        self.bag_window.toggle()

    def use_food(self, key: str) -> bool:
        """吃背包里的食物。"""
        item = SHOP_ITEMS.get(key)
        if not item or item["kind"] != "food":
            return False
        s, g = self.stats, self.game
        if g.stock(key) <= 0:
            self.say(random.choice(EMPTY_BAG), 2400)
            return False
        if s.hunger >= 98 and item.get("effect", {}).get("hunger", 0) > 0:
            self.say(random.choice(FEED_FULL), 2400)
            return False

        g.take_item(key, 1)
        self.bump("feed_count")
        for stat_key, amount in item.get("effect", {}).items():
            if stat_key in STAT_KEYS:
                s.set_stat(stat_key, s.get_stat(stat_key) + amount)
        self.add_affection(2, mood=2)
        # 优先级：玩家自定义 > 物品自带台词 > 默认台词池
        line = (
            self.texts.pick("eat") or item.get("use_text") or random.choice(EAT_LINES)
        )
        self.say(line, 2400)
        self.fly_text(f"吃了 {item['name']}")
        self._hop()
        self.check_achievements()
        self.notify_stats()
        self.notify_game()
        return True

    def use_toy(self, key: str) -> bool:
        """玩背包里的玩具：消耗一个。"""
        item = SHOP_ITEMS.get(key)
        if not item or item["kind"] != "toy":
            return False
        s, g = self.stats, self.game
        if g.stock(key) <= 0:
            self.say(random.choice(EMPTY_TOY), 2400)
            return False
        if s.energy < 18:
            self.say(random.choice(PLAY_TIRED), 2600)
            return False
        if self.working:
            self.stop_work()

        g.take_item(key, 1)
        effect = item.get("effect", {})
        for stat_key, amount in effect.items():
            if stat_key == "mood_bonus":
                s.mood = min(STAT_MAX, s.mood + 26 + int(amount))
            elif stat_key in STAT_KEYS:
                s.set_stat(stat_key, s.get_stat(stat_key) + amount)
        s.energy = max(0.0, s.energy - 11.0)
        s.hunger = max(0.0, s.hunger - 4)
        self.add_affection(4)
        self.bump("play_count")
        self.bump("toy_play_count")
        self.say(item.get("use_text") or random.choice(PLAY_LINES), 2400)
        for i in range(3):
            QTimer.singleShot(i * 220, self._hop)
        self.notify_stats()
        self.notify_game()
        return True

    def toggle_equip(self, key: str) -> None:
        """戴上 / 摘掉装扮。装扮不会消耗。"""
        item = SHOP_ITEMS.get(key)
        if not item or item["kind"] != "cosmetic":
            return
        if not self.game.owns(key):
            return
        acc = item["effect"]["acc"]
        if self.game.accessory == acc:
            self.game.accessory = None
            self.say(random.choice(UNEQUIP_LINES), 1800)
        else:
            self.game.accessory = acc
            self.say(random.choice(EQUIP_LINES), 2000)
        self.accessoryChanged.emit()
        self.notify_game()

    def discard_item(self, key: str) -> bool:
        """从背包里丢掉一个；装扮则从衣柜移除（丢弃前先摘掉）。"""
        item = SHOP_ITEMS.get(key)
        if not item:
            return False
        kind = item["kind"]

        if kind == "cosmetic":
            if not self.game.owns(key):
                return False
            if self.game.accessory == item.get("effect", {}).get("acc"):
                self.game.accessory = None
                self.accessoryChanged.emit()
            self.game.owned = [k for k in self.game.owned if k != key]
        else:
            if not self.game.take_item(key, 1):
                return False

        self.say(random.choice(DISCARD_LINES), 1800)
        self.panel.set_log(f"丢掉了 1 个「{item.get('name', key)}」")
        self.notify_game()
        return True

    # ---------------- 商店 ----------------
    def buy_item(self, key: str) -> bool:
        item = SHOP_ITEMS.get(key)
        if not item:
            return False
        s, g = self.stats, self.game
        price = g.price_of(key)
        kind = item["kind"]

        if kind in ("cosmetic", "permanent") and g.owns(key):
            return False
        if s.coins < price:
            self.say(random.choice(POOR_LINES), 2400)
            self.panel.set_log(
                f"金币不够：{item['name']} 需要 {price}，" f"你只有 {s.coins}"
            )
            return False

        s.coins -= price
        self.bump("purchase_count")
        effect = item.get("effect", {})
        msg = f"买下「{item['name']}」，花费 {price} 金币"

        if kind in ("food", "toy"):
            pack = int(item.get("pack", 1))
            total = g.add_item(key, pack)
            msg += f"　背包里现在有 {total} 个"
            self.fly_text(f"+{pack} {item['name']}")
        elif kind == "consumable":
            for stat_key, amount in effect.items():
                if stat_key in STAT_KEYS:
                    s.set_stat(stat_key, s.get_stat(stat_key) + amount)
            if "double_minutes" in effect:
                g.double_until = (
                    max(time.time(), g.double_until) + effect["double_minutes"] * 60
                )
                msg += f"　双倍金币 {int(g.double_left() // 60)} 分钟"
        elif kind == "cosmetic":
            g.owned.append(key)
            g.accessory = effect.get("acc")
            self.accessoryChanged.emit()
            msg += "　已戴上，可以在背包里换"
        elif kind == "permanent":
            g.owned.append(key)
            if "rate" in effect:
                g.rate_bonus[effect["rate"]] = effect["cut"]
            if "work_discount" in effect:
                g.work_discount = max(g.work_discount, effect["work_discount"])
            msg += "　永久生效"

        self.say(item.get("use_text", "谢谢！"), 2200)
        self.panel.set_log(msg)
        self.add_affection(2, mood=3)
        self.check_achievements()
        self.notify_stats()
        self.notify_game()
        return True

    # ---------------- 五种功能 ----------------
    def feed(self) -> None:
        """喂食：跳到背包的食物页挑一样。"""
        g = self.game
        if not g.bag_items("食物"):
            self.say(random.choice(EMPTY_BAG), 2600)
            self.panel.set_log("背包里没有食物了，去「商店」买点吧～")
            self.open_bag("食物")
            return
        self.panel.set_log("在背包里挑一样喂给它吧～")
        self.open_bag("食物")

    def bathe(self) -> None:
        s = self.stats
        if s.clean >= 98:
            self.say(random.choice(BATHE_FULL), 2200)
            return
        self.bump("bathe_count")
        s.clean = STAT_MAX
        s.mood = min(STAT_MAX, s.mood + 4)
        self.add_affection(2)
        self.say(random.choice(BATHE_LINES), 2400)
        self.fly_text("清洁 +100")
        self._hop()
        self.notify_stats()

    def work(self) -> None:
        s = self.stats
        if s.energy < 15:
            self.say(random.choice(TIRED_LINES), 2600)
            return
        if s.hunger < 20:
            self.say(random.choice(DIZZY_LINES), 2600)
            return
        if s.mood < WORK_MOOD_REQ:
            self.say(random.choice(SAD_LINES), 2600)
            return
        if self.resting:
            self.toggle_rest(force_off=True)
        self.working = True
        self.focus_phase = True
        self._walk_timer.stop()
        self.state = "work"
        self.setCursor(Qt.BusyCursor)
        self._work_ui.setVisible(True)
        self._set_work_ui_text()
        self.say(random.choice(FOCUS_LINES if self.pomodoro_mode else WORK_LINES), 2400)
        self.panel.refresh()

    def stop_work(self) -> None:
        if not self.working:
            return
        self.working = False
        self.focus_phase = True
        self.stats.work_sec = 0.0
        self.state = "idle"
        self._work_ui.setVisible(False)
        self.setCursor(Qt.OpenHandCursor)
        self.say("收工！", 1600)
        self.panel.refresh()

    def toggle_work(self) -> None:
        if self.working:
            self.stop_work()
        else:
            self.work()

    def start_pomodoro(self) -> None:
        if self.working:
            self.stop_work()
        self.pomodoro_mode = True
        self.work()
        self.panel.set_log(
            "专注模式：每轮 25 分钟，金币 ×2，" "结束后自动进入 5 分钟休息"
        )

    def play(self) -> None:
        """游玩：优先用背包里心情加成最高的玩具，没有就去背包看看。"""
        s = self.stats
        if s.energy < 18:
            self.say(random.choice(PLAY_TIRED), 2600)
            return
        toys = self.game.bag_items("玩具")
        if not toys:
            self.say(random.choice(EMPTY_TOY), 2600)
            self.panel.set_log("没有玩具，去「商店」买个球吧～")
            self.open_bag("玩具")
            return
        best = max(
            toys,
            key=lambda kv: int(
                SHOP_ITEMS[kv[0]].get("effect", {}).get("mood_bonus", 0)
            ),
        )
        self.panel.set_log(f"用「{SHOP_ITEMS[best[0]]['name']}」陪它玩～")
        self.use_toy(best[0])

    def rest(self) -> None:
        if self.resting:
            return
        if self.working:
            self.stop_work()
        self.resting = True
        self.pause_movie(True)
        self._work_ui.setVisible(False)
        self.say(random.choice(REST_LINES), 2400)
        self.panel.refresh()

    def wake(self) -> None:
        if not self.resting:
            return
        self.resting = False
        self.pause_movie(False)
        self.say(random.choice(WAKE_LINES), 2200)
        self.panel.refresh()

    def toggle_rest(self, force_off: bool = False) -> None:
        if self.resting or force_off:
            self.wake()
        else:
            self.rest()

    def pause_movie(self, paused: bool) -> None:
        self._movie_paused = bool(paused)
        self.movie.setPaused(paused)

    def chat(self) -> None:
        self.bump("chat_count")
        self.say(self.pick_line(IDLE_LINES), 2600)
        self.add_affection(1)

    def praise(self) -> None:
        s = self.stats
        s.mood = min(STAT_MAX, s.mood + 12)
        self.say(random.choice(LOVE_LINES), 2400)
        self.add_affection(5)
        self._hop()
        self.notify_stats()

    def pet_head(self) -> None:
        s = self.stats
        s.mood = min(STAT_MAX, s.mood + 8)
        self.say(random.choice(PET_LINES), 2200)
        self.add_affection(4)
        self._hop()
        self.notify_stats()

    def gift(self) -> None:
        cost = 50
        if self.stats.coins < cost:
            self.say(random.choice(POOR_LINES), 2400)
            self.panel.set_log(f"送礼物需要 {cost} 金币，你只有 {self.stats.coins}")
            return
        self.stats.coins -= cost
        self.bump("gift_count")
        self.stats.mood = min(STAT_MAX, self.stats.mood + 22)
        self.add_affection(6)
        self.say(random.choice(GIFT_LINES), 2600)
        self.fly_text(f"-{cost} 金币")
        self._hop()
        self.notify_stats()

    def user_says(self, text: str) -> None:
        s = self.stats
        self.bump("chat_count")
        if self.working and random.random() < 0.7:
            reply = random.choice(REPLY_WORK)
        elif s.hunger < 30 and random.random() < 0.6:
            reply = random.choice(REPLY_HUNGRY)
        elif s.energy < 30 and random.random() < 0.6:
            reply = random.choice(REPLY_TIRED)
        elif s.clean < 35 and random.random() < 0.4:
            reply = random.choice(REPLY_DIRTY)
        elif s.mood < 40 and random.random() < 0.6:
            reply = random.choice(REPLY_SAD)
        elif any(k in text for k in ("喜欢", "爱", "可爱", "棒", "乖")):
            reply = random.choice(LOVE_LINES)
            s.mood = min(STAT_MAX, s.mood + 8)
        elif any(k in text for k in ("吃", "饿", "饭", "零食", "好吃")):
            reply = random.choice(REPLY_HUNGRY)
        elif any(k in text for k in ("睡", "累", "休息", "困")):
            reply = random.choice(REPLY_TIRED)
        elif any(k in text for k in ("玩", "游戏", "玩具")):
            reply = random.choice(PLAY_LINES)
        elif any(k in text for k in ("工作", "上班", "赚钱")):
            reply = random.choice(REPLY_WORK)
        else:
            reply = random.choice(REPLY_HAPPY)

        self.last_reply = f"你说：{text}\n{reply}"
        self._bubble.say(reply, self, 2600)
        self.add_affection(2, mood=2)
        self.notify_stats()

    # ---------------- 工作小气泡 ----------------
    def _setup_work_ui(self) -> None:
        self._work_ui = QWidget()
        self._work_ui.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
        )
        self._work_ui.setAttribute(Qt.WA_TranslucentBackground)
        self._work_ui_label = QLabel("✎ …", self._work_ui)
        self._work_ui_label.setStyleSheet(
            "background: rgba(255,255,255,240); color: #a87bd6;"
            "border: 2px solid #f3cfe0; border-radius: 11px;"
            "padding: 3px 9px; font-size: 13px; font-weight: bold;"
        )
        self._work_ui_label.adjustSize()
        self._work_ui.setFixedSize(self._work_ui_label.size())
        self._work_ui.hide()

        self._work_ui_timer = QTimer(self)
        self._work_ui_timer.setInterval(320)
        self._work_ui_timer.timeout.connect(self._bob_work_ui)
        self._work_ui_timer.start()

    def _set_work_ui_text(self) -> None:
        txt = "✎ …"
        if self.pomodoro_mode:
            txt = "🍅 专注" if self.focus_phase else "☕ 休息"
        self._work_ui_label.setText(txt)
        self._work_ui_label.adjustSize()
        self._work_ui.setFixedSize(self._work_ui_label.size())

    def _bob_work_ui(self) -> None:
        if not self.working or not self.isVisible():
            self._work_ui.setVisible(False)
            return
        scr = self.screen().availableGeometry()
        x = self.x() + self.width() - 14
        y = self.y() - int(self._work_ui.height() * 0.5) + random.randint(-2, 2)
        self._work_ui.move(max(scr.left(), x), max(scr.top() + 2, y))
        self._work_ui.setVisible(True)
        self._work_ui.raise_()

    # ---------------- 右键菜单 ----------------
    def _show_menu(self, pos: QPoint) -> None:
        menu = self.build_menu()
        menu.exec(self.mapToGlobal(pos))

    def build_menu(self) -> QMenu:
        """构造右键菜单（拆出来是为了能自测，不必真的弹出来）。"""
        menu = QMenu(self)
        s = self.stats

        act_panel = QAction("打开主界面 (Ctrl+O)", self)
        act_panel.triggered.connect(self.toggle_panel)
        menu.addAction(act_panel)
        act_bag = QAction("打开背包 (Ctrl+B)", self)
        act_bag.triggered.connect(self.toggle_bag)
        menu.addAction(act_bag)
        menu.addSeparator()

        for label, slot in (
            ("喂食（从背包选）", self.feed),
            ("游玩（用玩具）", self.play),
            ("洗澡", self.bathe),
            ("说话", self.chat),
            ("送礼物（50 金币）", self.gift),
        ):
            act = QAction(label, self)
            act.triggered.connect(slot)
            menu.addAction(act)

        act_work = QAction("收工" if self.working else "工作", self)
        act_work.triggered.connect(self.toggle_work)
        menu.addAction(act_work)

        act_focus = QAction("专注 25 分钟（收益 ×2）", self)
        act_focus.triggered.connect(self.start_pomodoro)
        menu.addAction(act_focus)

        act_rest = QAction("叫醒" if self.resting else "休息", self)
        act_rest.triggered.connect(self.toggle_rest)
        menu.addAction(act_rest)

        menu.addSeparator()
        act_checkin = QAction("每日签到", self)
        act_checkin.triggered.connect(lambda: self.checkin(manual=True))
        menu.addAction(act_checkin)

        act_center = QAction("回到屏幕中间", self)
        act_center.triggered.connect(self._center)
        menu.addAction(act_center)

        act_reset = QAction("重置界面位置", self)
        act_reset.triggered.connect(self.reset_ui_pos)
        menu.addAction(act_reset)

        act_rename = QAction("修改昵称…", self)
        act_rename.triggered.connect(self.rename)
        menu.addAction(act_rename)

        act_texts = QAction("自定义台词…", self)
        act_texts.triggered.connect(self.open_text_editor)
        menu.addAction(act_texts)

        act_chars = QAction("切换角色…", self)
        act_chars.triggered.connect(self.open_character_chooser)
        menu.addAction(act_chars)

        act_upload = QAction("上传图片做角色…", self)
        act_upload.triggered.connect(self.upload_character)
        menu.addAction(act_upload)

        act_set = QAction("设置…", self)
        act_set.triggered.connect(self.open_settings)
        menu.addAction(act_set)

        # ---- 显示开关（和主界面、设置里的两个开关同步）----
        menu.addSeparator()
        act_motion = QAction("呼吸起伏", self, checkable=True)
        act_motion.setChecked(self.motion_enabled)
        act_motion.toggled.connect(self.set_motion)
        menu.addAction(act_motion)

        act_wander = QAction("自动游走", self, checkable=True)
        act_wander.setChecked(self.wander_enabled)
        act_wander.toggled.connect(self.set_wander)
        menu.addAction(act_wander)

        act_actions = QAction("动作风格（转身/走两步/跳）", self, checkable=True)
        act_actions.setChecked(self.actions_enabled)
        act_actions.toggled.connect(self.set_actions)
        menu.addAction(act_actions)

        act_play_once = QAction("做个动作看看", self)
        act_play_once.triggered.connect(self.play_action_routine)
        menu.addAction(act_play_once)

        # ---- 界面风格 / 配色 ----
        style_menu = menu.addMenu("界面风格")
        cur_style, cur_pal = theme_current()
        sgroup = QActionGroup(self)
        for key, st in STYLES.items():
            a = QAction(st["name"], self, checkable=True)
            a.setChecked(key == cur_style)
            a.triggered.connect(lambda _=False, k=key: self.set_theme(style=k))
            sgroup.addAction(a)
            style_menu.addAction(a)

        pal_menu = menu.addMenu("界面配色")
        pgroup = QActionGroup(self)
        for key, pa in PALETTES.items():
            a = QAction(pa["name"], self, checkable=True)
            a.setChecked(key == cur_pal)
            a.triggered.connect(lambda _=False, k=key: self.set_theme(palette=k))
            pgroup.addAction(a)
            pal_menu.addAction(a)

        size_menu = menu.addMenu("大小")
        group = QActionGroup(self)
        for label, v in (
            ("小 60%", 0.6),
            ("中 80%", 0.8),
            ("标准 100%", 1.0),
            ("大 130%", 1.3),
            ("特大 160%", 1.6),
        ):
            a = QAction(label, self, checkable=True)
            a.setChecked(abs(self.scale - v) < 0.01)
            a.triggered.connect(lambda _=False, val=v: self.set_scale(val))
            group.addAction(a)
            size_menu.addAction(a)

        act_boot = QAction("开机自动启动", self, checkable=True)
        act_boot.setChecked(is_autostart_on())
        act_boot.triggered.connect(self._toggle_autostart)
        menu.addAction(act_boot)

        menu.addSeparator()
        act_keys = QAction("快捷键说明", self)
        act_keys.triggered.connect(
            lambda: QMessageBox.information(self, "快捷键", self.shortcut_help())
        )
        menu.addAction(act_keys)

        act_about = QAction("关于", self)
        act_about.triggered.connect(
            lambda: self.say(
                f"{APP_NAME} v{APP_VERSION} · Lv.{s.level} · {s.coins} 金币 · "
                f"成就 {len(self.game.unlocked)}/{len(ACHIEVEMENTS)}",
                3800,
            )
        )
        menu.addAction(act_about)

        act_quit = QAction("退出", self)
        act_quit.triggered.connect(self._quit)
        menu.addAction(act_quit)
        return menu

    def toggle_panel(self) -> None:
        self.panel.toggle()

    def _center(self) -> None:
        scr = self.screen().availableGeometry()
        self.move(
            scr.center().x() - self.width() // 2, scr.center().y() - self.height() // 2
        )
        self._queue_save()

    def reset_ui_pos(self) -> None:
        """把主界面和背包的位置记录清掉，重新摆位（主界面回屏幕正中）。"""
        self.panel.reset_pos()
        self.bag_window.reset_pos()
        self.panel.popup()
        self.toast("界面位置已重置", 2000)

    def apply_name(
        self, new_name: str, quiet: bool = False, auto: bool = False
    ) -> None:
        """套用新昵称（改名入口、设置窗口、切换角色都走这里）。

        auto=True 表示这是"跟着角色自动套用的默认名"，
        此时不标记为用户自定义，下次切角色还能继续跟着换。
        """
        new_name = (new_name or "").strip()[:NAME_MAX]
        if not new_name:
            return
        self._name_custom = not auto
        self.characters.cur.name_custom = self._name_custom
        save_characters(self.characters)
        if new_name == self.name:
            return
        old = self.name
        self.name = new_name
        self.cfg["name"] = new_name
        save_config(self.cfg)
        self.setWindowTitle(f"{APP_NAME} · {new_name}")
        self.panel.setWindowTitle(f"{APP_NAME} 主界面 · {new_name}")
        self.panel.refresh()
        if not quiet:
            self.say(f"{old}？以后叫我{new_name}吧～", 3000)
            self.toast(f"昵称已改成「{new_name}」", 2200)

    def rename(self) -> None:
        """改昵称：弹一个小输入框。"""
        from PySide6.QtWidgets import QInputDialog

        new_name, ok = QInputDialog.getText(
            self.panel if self.panel.isVisible() else self,
            "修改昵称",
            "给它起个新名字：",
            QLineEdit.Normal,
            self.name,
        )
        if ok:
            self.apply_name(new_name)

    def open_settings(self) -> None:
        SettingsDialog(self).exec()

    def open_text_editor(self) -> None:
        TextEditorDialog(self).exec()

    def set_motion(self, on: bool) -> None:
        """开关呼吸起伏。

        以前只停窗口位移，GIF 里的轻微摆动还在动，看起来"关了还在动"。
        现在关掉时连 GIF 一起暂停，只剩静止的立绘；
        同时把窗口归位到基准位置，避免停在半空中的偏移点上。
        """
        self.motion_enabled = bool(on)
        self.cfg["motion"] = bool(on)
        save_config(self.cfg)
        if not on:
            # 回到基准位置（走动/拖动后的落点）
            if hasattr(self, "_breath_base"):
                self._in_breathe = True
                try:
                    self.move(*self._breath_base)
                finally:
                    self._in_breathe = False
                self._layout_accessories()
            # 暂停 GIF，彻底静止（休息状态本来就已经暂停了）
            if not self.resting:
                self.pause_movie(True)
            self.toast("呼吸起伏已关闭：完全静止", 2000)
        else:
            self.pause_movie(False)
            self._breath_t0 = time.time()
            self.toast("呼吸起伏已开启", 2000)
        self.motionChanged.emit()

    def set_theme(self, style: str | None = None, palette: str | None = None) -> None:
        """切换配色 / 风格，并把样式热应用到已打开的窗口。"""
        theme_set(style, palette)
        cur_style, cur_pal = theme_current()
        self.cfg["style"] = cur_style
        self.cfg["palette"] = cur_pal
        save_config(self.cfg)
        for win in (getattr(self, "panel", None), getattr(self, "bag_window", None)):
            apply = getattr(win, "apply_theme", None)
            if apply is not None:
                apply()
        self.themeChanged.emit()  # 设置窗口等打开的对话框也跟着换
        self.toast(
            "界面：%s · %s" % (STYLES[cur_style]["name"], PALETTES[cur_pal]["name"]),
            1600,
        )

    def set_scale(self, value: float, announce: bool = True) -> None:
        """调整显示大小。

        位置策略：以中心为锚点缩放（不然放大后宠物会往右下跑），
        并且把缩放结果写进 _breath_base，免得呼吸起伏把它拉回旧坐标。
        """
        value = max(0.4, min(2.5, float(value)))
        if abs(value - self.scale) < 0.001:
            return
        center = self.frameGeometry().center()
        self.scale = value
        self._apply_scale()
        self.move(center.x() - self.width() // 2, center.y() - self.height() // 2)
        self._breath_base = (self.x(), self.y())
        self.cfg["scale"] = self.scale
        save_config(self.cfg)
        self._layout_accessories()
        self.panel.sync_preview_scale()
        if announce:
            self.say(f"大小调成 {int(self.scale * 100)}%", 1500)

    def _toggle_autostart(self, checked: bool) -> None:
        ok = set_autostart(checked)
        if not ok:
            self.say("设置开机自启失败（可手动放启动文件夹）", 3000)
        else:
            self.say("已开机会自动出现～" if checked else "开机不再自动出现", 2000)

    # ---------------- 托盘 ----------------
    def _setup_tray(self) -> None:
        # 优先用程序图标（assets/icon.png），没有就退回宠物立绘
        icon = app_icon() or QIcon(str(self.gif_path))
        if icon.isNull():
            pm = QPixmap(32, 32)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor("#cfa6ec"))
            p.setPen(Qt.NoPen)
            p.drawEllipse(3, 3, 26, 26)
            p.end()
            icon = QIcon(pm)

        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip(f"{APP_NAME} · {self.name} —— 双击宠物打开主界面")

        tm = QMenu()
        for label, slot in (
            ("打开主界面", self.toggle_panel),
            ("打开背包", self.toggle_bag),
            ("喂食", self.feed),
            ("游玩", self.play),
            ("工作", self.toggle_work),
            ("休息", self.toggle_rest),
            ("洗澡", self.bathe),
        ):
            a = QAction(label, self)
            a.triggered.connect(slot)
            tm.addAction(a)
        a_checkin = QAction("每日签到", self)
        a_checkin.triggered.connect(lambda: self.checkin(manual=True))
        tm.addAction(a_checkin)
        a_rename = QAction("修改昵称…", self)
        a_rename.triggered.connect(self.rename)
        tm.addAction(a_rename)
        a_set = QAction("设置…", self)
        a_set.triggered.connect(self.open_settings)
        tm.addAction(a_set)
        a_texts = QAction("自定义台词…", self)
        a_texts.triggered.connect(self.open_text_editor)
        tm.addAction(a_texts)
        a_chars = QAction("切换角色…", self)
        a_chars.triggered.connect(self.open_character_chooser)
        tm.addAction(a_chars)
        a_upload = QAction("上传图片做角色…", self)
        a_upload.triggered.connect(self.upload_character)
        tm.addAction(a_upload)
        tm.addSeparator()
        a_show = QAction("呼叫宠物", self)
        a_show.triggered.connect(self._summon)
        tm.addAction(a_show)
        a_center = QAction("回到屏幕中间", self)
        a_center.triggered.connect(self._center)
        tm.addAction(a_center)
        a_reset = QAction("重置界面位置", self)
        a_reset.triggered.connect(self.reset_ui_pos)
        tm.addAction(a_reset)
        tm.addSeparator()
        a_quit = QAction("退出", self)
        a_quit.triggered.connect(self._quit)
        tm.addAction(a_quit)
        self.tray.setContextMenu(tm)

        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._summon()

    def _summon(self) -> None:
        scr = self.screen().availableGeometry()
        if not scr.intersects(self.frameGeometry()):
            self.move(
                scr.center().x() - self.width() // 2, scr.bottom() - self.height() - 80
            )
        self.show()
        self.raise_()
        self.activateWindow()
        self.say("我在这儿！", 1800)

    # ---------------- 位置持久化 ----------------
    def _home_xy(self, scr) -> tuple[int, int]:
        """默认落点：水平居中、纵向略低于中心（宠物是立姿，重心在下方）。"""
        return (
            int(scr.center().x() - self.width() / 2),
            int(scr.top() + scr.height() * 0.55 - self.height() / 2),
        )

    def _restore_geometry(self) -> None:
        self._apply_scale()
        scr = QApplication.primaryScreen().availableGeometry()
        if "x" in self.cfg and "y" in self.cfg:
            self.move(int(self.cfg["x"]), int(self.cfg["y"]))
            if not scr.intersects(self.frameGeometry()):
                self.move(*self._home_xy(scr))
        else:
            self.move(*self._home_xy(scr))
        self._layout_accessories()

    def _queue_save(self) -> None:
        self._save_timer.start()

    def _save_geometry(self) -> None:
        self.cfg.update(
            {
                "x": self.x(),
                "y": self.y(),
                "scale": self.scale,
                "gif": str(self.gif_path),
            }
        )
        save_config(self.cfg)
        # 顺手把两个界面窗口的当前位置也落盘：用户拖过就用自己的位置，
        # 没拖过也写一份当前坐标，重启后不会跳位置。
        for win in (getattr(self, "panel", None), getattr(self, "bag_window", None)):
            if win is not None and win.isVisible():
                win._save_pos()  # DragMixin 提供，写到 cfg 的 panel_pos/bag_pos

    # ---------------- 退出 ----------------
    def _quit(self) -> None:
        # 退出必须是幂等的：关闭窗口、托盘、自动退出定时器都可能再次触发它。
        # 第二次跑时界面已经隐藏，再存一次会把面板位置记录覆盖掉。
        if self._quitting:
            return
        self._quitting = True

        self._save_geometry()
        self.save_stats()
        self._walk_timer.stop()
        self._act_timer.stop()
        self._minute_timer.stop()
        self._second_timer.stop()
        self.movie.stop()
        for w in (
            getattr(self, "_work_ui", None),
            getattr(self, "panel", None),
            getattr(self, "bag_window", None),
        ):
            if w is not None:
                w.hide()
        for lbl in getattr(self, "_accessories", []):
            lbl.hide()
        if hasattr(self, "tray"):
            self.tray.hide()
        QApplication.quit()

    def closeEvent(self, e) -> None:
        self._quit()
        e.accept()
