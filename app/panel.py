"""主界面（左右双栏、四个分页）。"""

from __future__ import annotations

import time
from functools import partial

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .assets import app_icon, panel_bg_pixmap
from .constants import (
    ACTIONS,
    AFFECTION_PER_LEVEL,
    APP_NAME,
    PANEL_UI_SCALES,
    QUICK_CHATS,
    STAT_KEYS,
    STAT_MAX,
    STAT_NAMES,
    TABS,
)
from .content import ACHIEVEMENTS, BAG_TABS, CHECKIN_REWARDS, DAILY_TASKS, SHOP_ITEMS
from .theme import bar_color, level_bar_color, panel_ui_qss
from .widgets import (
    ActionButton,
    AutoHeightLabel,
    ClickLabel,
    DragMixin,
    PaintedCard,
    PetPreview,
    attach_drag,
    make_drag_bar,
)


# ==========================================================================
# 主界面
# ==========================================================================
class MainPanel(DragMixin, QWidget):
    """主界面：左栏养成操作，右栏互动 / 商店 / 任务 / 成就。"""

    _pos_key = "panel_pos"
    PREVIEW_BASE = (112, 140)
    PREVIEW_SCALE = 2.0

    def __init__(self, pet) -> None:
        super().__init__()
        self._init_drag()
        self.pet = pet
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(f"{APP_NAME} 主界面 · {self.pet.name}")
        _ic = app_icon()
        if _ic is not None:
            self.setWindowIcon(_ic)
        self.ui_scale = float(self.pet.cfg.get("ui_scale", 1.0) or 1.0)
        self.ui_scale = min(PANEL_UI_SCALES[-1], max(PANEL_UI_SCALES[0], self.ui_scale))
        self.setFixedWidth(self._target_width())
        self.setStyleSheet(panel_ui_qss(self.ui_scale))
        self._bg = panel_bg_pixmap()
        self._bg_scaled: QPixmap | None = None
        self._bg_key: tuple | None = None

        self._shop_rows: dict[str, dict] = {}
        self.buttons: dict[str, ActionButton] = {}
        self.bars: dict[str, QProgressBar] = {}
        self.home_bars: dict[str, QProgressBar] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        self.drag_bar = make_drag_bar(self, "按住这里拖动")
        attach_drag(self, self.drag_bar, self._pos_key)
        # 三个外观开关放在顶部导航栏（原来在左栏底部）
        self.sw_motion = QPushButton("🌬 呼吸", self.drag_bar)
        self.sw_wander = QPushButton("🚶 游走", self.drag_bar)
        self.sw_actions = QPushButton("🎬 动作", self.drag_bar)
        for _b in (self.sw_motion, self.sw_wander, self.sw_actions):
            _b.setObjectName("Switch")
            _b.setCheckable(True)
            _b.setCursor(Qt.PointingHandCursor)
            self.drag_bar.extra_row.addWidget(_b)
        self.sw_motion.toggled.connect(self._on_motion_toggled)
        self.sw_wander.toggled.connect(self._on_wander_toggled)
        self.sw_actions.toggled.connect(self._on_actions_toggled)

        self.btn_settings = QPushButton("⚙ 设置", self.drag_bar)
        self.btn_settings.setObjectName("Gear")
        self.btn_settings.setCursor(Qt.PointingHandCursor)
        self.btn_settings.setToolTip("设置（Ctrl+,）")
        self.btn_settings.clicked.connect(lambda: self.pet.open_settings())
        self.drag_bar.extra_row.addWidget(self.btn_settings)
        self.btn_close = QPushButton("✕", self.drag_bar)
        self.btn_close.setObjectName("CloseBtn")
        self.btn_close.setFixedWidth(26)
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.setToolTip("关闭主界面（Esc）")
        self.btn_close.clicked.connect(self.hide)
        self.drag_bar.extra_row.addWidget(self.btn_close)
        root.addWidget(self.drag_bar)

        body = QHBoxLayout()
        body.setContentsMargins(8, 0, 8, 8)
        body.setSpacing(12)
        root.addLayout(body, 1)

        left_card = self._build_left()
        self.left_scroll = QScrollArea(self)
        self.left_scroll.setObjectName("Scroll")
        self.left_scroll.setFrameShape(QFrame.NoFrame)
        self.left_scroll.setWidgetResizable(True)
        self.left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.left_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.left_scroll.setWidget(left_card)
        body.addWidget(self.left_scroll)

        # 右栏默认不显示，点左栏的导航按钮才出来
        self.right_visible = False
        self.right = self._build_right()
        self.right.setVisible(False)
        body.addWidget(self.right, 1)

        self.pet.statsChanged.connect(self.refresh)
        self.pet.gameChanged.connect(self.refresh)
        for sig in ("motionChanged", "wanderChanged", "actionsChanged"):
            s = getattr(self.pet, sig, None)
            if s is not None:
                s.connect(self._sync_switches)
        self.refresh()
        self._fit_height()

    # ---- 布局 ----
    def _left_width(self) -> int:
        return int(round(372 * self.ui_scale))

    def _right_width(self) -> int:
        # 右栏至少 340：再窄商店描述会挤成好几行
        return max(340, int(round(360 * self.ui_scale)))

    def _target_width(self) -> int:
        w = self._left_width() + 16  # 左右边距
        if getattr(self, "right_visible", False):
            w += 12 + self._right_width()  # 栏间距 + 右栏
        return w

    def _panel_height(self) -> int:
        """优先跟着内容走，但不超过屏幕可用高度。"""
        limit = max(360, self._screen_geom().height() - 80)
        want = max(560, int(round(880 * self.ui_scale)))
        return min(limit, want)

    def _relayout(self) -> None:
        """右栏开关、界面缩放都走这里：重算宽度并让左栏可滚动。"""
        if not hasattr(self, "left_scroll"):
            return
        FREE = 16777215
        self.setMinimumWidth(0)
        self.setMaximumWidth(FREE)
        self.setMinimumHeight(0)
        self.setMaximumHeight(FREE)
        self.left_scroll.setFixedWidth(self._left_width())
        # 卡片至少要能装下全部内容：不够就出滚动条，绝不压缩成重叠
        lay = self.left_card.layout()
        if lay is not None:
            lay.activate()
            self.left_card.setMinimumHeight(max(1, lay.minimumSize().height()))
        self.right.setVisible(self.right_visible)
        self.setFixedSize(self._target_width(), self._panel_height())
        self.sync_preview_scale()

    def _show_page(self, index: int) -> None:
        """点导航按钮：同一个再点一次就收起右栏。"""
        if self.right_visible and self.stack.currentIndex() == index:
            self.right_visible = False
        else:
            self.right_visible = True
            self.stack.setCurrentIndex(index)
        self._relayout()
        self._sync_nav()

    def _sync_nav(self) -> None:
        for i, b in enumerate(getattr(self, "nav_buttons", [])):
            blocker = QSignalBlocker(b)
            b.setChecked(self.right_visible and self.stack.currentIndex() == i)
            del blocker

    def _build_left(self) -> QWidget:
        card = PaintedCard()
        self.left_card = card
        lay = QVBoxLayout(card)
        lay.setSizeConstraint(QLayout.SetMinimumSize)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(7)

        head = QHBoxLayout()
        head.setSpacing(6)
        self.lbl_name = ClickLabel(self.pet.name, self.pet.rename, card)
        self.lbl_name.setObjectName("Title")
        self.lbl_name.setToolTip("点一下改昵称")
        head.addWidget(self.lbl_name)
        self.btn_rename = QPushButton("改名", card)
        self.btn_rename.setObjectName("Quick")
        self.btn_rename.setFixedWidth(44)
        self.btn_rename.setCursor(Qt.PointingHandCursor)
        self.btn_rename.clicked.connect(self.pet.rename)
        head.addWidget(self.btn_rename)
        self.lbl_lv = QLabel("Lv.1", card)
        self.lbl_lv.setObjectName("LvBadge")
        head.addWidget(self.lbl_lv)
        head.addStretch(1)
        self.lbl_coins = QLabel("0", card)
        self.lbl_coins.setObjectName("CoinBox")
        head.addWidget(self.lbl_coins)
        lay.addLayout(head)

        self.preview = PetPreview(self.pet, 224, 280, card)
        self.preview.setToolTip(f"这是{self.pet.name}本尊（固定 200% 显示）")
        prow = QHBoxLayout()
        prow.addStretch(1)
        prow.addWidget(self.preview)
        prow.addStretch(1)
        lay.addLayout(prow)
        self.sync_preview_scale()

        self.bar_level = QProgressBar(card)
        self.bar_level.setObjectName("Bar")
        self.bar_level.setRange(0, 100)
        self.bar_level.setFixedHeight(11)
        self.bar_level.setTextVisible(False)
        lay.addWidget(self.bar_level)
        self.lbl_level = QLabel("", card)
        self.lbl_level.setObjectName("Sub")
        lay.addWidget(self.lbl_level)

        self.lbl_dialogue = AutoHeightLabel("", card, max_h=92)
        self.lbl_dialogue.setObjectName("Dialogue")
        lay.addWidget(self.lbl_dialogue)

        self.lbl_status = QLabel("", card)
        self.lbl_status.setObjectName("Status")
        lay.addWidget(self.lbl_status)

        grid = QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(3)
        for row, key in enumerate(STAT_KEYS):
            icon = QLabel(STAT_NAMES[key], card)
            icon.setObjectName("Name")
            icon.setFixedWidth(34)
            bar = QProgressBar(card)
            bar.setObjectName("Bar")
            bar.setRange(0, STAT_MAX)
            bar.setFixedHeight(14)
            bar.setStyleSheet(f"#Bar::chunk {{ background: {bar_color(key)}; }}")
            grid.addWidget(icon, row, 0)
            grid.addWidget(bar, row, 1)
            self.bars[key] = bar
        grid.setColumnStretch(1, 1)
        lay.addLayout(grid)

        act_grid = QGridLayout()
        act_grid.setHorizontalSpacing(7)
        act_grid.setVerticalSpacing(7)
        for i, (icon, title, sub, method) in enumerate(ACTIONS):
            btn = ActionButton(icon, title, sub, card, key=method.replace("_act_", ""))
            btn.clicked.connect(partial(self._call, method))
            act_grid.addWidget(btn, i // 3, i % 3)
            self.buttons[title] = btn
        lay.addLayout(act_grid)

        # 导航按钮：点一下在右边显示对应页面
        nav = QHBoxLayout()
        nav.setSpacing(5)
        self.nav_buttons: list[QPushButton] = []
        for i, name in enumerate(TABS):
            b = QPushButton(name, card)
            b.setObjectName("Nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(partial(self._show_page, i))
            nav.addWidget(b, 1)
            self.nav_buttons.append(b)
        lay.addLayout(nav)

        quick = QHBoxLayout()
        quick.setSpacing(5)
        for text, kind in QUICK_CHATS:
            b = QPushButton(text, card)
            b.setObjectName("Quick")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(partial(self._quick_chat, kind))
            quick.addWidget(b)
        lay.addLayout(quick)

        inp = QHBoxLayout()
        inp.setSpacing(6)
        self.edit = QLineEdit(card)
        self.edit.setObjectName("Input")
        self.edit.setPlaceholderText("和我说点什么吧…")
        self.edit.returnPressed.connect(self._send_text)
        inp.addWidget(self.edit, 1)
        b_send = QPushButton("发送", card)
        b_send.setObjectName("Say")
        b_send.setCursor(Qt.PointingHandCursor)
        b_send.clicked.connect(self._send_text)
        inp.addWidget(b_send)
        lay.addLayout(inp)

        self._sync_switches()
        return card

    def _build_right(self) -> QWidget:
        card = QFrame(self)
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(9)

        self.stack = QStackedWidget(card)
        self.stack.addWidget(self._build_home_page())
        self.stack.addWidget(self._build_shop_page())
        self.stack.addWidget(self._build_task_page())
        self.stack.addWidget(self._build_ach_page())
        lay.addWidget(self.stack, 1)
        return card

    def _scroll_page(self) -> tuple[QWidget, QVBoxLayout]:
        holder = QWidget()
        lay = QVBoxLayout(holder)
        lay.setContentsMargins(2, 2, 6, 2)
        lay.setSpacing(8)
        scroll = QScrollArea()
        scroll.setObjectName("Scroll")
        scroll.setWidgetResizable(True)
        scroll.setWidget(holder)
        scroll.setMinimumHeight(200)
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(scroll)
        return page, lay

    def _build_home_page(self) -> QWidget:
        page, lay = self._scroll_page()

        bag_box = QFrame(page)
        bag_box.setObjectName("Soft")
        bl = QVBoxLayout(bag_box)
        bl.setContentsMargins(10, 8, 10, 8)
        bl.setSpacing(5)
        t = QLabel("背包", bag_box)
        t.setObjectName("ItemName")
        bl.addWidget(t)
        self.lbl_bag = QLabel("", bag_box)
        self.lbl_bag.setObjectName("ItemDesc")
        self.lbl_bag.setWordWrap(True)
        bl.addWidget(self.lbl_bag)
        row = QHBoxLayout()
        row.setSpacing(6)
        for tab in BAG_TABS:
            b = QPushButton(f"打开{tab}", bag_box)
            b.setObjectName("Use")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(partial(self._open_bag, tab))
            row.addWidget(b, 1)
        bl.addLayout(row)
        lay.addWidget(bag_box)

        tbox = QFrame(page)
        tbox.setObjectName("Soft")
        tl = QVBoxLayout(tbox)
        tl.setContentsMargins(10, 8, 10, 8)
        tl.setSpacing(4)
        t2 = QLabel("今日进度", tbox)
        t2.setObjectName("ItemName")
        tl.addWidget(t2)
        self.lbl_today = QLabel("", tbox)
        self.lbl_today.setObjectName("ItemDesc")
        self.lbl_today.setWordWrap(True)
        tl.addWidget(self.lbl_today)
        lay.addWidget(tbox)

        tip = QLabel(
            "小提示\n"
            "· 点「喂食」会打开背包让你挑食物，食物可以留着慢慢喂\n"
            "· 点「游玩」会自动挑加成最高的玩具，没有玩具时会带你开背包\n"
            "· Ctrl+B 打开背包　Ctrl+F 专注 25 分钟　Ctrl+O 开关本窗口\n"
            "· 按住宠物会变扁，松手回弹；连点可以一直按\n"
            "· 不想让它自己走动，在设置或右键菜单里关掉「自动游走」",
            page,
        )
        tip.setObjectName("ItemDesc")
        tip.setWordWrap(True)
        lay.addWidget(tip)

        st_title = QLabel("当前状态", page)
        st_title.setObjectName("ItemName")
        lay.addWidget(st_title)
        sgrid = QGridLayout()
        sgrid.setHorizontalSpacing(8)
        sgrid.setVerticalSpacing(4)
        for row_i, key in enumerate(STAT_KEYS):
            nm = QLabel(STAT_NAMES[key], page)
            nm.setObjectName("Name")
            nm.setFixedWidth(30)
            bar = QProgressBar(page)
            bar.setObjectName("Bar")
            bar.setRange(0, STAT_MAX)
            bar.setFixedHeight(13)
            bar.setStyleSheet(f"#Bar::chunk {{ background: {bar_color(key)}; }}")
            sgrid.addWidget(nm, row_i, 0)
            sgrid.addWidget(bar, row_i, 1)
            self.home_bars[key] = bar
        sgrid.setColumnStretch(1, 1)
        lay.addLayout(sgrid)
        lay.addStretch(1)
        return page

    def _build_shop_page(self) -> QWidget:
        page, lay = self._scroll_page()
        titles = {
            "food": "食物",
            "toy": "玩具",
            "cosmetic": "装扮",
            "permanent": "永久升级",
            "consumable": "道具",
        }
        order = ("food", "toy", "cosmetic", "permanent", "consumable")
        for kind in order:
            items = [k for k, v in SHOP_ITEMS.items() if v["kind"] == kind]
            if not items:
                continue
            head = QLabel(titles[kind], page)
            head.setObjectName("ItemName")
            lay.addWidget(head)
            for key in items:
                lay.addWidget(self._shop_row(page, key))
        lay.addStretch(1)
        return page

    def _shop_row(self, parent: QWidget, key: str) -> QWidget:
        item = SHOP_ITEMS[key]
        row = QFrame(parent)
        row.setObjectName("ShopRow")
        h = QHBoxLayout(row)
        h.setContentsMargins(9, 6, 9, 6)
        h.setSpacing(8)
        icon = QLabel(item.get("emoji", "❔"), row)
        icon.setFixedWidth(28)
        icon.setAlignment(Qt.AlignCenter)
        h.addWidget(icon)
        col = QVBoxLayout()
        col.setSpacing(1)
        nm = QLabel(item["name"], row)
        nm.setObjectName("ItemName")
        col.addWidget(nm)
        ds = QLabel(item.get("desc", ""), row)
        ds.setObjectName("ItemDesc")
        ds.setWordWrap(True)
        col.addWidget(ds)
        h.addLayout(col, 1)
        price = QLabel("", row)
        price.setObjectName("Price")
        h.addWidget(price)
        btn = QPushButton("", row)
        btn.setObjectName("Buy")
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(partial(self.pet.buy_item, key))
        h.addWidget(btn)
        self._shop_rows[key] = {"price": price, "btn": btn}
        return row

    def _build_task_page(self) -> QWidget:
        page, lay = self._scroll_page()
        title = QLabel("每日任务", page)
        title.setObjectName("ItemName")
        lay.addWidget(title)
        self.task_rows: dict[str, dict] = {}
        for key, name, counter, target, reward in DAILY_TASKS:
            row = QFrame(page)
            row.setObjectName("ShopRow")
            h = QHBoxLayout(row)
            h.setContentsMargins(9, 6, 9, 6)
            nm = QLabel(name, row)
            nm.setObjectName("TaskRow")
            h.addWidget(nm, 1)
            st = QLabel("", row)
            st.setObjectName("ItemDesc")
            h.addWidget(st)
            self.task_rows[key] = {"state": st}
            lay.addWidget(row)

        sign = QFrame(page)
        sign.setObjectName("Soft")
        sl = QVBoxLayout(sign)
        sl.setContentsMargins(10, 8, 10, 8)
        sl.setSpacing(5)
        self.lbl_streak = QLabel("", sign)
        self.lbl_streak.setObjectName("ItemDesc")
        self.lbl_streak.setWordWrap(True)
        sl.addWidget(self.lbl_streak)
        self.btn_checkin = QPushButton("每日签到", sign)
        self.btn_checkin.setObjectName("Checkin")
        self.btn_checkin.setCursor(Qt.PointingHandCursor)
        self.btn_checkin.clicked.connect(lambda: self.pet.checkin(manual=True))
        sl.addWidget(self.btn_checkin)
        lay.addWidget(sign)
        lay.addStretch(1)
        return page

    def _build_ach_page(self) -> QWidget:
        page, lay = self._scroll_page()
        self.ach_rows: dict[str, QLabel] = {}
        for key, name, desc, counter, target, reward, bonus in ACHIEVEMENTS:
            row = QFrame(page)
            row.setObjectName("AchRow")
            h = QHBoxLayout(row)
            h.setContentsMargins(9, 5, 9, 5)
            col = QVBoxLayout()
            col.setSpacing(0)
            nm = QLabel(name, row)
            nm.setObjectName("AccName")
            col.addWidget(nm)
            ds = QLabel(desc + (f"（{bonus}）" if bonus else ""), row)
            ds.setObjectName("AccDesc")
            ds.setWordWrap(True)
            col.addWidget(ds)
            h.addLayout(col, 1)
            st = QLabel("", row)
            h.addWidget(st)
            self.ach_rows[key] = st
            lay.addWidget(row)
        lay.addStretch(1)
        return page

    # ---- 行为 ----
    def _call(self, method: str) -> None:
        """ACTIONS 里存的是面板方法名，映射到 Pet 的同名行为。"""
        target = getattr(self, method, None)
        if target is None:
            target = getattr(self.pet, method.lstrip("_"), None)
        if target is not None:
            target()

    def _act_feed(self) -> None:
        self.pet.feed()

    def _act_play(self) -> None:
        self.pet.play()

    def _act_work(self) -> None:
        self.pet.toggle_work()

    def _act_rest(self) -> None:
        self.pet.toggle_rest()

    def _act_bathe(self) -> None:
        self.pet.bathe()

    def _act_gift(self) -> None:
        self.pet.gift()

    def _open_bag(self, bag: str) -> None:
        self.pet.bag_window.toggle(bag)

    def _quick_chat(self, kind: str) -> None:
        if kind == "love":
            self.pet.praise()
        elif kind == "pet":
            self.pet.pet_head()
        elif kind == "ask":
            self.pet.user_says("你在干嘛？")
        else:
            self.pet.user_says("今天怎么样？")

    def _send_text(self) -> None:
        text = self.edit.text().strip()
        if not text:
            return
        self.edit.clear()
        self.pet.user_says(text)

    def _on_motion_toggled(self, on: bool) -> None:
        if on != self.pet.motion_enabled:
            self.pet.set_motion(on)

    def _on_wander_toggled(self, on: bool) -> None:
        if on != self.pet.wander_enabled:
            self.pet.set_wander(on)

    def _on_actions_toggled(self, on: bool) -> None:
        if on != self.pet.actions_enabled:
            self.pet.set_actions(on)

    def _sync_switches(self) -> None:
        for btn, val in (
            (self.sw_motion, self.pet.motion_enabled),
            (self.sw_wander, self.pet.wander_enabled),
            (self.sw_actions, self.pet.actions_enabled),
        ):
            blocker = QSignalBlocker(btn)
            btn.setChecked(bool(val))
            del blocker

    # ---- 刷新 ----
    def refresh(self) -> None:
        s, g = self.pet.stats, self.pet.game
        self.lbl_name.setText(self.pet.name)
        self.lbl_lv.setText(f"Lv.{s.level}")
        self.lbl_coins.setText(f"🪙 {s.coins}")
        self.lbl_dialogue.setText(self.pet.last_reply)
        self.lbl_status.setText(f"状态：{s.mood_face}")

        need = AFFECTION_PER_LEVEL * s.level
        self.bar_level.setValue(s.level_progress())
        self.bar_level.setStyleSheet(
            f"#Bar::chunk {{ background: {level_bar_color()}; }}"
        )
        self.lbl_level.setText(
            f"好感 {int(s.affection)} / {int(need)}　"
            f"距 Lv.{s.level + 1} 还差 {int(s.to_next_level())}"
        )

        for key, bar in self.bars.items():
            bar.setValue(int(s.get_stat(key)))
            bar.setStyleSheet(f"#Bar::chunk {{ background: {bar_color(key)}; }}")
        for key, bar in self.home_bars.items():
            bar.setValue(int(s.get_stat(key)))

        foods = g.food_kinds()
        toys = sum(
            1
            for k in g.inventory
            if g.stock(k) > 0 and SHOP_ITEMS.get(k, {}).get("kind") == "toy"
        )
        acc = SHOP_ITEMS.get(g.accessory or "", {}).get("name", "无")
        self.lbl_bag.setText(f"食物 {foods} 种　玩具 {toys} 种　装扮 {acc}")

        done = sum(
            1
            for k, name, counter, target, reward in DAILY_TASKS
            if g.count(counter) >= target
        )
        self.lbl_today.setText(
            f"每日任务 {done}/{len(DAILY_TASKS)}　连续签到 {g.streak} 天"
        )

        self.buttons["喂食"].set_state("喂食", f"食物 {foods}")
        self.buttons["游玩"].set_state("游玩", f"玩具 {toys}")
        work_sub = "点我收工" if self.pet.working else "赚金币"
        self.buttons["工作"].set_state("工作", work_sub)
        self.buttons["休息"].set_state(
            "叫醒" if self.pet.resting else "休息",
            "叫醒它" if self.pet.resting else "恢复精力",
        )

        for key, item_view in self._shop_rows.items():
            item = SHOP_ITEMS[key]
            price = g.price_of(key)
            item_view["price"].setText(f"{price} 金币")
            btn = item_view["btn"]
            kind = item["kind"]
            if kind in ("food", "toy"):
                btn.setText(f"购买 ({g.stock(key)})")
                btn.setEnabled(s.coins >= price)
            elif kind == "cosmetic":
                if g.owns(key):
                    btn.setText("已拥有")
                    btn.setEnabled(False)
                else:
                    btn.setText("购买")
                    btn.setEnabled(s.coins >= price)
            elif kind == "permanent":
                if g.owns(key):
                    btn.setText("已升级")
                    btn.setEnabled(False)
                else:
                    btn.setText("升级")
                    btn.setEnabled(s.coins >= price)
            else:
                btn.setText("购买")
                btn.setEnabled(s.coins >= price)

        for key, name, counter, target, reward in DAILY_TASKS:
            cur = min(target, g.count(counter))
            row = self.task_rows[key]
            ok = g.count(counter) >= target
            row["state"].setText(f"{cur}/{target}" + ("  ✓" if ok else ""))
            row["state"].setObjectName("Done" if ok else "ItemDesc")
            row["state"].style().polish(row["state"])

        self.lbl_streak.setText(
            f"连续签到 {g.streak} 天，"
            f"下次奖励 {CHECKIN_REWARDS[min(g.streak, len(CHECKIN_REWARDS) - 1)]} 金币"
        )
        self.btn_checkin.setEnabled(g.last_login != time.strftime("%Y-%m-%d"))
        if not self.btn_checkin.isEnabled():
            self.btn_checkin.setText("今天已签到")

        for key, name, desc, counter, target, reward, bonus in ACHIEVEMENTS:
            st = self.ach_rows[key]
            if g.has(key):
                st.setText("✓ 已达成")
                st.setObjectName("Got")
            else:
                st.setText(f"{min(target, g.count(counter))}/{target}")
                st.setObjectName("ItemDesc")
            st.style().polish(st)

    def set_log(self, text: str) -> None:
        """提示条已按需求移除；保留方法签名，调用方不用改。"""

    # ---- 尺寸 / 主题 ----
    def sync_preview_scale(self) -> None:
        """主界面立绘固定 200% 显示，不随宠物/界面缩放变化。"""
        if not hasattr(self, "preview"):
            return
        w, h = self.PREVIEW_BASE
        self.preview.set_box(
            round(w * self.PREVIEW_SCALE), round(h * self.PREVIEW_SCALE)
        )
        self.preview.set_animated(self.isVisible())

    def _fit_height(self, scr=None) -> None:
        scr = scr or self._screen_geom()
        limit = max(360, scr.height() - 80)
        self.setMinimumHeight(0)
        self.setMaximumHeight(limit)
        if self.height() > limit:
            self.setFixedSize(self.width(), limit)

    def set_ui_scale(self, scale: float) -> None:
        """缩放整个主界面（含字体），窗口位置保持中心不动。"""
        scale = min(PANEL_UI_SCALES[-1], max(PANEL_UI_SCALES[0], float(scale)))
        if abs(scale - self.ui_scale) < 0.001:
            return
        center = self.frameGeometry().center()
        FREE = 16777215
        self.setMinimumWidth(0)
        self.setMaximumWidth(FREE)
        self.setMinimumHeight(0)
        self.setMaximumHeight(FREE)

        self.ui_scale = scale
        self.setStyleSheet(panel_ui_qss(scale))
        if self.layout() is not None:
            self.layout().activate()
        self._relayout()
        self.move(center.x() - self.width() // 2, center.y() - self.height() // 2)
        self.refresh()

    def apply_theme(self) -> None:
        self.setStyleSheet(panel_ui_qss(self.ui_scale))
        if hasattr(self, "left_card"):
            self.left_card.update()  # 自绘卡片要重画才会换色
        self.refresh()

    # ---- 显示 ----
    def paintEvent(self, _e) -> None:  # noqa: N802
        bg = getattr(self, "_bg", None)
        if bg is None or bg.isNull():
            return
        key = (bg.cacheKey(), self.width(), self.height())
        if key != self._bg_key:
            self._bg_key = key
            self._bg_scaled = bg.scaled(
                self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
            )
        pm = self._bg_scaled
        if pm is None or pm.isNull():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(
            (self.width() - pm.width()) // 2, (self.height() - pm.height()) // 2, pm
        )

    def _restore_pos(self) -> None:
        pos = self.pet.cfg.get(self._pos_key)
        scr = self._screen_geom()
        if isinstance(pos, list) and len(pos) == 2:
            x, y = int(pos[0]), int(pos[1])
        else:
            x = scr.center().x() - self.width() // 2
            y = scr.center().y() - self.height() // 2
        x = max(scr.left(), min(x, scr.right() - self.width()))
        y = max(scr.top(), min(y, scr.bottom() - self.height()))
        self.move(x, y)

    def popup(self) -> None:
        self._relayout()
        if not self.isVisible():
            self._restore_pos()
        self.show()
        self.raise_()
        self.activateWindow()
        self.sync_preview_scale()
        self.refresh()

    def toggle(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.popup()

    def showEvent(self, e) -> None:  # noqa: N802
        super().showEvent(e)
        if hasattr(self, "preview"):
            self.preview.set_animated(True)

    def hideEvent(self, e) -> None:  # noqa: N802
        super().hideEvent(e)
        if hasattr(self, "preview"):
            self.preview.set_animated(False)
