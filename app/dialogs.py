"""设置 / 角色选择 / 台词编辑三个对话框。"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from PySide6.QtWidgets import QFrame, QGridLayout
from .assets import app_icon
from .characters import Character
from .constants import (
    APP_NAME,
    NAME_MAX,
    PANEL_UI_LABELS,
    PANEL_UI_SCALES,
    TEXT_KINDS,
    TEXT_KIND_NAMES,
    TEXT_LEN_MAX,
)
from .texts import save_texts
from .theme import PALETTES, STYLES, theme_current, theme_qss

if TYPE_CHECKING:  # 只给类型标注用，避免循环导入
    from .pet import Pet


class TextEditorDialog(QDialog):
    """管理自定义台词：加一句 / 删一句，保存后点击宠物就会抽到。"""

    def __init__(self, pet: "Pet") -> None:
        super().__init__(pet.panel if pet.panel.isVisible() else pet)
        self.pet = pet
        self.setWindowTitle("自定义台词")
        _ic = app_icon()
        if _ic is not None:
            self.setWindowIcon(_ic)
        self.setStyleSheet(theme_qss())
        self.setMinimumWidth(420)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(9)

        self.kind_buttons: dict[str, QPushButton] = {}
        row = QHBoxLayout()
        row.setSpacing(6)
        for kind in TEXT_KINDS:
            b = QPushButton(TEXT_KIND_NAMES[kind], self)
            b.setObjectName("Tab")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(partial(self._switch, kind))
            row.addWidget(b)
            self.kind_buttons[kind] = b
        self.kind = "click"
        self.kind_buttons["click"].setChecked(True)
        root.addLayout(row)

        self.lbl_hint = QLabel(self)
        self.lbl_hint.setObjectName("ItemDesc")
        self.lbl_hint.setWordWrap(True)
        root.addWidget(self.lbl_hint)

        self.listw = QListWidget(self)
        self.listw.setObjectName("Scroll")
        self.listw.setFixedHeight(190)
        self.listw.setStyleSheet(
            "QListWidget { background: rgba(255,255,255,215);"
            " border: 1px solid rgba(228,200,238,170); border-radius: 12px;"
            " font-size: 12px; color: #59456b; padding: 4px; }"
        )
        root.addWidget(self.listw)

        add_row = QHBoxLayout()
        add_row.setSpacing(6)
        self.edit = QLineEdit(self)
        self.edit.setObjectName("Input")
        self.edit.setPlaceholderText(f"写一句它说的话（最多 {TEXT_LEN_MAX} 字）")
        self.edit.returnPressed.connect(self._add)
        add_row.addWidget(self.edit, 1)
        b_add = QPushButton("添加", self)
        b_add.setObjectName("Save")
        b_add.setCursor(Qt.PointingHandCursor)
        b_add.clicked.connect(self._add)
        add_row.addWidget(b_add)
        root.addLayout(add_row)

        dur_row = QHBoxLayout()
        dur_row.setSpacing(6)
        lbl_dur = QLabel("台词气泡显示", self)
        lbl_dur.setObjectName("ItemDesc")
        dur_row.addWidget(lbl_dur)
        self.cmb_bubble = QComboBox(self)
        for sec in (1.5, 2.0, 2.5, 3.0, 4.0, 5.0):
            self.cmb_bubble.addItem("%g 秒" % sec, float(sec))
        best = min(
            range(self.cmb_bubble.count()),
            key=lambda i: abs(float(self.cmb_bubble.itemData(i)) - self.pet.bubble_sec),
        )
        self.cmb_bubble.setCurrentIndex(best)
        self.cmb_bubble.currentIndexChanged.connect(
            lambda i: self.pet.set_bubble_sec(float(self.cmb_bubble.itemData(i)))
        )
        dur_row.addWidget(self.cmb_bubble, 1)
        root.addLayout(dur_row)

        tail = QHBoxLayout()
        tail.setSpacing(6)
        b_del = QPushButton("删除选中", self)
        b_del.setObjectName("Del")
        b_del.setCursor(Qt.PointingHandCursor)
        b_del.clicked.connect(self._remove)
        tail.addWidget(b_del)
        tail.addStretch(1)
        b_close = QPushButton("保存并关闭", self)
        b_close.setObjectName("Save")
        b_close.setCursor(Qt.PointingHandCursor)
        b_close.clicked.connect(self.accept)
        tail.addWidget(b_close)
        root.addLayout(tail)

        self._refresh()

    def _switch(self, kind: str) -> None:
        self.kind = kind
        for k, b in self.kind_buttons.items():
            b.setChecked(k == kind)
        self._refresh()

    def _refresh(self) -> None:
        hints = {
            "click": "点一下宠物时，会从下面这些句子里随机抽一句。",
            "idle": "宠物发呆时会随机说这些（留空则用默认台词）。",
            "eat": "它吃东西时会说这些（留空则用默认台词）。",
        }
        self.lbl_hint.setText(hints[self.kind])
        self.listw.clear()
        for i, line in enumerate(self.pet.texts.pools.get(self.kind, [])):
            item = QListWidgetItem(line)
            item.setData(Qt.UserRole, i)
            self.listw.addItem(item)
        if self.listw.count() == 0:
            item = QListWidgetItem("（还没有自定义台词）")
            item.setFlags(Qt.NoItemFlags)
            self.listw.addItem(item)

    def _add(self) -> None:
        text = self.edit.text()
        if not text.strip():
            return
        if not self.pet.texts.add(self.kind, text):
            self.lbl_hint.setText("这句已经有了，或者超出长度限制～")
            return
        self.edit.clear()
        self._save()
        self._refresh()

    def _remove(self) -> None:
        item = self.listw.currentItem()
        if item is None or not (item.flags() & Qt.ItemIsSelectable):
            return
        idx = item.data(Qt.UserRole)
        if self.pet.texts.remove(self.kind, idx):
            self._save()
            self._refresh()

    def _save(self) -> None:
        save_texts(self.pet.texts)
        self.pet.panel.set_log(
            f"自定义台词已保存（点击宠物 {len(self.pet.texts.pools['click'])} 句）"
        )


class CharacterChooser(QDialog):
    """角色选择：内置两个形象 + 自己上传的图片，点一下就换。"""

    def __init__(self, pet: "Pet", parent=None) -> None:
        super().__init__(parent or (pet.panel if pet.panel.isVisible() else pet))
        self.pet = pet
        self.setWindowTitle("选择角色")
        _ic = app_icon()
        if _ic is not None:
            self.setWindowIcon(_ic)
        self.setStyleSheet(theme_qss())
        self.setMinimumWidth(460)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(9)

        tip = QLabel("点一下角色卡片即可切换；也可以上传自己的图片生成新角色。", self)
        tip.setObjectName("ItemDesc")
        tip.setWordWrap(True)
        root.addWidget(tip)

        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(8)
        self.grid.setVerticalSpacing(8)
        holder = QWidget(self)
        holder.setLayout(self.grid)
        root.addWidget(holder)

        row = QHBoxLayout()
        row.setSpacing(6)
        b_up = QPushButton("＋ 上传图片做角色", self)
        b_up.setObjectName("Save")
        b_up.setCursor(Qt.PointingHandCursor)
        b_up.clicked.connect(self._upload)
        row.addWidget(b_up)
        row.addStretch(1)
        b_close = QPushButton("关闭", self)
        b_close.setObjectName("Del")
        b_close.setCursor(Qt.PointingHandCursor)
        b_close.clicked.connect(self.accept)
        row.addWidget(b_close)
        root.addLayout(row)

        self._refresh()

    def _refresh(self) -> None:
        while self.grid.count():
            it = self.grid.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        for i, c in enumerate(self.pet.characters.items):
            self.grid.addWidget(self._card(c), i // 3, i % 3)
        self.pet.panel.set_log(
            f"当前角色：{self.pet.characters.cur.name}"
            f"（共 {len(self.pet.characters.items)} 个）"
        )

    def _card(self, c: Character) -> QWidget:
        cur = c.id == self.pet.characters.current
        card = QFrame(self)
        card.setObjectName("BagCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(5)

        thumb = QLabel(card)
        thumb.setAlignment(Qt.AlignCenter)
        thumb.setFixedHeight(76)
        pm = QPixmap(str(c.gif))
        if not pm.isNull():
            thumb.setPixmap(
                pm.scaled(64, 76, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        lay.addWidget(thumb)

        name = QLabel(("✔ " if cur else "") + c.name, card)
        name.setObjectName("ItemName")
        name.setAlignment(Qt.AlignCenter)
        lay.addWidget(name)

        if cur:
            tag = QLabel("使用中", card)
            tag.setObjectName("Got")
            tag.setAlignment(Qt.AlignCenter)
            lay.addWidget(tag)
        else:
            btn = QPushButton("使用", card)
            btn.setObjectName("Use")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(partial(self._use, c.id))
            lay.addWidget(btn)
            if not self.pet.characters.is_builtin(c.id):
                dele = QPushButton("删除", card)
                dele.setObjectName("Drop")
                dele.setCursor(Qt.PointingHandCursor)
                dele.clicked.connect(partial(self._delete, c.id))
                lay.addWidget(dele)
        return card

    def _use(self, cid: str) -> None:
        self.pet.switch_character(cid)
        self._refresh()

    def _delete(self, cid: str) -> None:
        self.pet.delete_character(cid)
        self._refresh()

    def _upload(self) -> None:
        self.accept()
        self.pet.upload_character()


class SettingsDialog(QDialog):
    """设置：角色 / 显示大小 / 界面大小 / 光晕 / 昵称 / 自定义台词。"""

    def __init__(self, pet: "Pet") -> None:
        super().__init__(pet.panel if pet.panel.isVisible() else pet)
        self.pet = pet
        self.setWindowTitle(f"设置 · {APP_NAME}")
        _ic = app_icon()
        if _ic is not None:
            self.setWindowIcon(_ic)
        # 设置窗口固定用最原始的 甜梦/粉紫，不跟随主题
        self.setStyleSheet(theme_qss("soft", "dream"))
        self.setMinimumWidth(430)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        # --- 角色 ---
        sec = self._section(root, "角色", expanded=True)
        self.lbl_char = QLabel(self)
        self.lbl_char.setObjectName("ItemDesc")
        self.lbl_char.setWordWrap(True)
        sec.addWidget(self.lbl_char)
        char_row = QHBoxLayout()
        char_row.setSpacing(6)
        b_choose = QPushButton("选择角色", self)
        b_choose.setObjectName("Save")
        b_choose.setCursor(Qt.PointingHandCursor)
        b_choose.clicked.connect(self._open_chars)
        char_row.addWidget(b_choose)
        b_upload = QPushButton("＋ 上传图片做角色", self)
        b_upload.setObjectName("Use")
        b_upload.setCursor(Qt.PointingHandCursor)
        b_upload.clicked.connect(self._upload_char)
        char_row.addWidget(b_upload)
        char_row.addStretch(1)
        sec.addLayout(char_row)

        # --- 显示大小 ---
        sec = self._section(root, "显示大小")
        size_row = QHBoxLayout()
        size_row.setSpacing(6)
        self.size_buttons: dict[float, QPushButton] = {}
        for label, val in (
            ("小", 0.6),
            ("中", 0.8),
            ("标准", 1.0),
            ("大", 1.3),
            ("特大", 1.6),
            ("超大", 2.0),
        ):
            b = QPushButton(f"{label}\n{int(val * 100)}%", self)
            b.setObjectName("Tab")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(partial(self._set_scale, val))
            size_row.addWidget(b)
            self.size_buttons[val] = b
        sec.addLayout(size_row)

        self.slider = QSlider(Qt.Horizontal, self)
        self.slider.setRange(40, 250)
        self.slider.setSingleStep(5)
        self.slider.setValue(int(round(self.pet.scale * 100)))
        self.slider.valueChanged.connect(self._on_slider)
        sec.addWidget(self.slider)

        self.lbl_size = QLabel(self)
        self.lbl_size.setObjectName("ItemDesc")
        sec.addWidget(self.lbl_size)

        # --- 界面大小 ---
        sec = self._section(root, "界面大小")
        ui_row = QHBoxLayout()
        ui_row.setSpacing(6)
        self.ui_buttons: dict[float, QPushButton] = {}
        for val in PANEL_UI_SCALES:
            b = QPushButton(f"{PANEL_UI_LABELS[val]}\n{int(val * 100)}%", self)
            b.setObjectName("Tab")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(partial(self._set_ui_scale, val))
            ui_row.addWidget(b)
            self.ui_buttons[val] = b
        sec.addLayout(ui_row)
        self.lbl_ui = QLabel(self)
        self.lbl_ui.setObjectName("ItemDesc")
        sec.addWidget(self.lbl_ui)

        # --- 外观 ---
        sec = self._section(root, "外观")
        self.chk_motion = QCheckBox("呼吸起伏（关掉它就完全静止）", self)
        self.chk_motion.setChecked(self.pet.motion_enabled)
        self.chk_motion.toggled.connect(self._set_motion)
        sec.addWidget(self.chk_motion)
        self.cmb_motion = self._speed_row(
            sec, self.pet.motion_speed, self._set_motion_speed
        )

        self.chk_wander = QCheckBox("自动游走（会自己在桌面上走动）", self)
        self.chk_wander.setChecked(self.pet.wander_enabled)
        self.chk_wander.toggled.connect(self._set_wander)
        sec.addWidget(self.chk_wander)
        self.cmb_wander = self._speed_row(
            sec, self.pet.wander_speed, self._set_wander_speed
        )

        self.chk_actions = QCheckBox("动作风格（会转身、原地走两步、跳一下）", self)
        self.chk_actions.setChecked(self.pet.actions_enabled)
        self.chk_actions.toggled.connect(self._set_actions)
        sec.addWidget(self.chk_actions)
        self.cmb_actions = self._speed_row(
            sec, self.pet.actions_speed, self._set_actions_speed
        )

        # --- 界面风格 ---
        sec = self._section(root, "界面风格")
        style_row = QHBoxLayout()
        style_row.setSpacing(5)
        self.style_buttons: dict[str, QPushButton] = {}
        cur_style, cur_pal = theme_current()
        for key, st in STYLES.items():
            b = QPushButton(st["name"], self)
            b.setObjectName("StyleBtn")
            b.setCheckable(True)
            b.setChecked(key == cur_style)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(partial(self._set_style, key))
            style_row.addWidget(b, 1)
            self.style_buttons[key] = b
        sec.addLayout(style_row)

        # --- 界面配色 ---
        sec = self._section(root, "界面配色")
        pal_row = QHBoxLayout()
        pal_row.setSpacing(6)
        self.palette_buttons: dict[str, QPushButton] = {}
        for key, pa in PALETTES.items():
            b = QPushButton("", self)
            b.setObjectName("ColorChip")
            b.setCheckable(True)
            b.setChecked(key == cur_pal)
            b.setToolTip(pa["name"])
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(f"background: {pa['accent']}; border-radius: 6px;")
            b.clicked.connect(partial(self._set_palette, key))
            pal_row.addWidget(b, 1)
            self.palette_buttons[key] = b
        sec.addLayout(pal_row)
        self.lbl_theme = QLabel(self)
        self.lbl_theme.setObjectName("ItemDesc")
        sec.addWidget(self.lbl_theme)

        # --- 昵称 ---
        sec = self._section(root, "昵称")
        name_row = QHBoxLayout()
        name_row.setSpacing(6)
        self.edit_name = QLineEdit(self.pet.name, self)
        self.edit_name.setObjectName("Input")
        self.edit_name.setMaxLength(NAME_MAX)
        name_row.addWidget(self.edit_name, 1)
        b_name = QPushButton("改名字", self)
        b_name.setObjectName("Save")
        b_name.setCursor(Qt.PointingHandCursor)
        b_name.clicked.connect(self._rename)
        name_row.addWidget(b_name)
        sec.addLayout(name_row)

        # --- 自定义台词 ---
        sec = self._section(root, "自定义台词")
        tip = QLabel("添加自己的句子，保存后「点击宠物」就会随机说出其中一句。", self)
        tip.setObjectName("ItemDesc")
        tip.setWordWrap(True)
        sec.addWidget(tip)
        b_text = QPushButton("打开台词编辑器", self)
        b_text.setObjectName("Save")
        b_text.setCursor(Qt.PointingHandCursor)
        b_text.clicked.connect(self._open_texts)
        sec.addWidget(b_text)

        self.lbl_texts = QLabel(self)
        self.lbl_texts.setObjectName("ItemDesc")
        sec.addWidget(self.lbl_texts)

        root.addStretch(1)
        close_row = QHBoxLayout()
        close_row.addStretch(1)
        b_close = QPushButton("完成", self)
        b_close.setObjectName("Save")
        b_close.setCursor(Qt.PointingHandCursor)
        b_close.clicked.connect(self.accept)
        close_row.addWidget(b_close)
        root.addLayout(close_row)

        self._refresh()

    def _section(self, root, title: str, expanded: bool = False) -> QVBoxLayout:
        """可折叠分组：点标题展开/收起，用来把设置窗口压小。"""
        holder = QWidget(self)
        outer = QVBoxLayout(holder)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)

        head = QPushButton(self)
        head.setObjectName("Section")
        head.setCheckable(True)
        head.setChecked(expanded)
        head.setCursor(Qt.PointingHandCursor)

        body = QWidget(self)
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(18, 2, 4, 4)
        body_lay.setSpacing(7)
        body.setVisible(expanded)

        def apply_arrow(on: bool) -> None:
            head.setText(("▾ " if on else "▸ ") + title)

        def toggle(on: bool) -> None:
            body.setVisible(on)
            apply_arrow(on)
            if self.layout() is not None:
                self.layout().activate()
            self.adjustSize()

        apply_arrow(expanded)
        head.toggled.connect(toggle)
        outer.addWidget(head)
        outer.addWidget(body)
        root.addWidget(holder)
        return body_lay

    def _refresh(self) -> None:
        cur_style, cur_pal = theme_current()
        if hasattr(self, "lbl_theme"):
            self.lbl_theme.setText(
                f"当前：{STYLES[cur_style]['name']} · {PALETTES[cur_pal]['name']}"
                "（点一下立刻生效）"
            )
        ch = self.pet.characters.cur
        self.lbl_char.setText(
            f"当前角色：{ch.name}　共 {len(self.pet.characters.items)} 个"
            f"（可上传自己的图片生成新角色）"
        )

        pct = int(round(self.pet.scale * 100))
        self.lbl_size.setText(
            f"当前 {pct}%　宠物窗口 {self.pet.width()} × {self.pet.height()} px"
            f"　（改完立刻生效，位置会保持在中心）"
        )
        for val, b in self.size_buttons.items():
            b.setChecked(abs(self.pet.scale - val) < 0.01)
        with QSignalBlocker(self.slider):
            self.slider.setValue(pct)

        p = self.pet.panel
        self.lbl_ui.setText(
            f"当前 {int(p.ui_scale * 100)}%　主界面 {p.width()} × {p.height()} px"
            f"（只影响主界面，字体一起缩放）"
        )
        for val, b in self.ui_buttons.items():
            b.setChecked(abs(p.ui_scale - val) < 0.01)

        counts = {k: len(v) for k, v in self.pet.texts.pools.items()}
        self.lbl_texts.setText(
            "已有台词："
            + "　".join(f"{TEXT_KIND_NAMES[k]} {n} 句" for k, n in counts.items())
        )

    # ---- 各项设置 ----
    def _set_scale(self, value: float) -> None:
        self.pet.set_scale(value)
        self._refresh()

    def _set_ui_scale(self, value: float) -> None:
        self.pet.panel.set_ui_scale(value)
        self._refresh()

    def _on_slider(self, value: int) -> None:
        self.pet.set_scale(value / 100.0)
        self._refresh()

    def _set_motion(self, on: bool) -> None:
        """开关呼吸起伏。交给 Pet.set_motion 统一处理（要同时停掉 GIF 摆动）。"""
        self.pet.set_motion(on)

    def _set_wander(self, on: bool) -> None:
        """开关自动游走（Pet.set_wander 会顺便停掉正在进行的那一段）。"""
        self.pet.set_wander(on)

    def _set_actions(self, on: bool) -> None:
        """开关动作风格。"""
        self.pet.set_actions(on)

    SPEED_CHOICES = ((0.6, "慢"), (1.0, "标准"), (1.5, "快"), (2.2, "很快"))

    def _speed_row(self, root, value: float, handler) -> QComboBox:
        """一行「速度：慢 / 标准 / 快 / 很快」，返回下拉框方便自测。"""
        row = QHBoxLayout()
        row.setSpacing(6)
        lbl = QLabel("　　速度", self)
        lbl.setObjectName("ItemDesc")
        row.addWidget(lbl)
        cmb = QComboBox(self)
        for val, name in self.SPEED_CHOICES:
            cmb.addItem("%s（%.1f×）" % (name, val), val)
        best = min(
            range(cmb.count()), key=lambda i: abs(float(cmb.itemData(i)) - value)
        )
        cmb.setCurrentIndex(best)
        cmb.currentIndexChanged.connect(lambda i: handler(float(cmb.itemData(i))))
        row.addWidget(cmb, 1)
        root.addLayout(row)
        return cmb

    def _set_motion_speed(self, value: float) -> None:
        self.pet.set_motion_speed(value)

    def _set_wander_speed(self, value: float) -> None:
        self.pet.set_wander_speed(value)

    def _set_actions_speed(self, value: float) -> None:
        self.pet.set_actions_speed(value)

    def _set_style(self, key: str) -> None:
        self.pet.set_theme(style=key)
        for k, b in self.style_buttons.items():
            b.setChecked(k == key)
        self._restyle()

    def _restyle(self) -> None:
        """设置窗口永远是原始配色，所以这里只刷新自身控件状态。"""
        self.setStyleSheet(theme_qss("soft", "dream"))
        self._refresh()
        self.update()

    def _set_palette(self, key: str) -> None:
        self.pet.set_theme(palette=key)
        for k, b in self.palette_buttons.items():
            b.setChecked(k == key)
        self._restyle()

    def _rename(self) -> None:
        new = self.edit_name.text().strip()[:NAME_MAX]
        if new and new != self.pet.name:
            self.pet.apply_name(new)
            self._refresh()

    def _open_texts(self) -> None:
        TextEditorDialog(self.pet).exec()
        self._refresh()

    def _open_chars(self) -> None:
        CharacterChooser(self.pet).exec()
        self._refresh()

    def _upload_char(self) -> None:
        self.accept()
        self.pet.upload_character()
