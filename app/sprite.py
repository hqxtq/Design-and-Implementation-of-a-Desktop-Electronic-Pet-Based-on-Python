"""宠物立绘的自绘控件（翻转、倾斜、压扁）。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QWidget


# --------------------------------------------------------------------------
# 桌宠本体
# --------------------------------------------------------------------------
class PetSprite(QWidget):
    """画一层柔和的粉紫光晕，再叠上 GIF 的当前帧。

    ⚠️ 踩过的坑：必须**先把帧缩放到窗口大小再画**。
    直接 `drawPixmap(0, 0, pm)` 是按原始尺寸（240x300）贴上去的，
    窗口比它小的时候就会被裁掉——表现是"缩小后宠物只剩左下角一块"。
    scale=1.0 时两者刚好相等，所以这个 bug 藏了很久。
    """

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._pix: QPixmap | None = None
        self._frame_key: tuple | None = None

    def invalidate(self) -> None:
        """尺寸变了：丢掉缓存，下一帧重新缩放。"""
        self._frame_key = None
        self.update()

    def _scaled(self) -> QPixmap | None:
        pet = self.parent()
        if pet is None or not hasattr(pet, "movie"):
            return None
        # ★ 只能问 movie 要当前帧：QLabel 用 setMovie() 播动画时
        #   label.pixmap() 永远是 null（窗口会整块空白——另一个踩过的坑）。
        pm = pet.movie.currentPixmap()
        if pm is None or pm.isNull():
            return None
        key = (pm.cacheKey(), self.width(), self.height())
        if key != self._frame_key or self._pix is None:
            self._frame_key = key
            self._pix = (
                pm
                if pm.size() == self.size()
                else pm.scaled(
                    self.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation
                )
            )
        return self._pix

    def paintEvent(self, _e) -> None:
        """只画立绘本身，不画任何背景/光晕——保证宠物"背景完全透明"。

        被点一下时会"压扁再回弹"：不改变窗口大小（窗口是固定的），
        而是在绘制时按 squash 值做一次缩放，锚点放在**底部中心**，
        看起来才像被按下去又弹起来。
        """
        pix = self._scaled()
        if pix is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        pet = self.parent()
        s = float(getattr(pet, "_squash", 0.0) or 0.0)
        flip = -1.0 if float(getattr(pet, "_flip", 1) or 1) < 0 else 1.0
        fs = max(0.02, float(getattr(pet, "_flip_scale", 1.0) or 1.0))
        tilt = float(getattr(pet, "_tilt", 0.0) or 0.0)

        neutral = abs(s) < 0.004 and flip > 0 and fs > 0.999 and abs(tilt) < 0.01
        if neutral:
            p.drawPixmap(0, 0, pix)
            return

        # s > 0 压扁（变矮变宽），s < 0 回弹时略微拉长（变高变窄）
        sx = (1.0 + 0.20 * s) * flip * fs
        sy = 1.0 - 0.26 * s
        if sy < 0.08:
            sy = 0.08
        w, h = float(self.width()), float(self.height())
        p.translate(w / 2.0, h)  # 锚点：底边中心
        if abs(tilt) > 0.01:
            p.rotate(tilt)
        p.scale(sx, sy)
        p.translate(-w / 2.0, -h)
        p.drawPixmap(0, 0, pix)
