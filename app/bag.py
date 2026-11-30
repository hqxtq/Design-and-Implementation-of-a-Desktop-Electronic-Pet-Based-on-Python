"""背包窗口。"""

from __future__ import annotations

from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .assets import app_icon
from .constants import APP_NAME
from .content import BAG_TABS, SHOP_ITEMS
from .theme import panel_ui_qss
from .widgets import DragMixin, attach_drag, make_drag_bar


# ==========================================================================
# 背包窗口
# ==========================================================================
class BagWindow(DragMixin, QWidget):
    """背包：食物 / 玩具 / 装扮。点主界面的按钮再点一次可以关掉。"""

    _pos_key = "bag_pos"

    def __init__(self, pet) -> None:
        super().__init__()
        self._init_drag()
        self.pet = pet
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(f"{APP_NAME} 背包")
        _ic = app_icon()
        if _ic is not None:
            self.setWindowIcon(_ic)
        self.setStyleSheet(panel_ui_qss(1.0))
        self.setFixedWidth(360)
        self._tab = BAG_TABS[0]

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        self.drag_bar = make_drag_bar(self, "按住拖动")
        attach_drag(self, self.drag_bar, self._pos_key)
        self.btn_close = QPushButton("✕", self.drag_bar)
        self.btn_close.setObjectName("CloseBtn")
        self.btn_close.setFixedWidth(26)
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.setToolTip("关闭背包（Esc / Ctrl+B）")
        self.btn_close.clicked.connect(self.hide)
        self.drag_bar.extra_row.addWidget(self.btn_close)
        root.addWidget(self.drag_bar)

        card = QFrame(self)
        card.setObjectName("Card")
        root.addWidget(card)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 10, 12, 12)
        lay.setSpacing(8)

        tabs = QHBoxLayout()
        tabs.setSpacing(6)
        self.tab_buttons: list[QPushButton] = []
        for name in BAG_TABS:
            b = QPushButton(name, card)
            b.setObjectName("Tab")
            b.setCheckable(True)
            b.setChecked(name == self._tab)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(partial(self._switch, name))
            tabs.addWidget(b, 1)
            self.tab_buttons.append(b)
        lay.addLayout(tabs)

        self.holder = QWidget(card)
        self.list_lay = QVBoxLayout(self.holder)
        self.list_lay.setContentsMargins(0, 0, 4, 0)
        self.list_lay.setSpacing(6)
        scroll = QScrollArea(card)
        scroll.setObjectName("Scroll")
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.holder)
        lay.addWidget(scroll, 1)

        self.lbl_tip = QLabel("", card)
        self.lbl_tip.setObjectName("ItemDesc")
        self.lbl_tip.setWordWrap(True)
        lay.addWidget(self.lbl_tip)

        self.pet.gameChanged.connect(self._rebuild)
        self._rebuild()

    # ---- 行为 ----
    def _switch(self, name: str) -> None:
        self._tab = name
        for b, tab in zip(self.tab_buttons, BAG_TABS):
            b.setChecked(tab == name)
        self._rebuild()

    def _rebuild(self) -> None:
        while self.list_lay.count():
            item = self.list_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        rows = self.pet.game.bag_items(self._tab)
        if not rows:
            empty = QLabel(f"{self._tab}里还空着，去商店逛逛吧～", self.holder)
            empty.setObjectName("Empty")
            empty.setAlignment(Qt.AlignCenter)
            self.list_lay.addWidget(empty)
        else:
            for key, count in rows:
                self.list_lay.addWidget(self._row(key, count))
        self.list_lay.addStretch(1)

        if self._tab == "装扮":
            self.lbl_tip.setText("点「佩戴」戴上，点「脱下」收起；买下即入衣柜。")
        elif self._tab == "玩具":
            self.lbl_tip.setText("点「玩」消耗 1 个玩具，心情会变好。")
        else:
            self.lbl_tip.setText("点「吃」喂它一个，会加饱食和心情。")
        self._fit()

    def _row(self, key: str, count: int) -> QWidget:
        item = SHOP_ITEMS[key]
        row = QFrame(self.holder)
        row.setObjectName("BagCard")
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
        nm.setObjectName("BagName")
        col.addWidget(nm)
        ds = QLabel(item.get("desc", ""), row)
        ds.setObjectName("BagDesc")
        ds.setWordWrap(True)
        col.addWidget(ds)
        h.addLayout(col, 1)

        if count > 1:
            num = QLabel(f"×{count}", row)
            num.setObjectName("BagNum")
            h.addWidget(num)

        if self._tab == "装扮":
            worn = self.pet.game.accessory == key
            b = QPushButton("脱下" if worn else "佩戴", row)
            b.setObjectName("Use")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(partial(self.pet.toggle_equip, key))
            h.addWidget(b)
        else:
            b = QPushButton("吃" if self._tab == "食物" else "玩", row)
            b.setObjectName("Use")
            b.setCursor(Qt.PointingHandCursor)
            if self._tab == "食物":
                b.clicked.connect(partial(self.pet.use_food, key))
            else:
                b.clicked.connect(partial(self.pet.use_toy, key))
            h.addWidget(b)
            d = QPushButton("丢弃", row)
            d.setObjectName("Drop")
            d.setCursor(Qt.PointingHandCursor)
            d.clicked.connect(partial(self.pet.discard_item, key))
            h.addWidget(d)
        return row

    def apply_theme(self) -> None:
        """换主题时重新套用样式表（背包窗口以前没有这一步，所以永远不变）。"""
        self.setStyleSheet(panel_ui_qss(1.0))
        self._rebuild()
        self.update()

    def _fit(self) -> None:
        self.adjustSize()
        h = min(self.sizeHint().height(), 520)
        self.setFixedSize(360, max(240, h))

    # ---- 显示 ----
    def open_bag(self, bag: str | None = None) -> None:
        if bag in BAG_TABS:
            self._tab = bag
            for b, tab in zip(self.tab_buttons, BAG_TABS):
                b.setChecked(tab == bag)
        self._rebuild()
        self._place_beside_panel()
        self.show()
        self.raise_()

    def toggle(self, bag: str | None = None) -> None:
        if self.isVisible() and (bag is None or bag == self._tab):
            self.hide()
            return
        self.open_bag(bag)

    def _place_beside_panel(self) -> None:
        """默认贴在主界面右边（没开主界面就放在屏幕中间）。"""
        pos = self.pet.cfg.get(self._pos_key)
        if isinstance(pos, list) and len(pos) == 2 and self._pos_valid(pos):
            self.move(int(pos[0]), int(pos[1]))
            return
        scr = self._screen_geom()
        panel = getattr(self.pet, "panel", None)
        if panel is not None and panel.isVisible():
            x = panel.x() + panel.width() + 12
            y = panel.y()
        else:
            x = scr.center().x() - self.width() // 2
            y = scr.center().y() - self.height() // 2
        x = max(scr.left(), min(x, scr.right() - self.width()))
        y = max(scr.top(), min(y, scr.bottom() - self.height()))
        self.move(x, y)

    def _pos_valid(self, pos) -> bool:
        scr = self._screen_geom()
        x, y = int(pos[0]), int(pos[1])
        return (
            scr.left() <= x <= scr.right() - 60 and scr.top() <= y <= scr.bottom() - 60
        )
