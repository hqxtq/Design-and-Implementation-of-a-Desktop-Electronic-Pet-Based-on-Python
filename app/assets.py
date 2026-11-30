"""资源定位：assets/ui 自定义图案、程序图标、主界面底图。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap

from .config import app_dir

# --------------------------------------------------------------------------
# 主界面自定义图案：assets/ui/ 下的图片会自动替换默认的 emoji 图标
# --------------------------------------------------------------------------
UI_SUBDIRS = ("icons", "accessories", "background")


UI_IMAGE_EXTS = (".png", ".webp", ".jpg", ".jpeg", ".bmp", ".gif")


UI_ICON_PX = 30  # 动作按钮图标边长


UI_ACC_RATIO = 0.30  # 装扮图案相对宠物窗口宽度的比例


UI_FOLDER_README = """\
把图片放进来就能替换主界面上的默认图案（放进来后重开桌宠生效）。

文件名必须是下面这些，扩展名支持 .png / .webp / .jpg / .jpeg / .bmp / .gif，
建议用透明背景的 PNG。

icons/            动作按钮的图标（会被缩放到 30x30 居中显示）
    feed.png        喂食
    play.png        游玩
    work.png        工作
    rest.png        休息
    bathe.png       洗澡
    gift.png        送礼

accessories/      装扮图案（按宠物宽度的 30% 缩放）
    bow.png         蝴蝶结
    ribbon.png      星星缎带
    hat.png         小帽子
    glasses.png     圆眼镜
    crown.png       小皇冠
    scarf.png       条纹围巾

background/       主界面底图（铺满整个窗口，建议和主界面同比例）
    panel.png       主界面背景

技巧：
  * 不想替换某个图案，就不要建那个文件，程序会继续用默认的 emoji。
  * 同一个名字有多种格式时，按 png > webp > jpg > jpeg > bmp > gif 的顺序取第一个。
  * 想恢复默认，把文件删掉（或改名）即可，不用改代码。
"""


def ui_dir(create: bool = False) -> Path:
    """主界面自定义图案的根目录：<程序目录>/assets/ui。"""
    d = app_dir() / "assets" / "ui"
    if create:
        for sub in UI_SUBDIRS:
            (d / sub).mkdir(parents=True, exist_ok=True)
        readme = d / "README.txt"
        if not readme.exists():
            readme.write_text(UI_FOLDER_README, encoding="utf-8")
    return d


def ui_asset(kind: str, key: str) -> Path | None:
    """找一张自定义图案。kind 是子目录名，key 是不含扩展名的文件名。"""
    folder = ui_dir() / kind
    for ext in UI_IMAGE_EXTS:
        p = folder / f"{key}{ext}"
        if p.exists():
            return p
    return None


def ui_pixmap(kind: str, key: str, size: int | None = None) -> QPixmap | None:
    """读取自定义图案并（可选）缩放到指定边长。读不到就返回 None。"""
    path = ui_asset(kind, key)
    if path is None:
        return None
    pm = QPixmap(str(path))
    if pm.isNull():
        return None
    if size:
        pm = pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return pm


def icon_path() -> Path | None:
    """程序图标：assets/icon.png 优先，其次 icon.ico。

    打包后 assets 会一起带进 dist，所以这里用 app_dir() 定位。
    两个都不存在就返回 None（程序会用默认图标，不会报错）。
    """
    base = app_dir() / "assets"
    for name in ("icon.png", "icon.ico"):
        p = base / name
        if p.exists():
            return p
    return None


def app_icon() -> QIcon | None:
    """读成 QIcon；读不到返回 None。"""
    path = icon_path()
    if path is None:
        return None
    icon = QIcon(str(path))
    return None if icon.isNull() else icon


def panel_bg_pixmap() -> QPixmap | None:
    """主界面自定义底图（可选）：assets/ui/background/panel.png。

    Qt 的样式表不支持 background-size，所以底图不在 QSS 里画，
    改由 MainPanel.paintEvent 自己缩放铺满，效果可控。
    """
    path = ui_asset("background", "panel")
    if path is None:
        return None
    pm = QPixmap(str(path))
    return None if pm.isNull() else pm
