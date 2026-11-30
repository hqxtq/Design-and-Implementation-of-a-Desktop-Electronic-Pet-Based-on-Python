"""通用小控件：气泡、按钮、拖动条、预览。"""

from __future__ import annotations

from PySide6.QtCore import (
    QEvent,
    QObject,
    QPoint,
    QPropertyAnimation,
    QRectF,
    QTimer,
    Qt,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from PySide6.QtWidgets import QSizePolicy
from .assets import UI_ICON_PX, ui_pixmap
from .config import save_config


# --------------------------------------------------------------------------
# 气泡 / 提示
# --------------------------------------------------------------------------
class Bubble(QWidget):
    """靠近桌宠的小气泡，淡出后自动消失。"""

    def __init__(self, palette: str = "pet") -> None:
        super().__init__()
        self.palette = palette
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        self.label = QLabel(self)
        self.label.setWordWrap(True)
        self.label.setStyleSheet(self._style())

        self._fx = QGraphicsOpacityEffect(self)
        self._fx.setOpacity(0.0)
        self.setGraphicsEffect(self._fx)

        self._fade = QPropertyAnimation(self._fx, b"opacity", self)
        self._fade.setDuration(240)
        # 只在这里连一次：动画结束后是否隐藏，取决于当前是不是在淡出。
        # 以前是在 _fade_out() 里把 finished 永久接到 hide()，结果下一次
        # say() 的**淡入**动画一结束就触发 hide —— 第二次起气泡一闪就没。
        self._fading_out = False
        self._fade.finished.connect(self._on_fade_finished)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)

    def _style(self) -> str:
        if self.palette == "toast":
            return (
                "QLabel { background: rgba(168,123,214,240); color: white;"
                " border-radius: 12px; padding: 6px 14px;"
                " font-size: 12px; font-weight: bold; }"
            )
        if self.palette == "coin":
            return (
                "QLabel { background: rgba(255,247,220,242); color: #b07d1a;"
                " border: 2px solid #f3c96b; border-radius: 12px;"
                " padding: 2px 9px; font-size: 12px; font-weight: bold; }"
            )
        # 默认：柔和的粉白气泡，跟主界面同一套配色
        return (
            "QLabel { background: rgba(255,255,255,246); color: #5b4a6b;"
            " border: 2px solid #f3cfe0; border-radius: 14px;"
            " padding: 8px 14px; font-size: 13px; }"
        )

    def _fit_size(self, text: str, font_metrics) -> tuple[int, int]:
        """按实际字体量出换行后的高度，再给窗口定尺寸。

        ⚠️ 之前是用 `26 + len(text)*15` 猜宽度、靠 adjustSize() 推高度，
        中文按字数估宽度很不准，长句会被换行成两三行而窗口还是按一行算，
        结果就是**文字被裁掉**。这里用 QFontMetrics.boundingRect 按
        WordWrap 真算一遍。
        """
        display_w = min(280, max(96, len(text) * 15 + 30))
        content_w = display_w - 30  # 减去左右 padding
        if font_metrics is not None:
            rect = font_metrics.boundingRect(
                0, 0, content_w, 10000, int(Qt.TextWordWrap), text
            )
            content_h = rect.height()
        else:
            content_h = 20 * (1 + len(text) // max(1, content_w // 15))
        return display_w, int(content_h + 22) + 2

    def say(
        self, text: str, anchor: QWidget, msec: int = 2600, offset: QPoint | None = None
    ) -> None:
        self.label.setText(text)
        metrics = self.label.fontMetrics()
        w, h = self._fit_size(text, metrics)
        self.label.setFixedSize(w, h)
        self.setFixedSize(w, h)

        if offset is None:
            pet_geo = anchor.frameGeometry()
            screen = anchor.screen().availableGeometry()
            x = pet_geo.center().x() - self.width() // 2
            y = pet_geo.top() - self.height() - 6
        else:
            screen = anchor.screen().availableGeometry()
            x = anchor.x() + offset.x()
            y = anchor.y() + offset.y()

        x = max(screen.left() + 4, min(x, screen.right() - self.width() - 4))
        if y < screen.top() + 4:
            y = anchor.frameGeometry().bottom() + 6
        self.move(x, y)

        self.show()
        self.raise_()
        self._fading_out = False  # 这次是淡入，结束后不要隐藏
        self._fade.stop()
        self._fade.setStartValue(self._fx.opacity())
        self._fade.setEndValue(1.0)
        self._fade.start()
        self._hide_timer.start(msec)

    def _on_fade_finished(self) -> None:
        """动画结束：只有淡出才隐藏，淡入结束什么都不做。"""
        if self._fading_out:
            self.hide()

    def _fade_out(self) -> None:
        self._fading_out = True
        self._fade.stop()
        self._fade.setStartValue(self._fx.opacity())
        self._fade.setEndValue(0.0)
        self._fade.start()


# ==========================================================================
# 小控件
# ==========================================================================
class ClickLabel(QLabel):
    """点一下会回调的标签（改昵称用）。"""

    def __init__(self, text: str, on_click, parent=None) -> None:
        super().__init__(text, parent)
        self._on_click = on_click
        self.setCursor(Qt.PointingHandCursor)

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        if e.button() == Qt.LeftButton and self._on_click:
            self._on_click()
        super().mouseReleaseEvent(e)


class AutoHeightLabel(QLabel):
    """按内容自适应高度、但有上限的标签（长台词不会被裁掉）。"""

    def __init__(self, text: str = "", parent=None, max_h: int = 96) -> None:
        super().__init__(text, parent)
        self._max_h = max_h
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)

    def setText(self, text: str) -> None:  # noqa: N802
        super().setText(text)
        self._recalc()

    def _recalc(self) -> None:
        fm = self.fontMetrics()
        w = max(60, self.width() or 260)
        rect = fm.boundingRect(0, 0, w - 12, 10000, int(Qt.TextWordWrap), self.text())
        h = min(self._max_h, max(22, rect.height() + 14))
        self.setMinimumHeight(h)
        self.setMaximumHeight(self._max_h)


class GripWidget(QWidget):
    """拖动条左边那三条横杠（自绘，避免字体依赖）。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(18, 14)

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(185, 143, 208))
        for i in range(3):
            p.drawRoundedRect(1, 2 + i * 4, 16, 2, 1, 1)


def make_drag_bar(parent: QWidget, hint: str) -> QFrame:
    """顶部拖动条：左边抓手 + 提示文字，右边给调用方塞按钮。"""
    bar = QFrame(parent)
    bar.setObjectName("DragBar")
    bar.setFixedHeight(40)
    lay = QHBoxLayout(bar)
    lay.setContentsMargins(10, 4, 8, 4)
    lay.setSpacing(6)
    lay.addWidget(GripWidget(bar))
    lbl = QLabel(hint, bar)
    lbl.setObjectName("DragHint")
    lay.addWidget(lbl)
    lay.addStretch(1)
    extra = QHBoxLayout()
    extra.setSpacing(5)
    lay.addLayout(extra)
    bar.extra_row = extra
    return bar


class _DragFilter(QObject):
    """装在拖动条上，把鼠标拖动转成窗口移动。"""

    def __init__(self, window, handler, key: str) -> None:
        super().__init__(handler)
        self.window = window
        self.handler = handler
        self.key = key
        self.offset: QPoint | None = None

    def eventFilter(self, obj, e) -> bool:  # noqa: N802
        et = e.type()
        if et == QEvent.MouseButtonPress and e.button() == Qt.LeftButton:
            self.offset = (
                e.globalPosition().toPoint() - self.window.frameGeometry().topLeft()
            )
            self.handler.setCursor(Qt.ClosedHandCursor)
            return True
        if et == QEvent.MouseMove and self.offset is not None:
            self.window.move(e.globalPosition().toPoint() - self.offset)
            return True
        if et == QEvent.MouseButtonRelease and self.offset is not None:
            self.offset = None
            self.handler.setCursor(Qt.SizeAllCursor)
            self.window._save_pos()
            return True
        return False


def attach_drag(window: QWidget, handler: QWidget, key: str) -> None:
    """让 handler 区域可以拖动 window，松手后存位置。"""
    handler.setCursor(Qt.SizeAllCursor)
    handler._drag_filter = _DragFilter(window, handler, key)
    handler.installEventFilter(handler._drag_filter)


class DragMixin:
    """可拖动窗口的公共部分：保存位置、重置位置。"""

    _pos_key = "panel_pos"

    def _init_drag(self) -> None:
        self._drag_offset = None

    def _save_pos(self) -> None:
        cfg = getattr(getattr(self, "pet", None), "cfg", None)
        if cfg is None:
            return
        cfg[self._pos_key] = [self.x(), self.y()]
        save_config(cfg)

    def reset_pos(self) -> None:
        """回到屏幕中间。"""
        scr = self._screen_geom()
        self.move(
            scr.center().x() - self.width() // 2, scr.center().y() - self.height() // 2
        )
        self._save_pos()

    def _screen_geom(self):
        scr = self.screen()
        if scr is None:
            pet = getattr(self, "pet", None)
            scr = pet.screen() if pet is not None else None
        if scr is None:
            scr = QApplication.primaryScreen()
        return scr.availableGeometry()


class PaintedCard(QFrame):
    """自绘圆角卡片。

    为什么不直接用 QSS 的 #Card：放进 QScrollArea 以后，子控件的样式表背景
    在某些缩放/滚动组合下不绘制（表现为"左栏没有底色、文字飘在桌面上"）。
    这里直接 paintEvent 画渐变，和 QSS 无关，滚动也不会丢。
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("PaintedCard")
        self.setFrameShape(QFrame.NoFrame)
        self.setAttribute(Qt.WA_StyledBackground, False)

    def paintEvent(self, _e) -> None:  # noqa: N802
        from .theme import theme_tokens

        t = theme_tokens()
        radius = max(0, t["rc"])
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        if w <= 2 or h <= 2:
            return
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), radius, radius)

        stops = t.get("card_stops") or []
        if stops:
            grad = QLinearGradient(0, 0, w * 0.7, h)
            alpha = int(t.get("card_alpha", 242))
            for i, color in enumerate(stops):
                c = QColor(color)
                c.setAlpha(alpha)
                pos = i / max(1, len(stops) - 1)
                grad.setColorAt(pos, c)
            p.fillPath(path, QBrush(grad))
        p.setPen(QPen(QColor(t.get("border_color", "#d6b6e8")), max(1, t.get("bw", 1))))
        p.drawPath(path)


class ActionButton(QPushButton):
    """带图标 + 标题 + 副标题的圆角按钮。"""

    def __init__(
        self, icon: str, title: str, sub: str, parent=None, key: str | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Action")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(64)
        self.key = key
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 6, 2, 6)
        lay.setSpacing(1)
        self.lbl_icon = QLabel(icon, self)
        self.lbl_icon.setObjectName("ActionIcon")
        self.lbl_icon.setAlignment(Qt.AlignCenter)
        pm = ui_pixmap("icons", key, UI_ICON_PX) if key else None
        if pm is not None:
            self.lbl_icon.setText("")
            self.lbl_icon.setPixmap(pm)
            self.lbl_icon.setFixedHeight(UI_ICON_PX)
        self.lbl_title = QLabel(title, self)
        self.lbl_title.setObjectName("ActionTitle")
        self.lbl_title.setAlignment(Qt.AlignCenter)
        self.lbl_sub = QLabel(sub, self)
        self.lbl_sub.setObjectName("ActionSub")
        self.lbl_sub.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.lbl_icon)
        lay.addWidget(self.lbl_title)
        lay.addWidget(self.lbl_sub)

    def set_state(self, title: str, sub: str) -> None:
        self.lbl_title.setText(title)
        self.lbl_sub.setText(sub)


class PetPreview(QWidget):
    """主界面左栏的宠物立绘（跟着 GIF 动）。"""

    def __init__(self, pet, width: int = 224, height: int = 280, parent=None) -> None:
        super().__init__(parent)
        self.pet = pet
        self._pix: QPixmap | None = None
        self.setFixedSize(width, height)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self.refresh_frame)
        self.refresh_frame()

    def set_box(self, width: int, height: int) -> None:
        self.setFixedSize(max(40, width), max(50, height))
        self.refresh_frame()

    def set_animated(self, on: bool) -> None:
        if on:
            self._timer.start()
        else:
            self._timer.stop()

    def refresh_frame(self) -> None:
        movie = getattr(self.pet, "movie", None)
        pm = movie.currentPixmap() if movie is not None else None
        if pm is None or pm.isNull():
            return
        self._pix = pm.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.update()

    def paintEvent(self, _e) -> None:  # noqa: N802
        if self._pix is None or self._pix.isNull():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        x = (self.width() - self._pix.width()) // 2
        y = (self.height() - self._pix.height()) // 2
        flipped = float(getattr(self.pet, "_flip", 1) or 1) < 0
        if flipped:
            p.translate(self.width(), 0)
            p.scale(-1, 1)
        p.drawPixmap(x, y, self._pix)
