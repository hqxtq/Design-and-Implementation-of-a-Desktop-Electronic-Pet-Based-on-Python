"""配色 × 风格 → 整套 QSS。"""

from __future__ import annotations

import re

from PySide6.QtGui import QColor


# --------------------------------------------------------------------------
# 界面主题：配色（palette）× 风格（style）
#
# 配色决定色相，风格决定圆角/边框/透明度/明暗/字体。
# 两者组合生成整套 QSS，所以换主题不用重建任何窗口。
# --------------------------------------------------------------------------
def _qc(value) -> QColor:
    return value if isinstance(value, QColor) else QColor(value)


def _mix(a, b, t: float) -> QColor:
    """线性混合两个颜色，t=0 取 a，t=1 取 b。"""
    ca, cb = _qc(a), _qc(b)
    return QColor(
        int(ca.red() + (cb.red() - ca.red()) * t),
        int(ca.green() + (cb.green() - ca.green()) * t),
        int(ca.blue() + (cb.blue() - ca.blue()) * t),
    )


def _hx(color) -> str:
    return _qc(color).name()


def _rgba(color, alpha: int) -> str:
    c = _qc(color)
    return f"rgba({c.red()},{c.green()},{c.blue()},{alpha})"


# 配色：一种色相一套（浅色系）
PALETTES = {
    "dream": {
        "name": "粉紫",
        "pink": "#ffe4ee",
        "mid": "#f3e5fa",
        "cool": "#e6e9fd",
        "cool2": "#e2f3fa",
        "accent": "#fbadc9",
        "accent2": "#f58bb2",
        "grad2": "#c79ae8",
        "border": "#d6b6e8",
        "text": "#59456b",
        "sub": "#9a86ac",
        "soft": "#8b6c9c",
    },
    "sakura": {
        "name": "樱花",
        "pink": "#ffe6ec",
        "mid": "#fff0f4",
        "cool": "#fbdfe9",
        "cool2": "#f8d6e4",
        "accent": "#f7a6bf",
        "accent2": "#ee7fa4",
        "grad2": "#e0a8d8",
        "border": "#eec3d6",
        "text": "#6b4352",
        "sub": "#a8828f",
        "soft": "#9c6a7c",
    },
    "mint": {
        "name": "薄荷",
        "pink": "#e2f7ef",
        "mid": "#e8f8f3",
        "cool": "#ddf2f7",
        "cool2": "#e6f9ee",
        "accent": "#86dcbe",
        "accent2": "#5fc4a3",
        "grad2": "#8fd9c4",
        "border": "#b6e3d5",
        "text": "#3f5f56",
        "sub": "#7fa89b",
        "soft": "#5f8f81",
    },
    "ocean": {
        "name": "海蓝",
        "pink": "#e6f0fd",
        "mid": "#e8ecfd",
        "cool": "#e0eafd",
        "cool2": "#e2f4fb",
        "accent": "#93bdf4",
        "accent2": "#6f9fe6",
        "grad2": "#8fa9ef",
        "border": "#b9cdf0",
        "text": "#3f4f6b",
        "sub": "#7f8fa8",
        "soft": "#5f7391",
    },
    "sunset": {
        "name": "落日",
        "pink": "#fff1e4",
        "mid": "#ffeae6",
        "cool": "#fde4ea",
        "cool2": "#fff0ee",
        "accent": "#f8b871",
        "accent2": "#f0925f",
        "grad2": "#f0a0c2",
        "border": "#f2cfb6",
        "text": "#6b4f3f",
        "sub": "#a88e7f",
        "soft": "#92725f",
    },
    "grape": {
        "name": "葡萄",
        "pink": "#f0e7fb",
        "mid": "#efe7f9",
        "cool": "#e9e5fb",
        "cool2": "#f3eafb",
        "accent": "#bb93ea",
        "accent2": "#9c6fd4",
        "grad2": "#c79ae8",
        "border": "#cbb2e6",
        "text": "#4f3f6b",
        "sub": "#8f7fa8",
        "soft": "#736291",
    },
    "mono": {
        "name": "素白",
        "pink": "#f5f4f8",
        "mid": "#f1f0f5",
        "cool": "#efeff4",
        "cool2": "#f7f7fa",
        "accent": "#b0abbd",
        "accent2": "#918b9f",
        "grad2": "#bab5c6",
        "border": "#dddae4",
        "text": "#4a4752",
        "sub": "#8b8794",
        "soft": "#6d6976",
    },
}


# 风格：形状 / 明暗 / 字体
STYLES = {
    "soft": {
        "name": "甜梦",
        "radius": 20,
        "border": 1,
        "gradient": True,
        "alpha": 242,
        "dark": False,
        "font": None,
    },
    "flat": {
        "name": "简约",
        "radius": 9,
        "border": 1,
        "gradient": False,
        "alpha": 246,
        "dark": False,
        "font": None,
    },
    "glass": {
        "name": "玻璃",
        "radius": 18,
        "border": 1,
        "gradient": True,
        "alpha": 168,
        "dark": False,
        "font": None,
    },
    "dark": {
        "name": "暗夜",
        "radius": 16,
        "border": 1,
        "gradient": True,
        "alpha": 244,
        "dark": True,
        "font": None,
    },
    "pixel": {
        "name": "像素",
        "radius": 0,
        "border": 2,
        "gradient": False,
        "alpha": 250,
        "dark": False,
        "font": '"Consolas","Courier New",monospace',
    },
}


# 当前主题（启动时从 config 读）
_theme = {"style": "soft", "palette": "dream"}


def theme_current() -> tuple[str, str]:
    return _theme["style"], _theme["palette"]


def theme_set(style: str | None = None, palette: str | None = None) -> None:
    """切换当前主题（只改模块状态，重绘由调用方负责）。"""
    if style in STYLES:
        _theme["style"] = style
    if palette in PALETTES:
        _theme["palette"] = palette


def theme_tokens(style_key: str | None = None, palette_key: str | None = None) -> dict:
    """把「风格 × 配色」解析成一组具体颜色/尺寸，供 QSS 生成用。"""
    st = STYLES.get(style_key or _theme["style"], STYLES["soft"])
    pa = PALETTES.get(palette_key or _theme["palette"], PALETTES["dream"])
    dark = st["dark"]

    rc = st["radius"]
    if dark:
        base = QColor("#151119")
        card = [
            _mix(pa["pink"], base, 0.865),
            _mix(pa["mid"], base, 0.87),
            _mix(pa["cool"], base, 0.865),
            _mix(pa["cool2"], base, 0.87),
        ]
        panel_bg = [_mix(pa["pink"], base, 0.90), _mix(pa["cool2"], base, 0.90)]
        text_main = QColor("#f2eef8")
        text_sub = QColor("#b7adc6")
        text_soft = QColor("#9c92ab")
        border = QColor("#3c3549")
        surface = QColor("#221d2b")  # 卡片里的"白底"换成深底
        surface_a = 230
        row_bg = _rgba(surface, 210)
        field_bg = _rgba(surface, 235)
        ok = QColor("#6fd39c")
        coin_bg, coin_border, coin_text = "#3a2f1c", "#7a6231", "#f0c46a"
        quick_bg = _rgba(surface, 200)
    else:
        card = [_qc(pa["pink"]), _qc(pa["mid"]), _qc(pa["cool"]), _qc(pa["cool2"])]
        panel_bg = [_qc(pa["pink"]), _qc(pa["cool2"])]
        text_main = _qc(pa["text"])
        text_sub = _qc(pa["sub"])
        text_soft = _qc(pa["soft"])
        border = _qc(pa["border"])
        surface = QColor("#ffffff")
        surface_a = 232
        row_bg = "rgba(255,255,255,205)"
        field_bg = "rgba(255,255,255,240)"
        ok = QColor("#4aa87a")
        coin_bg, coin_border, coin_text = "#fff3d6", "#f2d79a", "#b07d1a"
        quick_bg = "rgba(255,255,255,225)"

    accent = _qc(pa["accent"])
    accent2 = _qc(pa["accent2"])
    grad2 = _qc(pa["grad2"])
    alpha = st["alpha"]

    def grad(stops, a=alpha):
        if not st["gradient"]:
            return _rgba(stops[0], a)
        parts = ", ".join(
            f"stop:{i / max(1, len(stops) - 1):.2f} {_rgba(c, a)}"
            for i, c in enumerate(stops)
        )
        return f"qlineargradient(x1:0, y1:0, x2:0.7, y2:1, {parts})"

    def grad_h(stops, a=alpha):
        if not st["gradient"]:
            return _rgba(stops[0], a)
        parts = ", ".join(
            f"stop:{i / max(1, len(stops) - 1):.2f} {_rgba(c, a)}"
            for i, c in enumerate(stops)
        )
        return f"qlineargradient(x1:0, y1:0, x2:1, y2:0, {parts})"

    return {
        "style": st,
        "palette": pa,
        "dark": dark,
        "rc": rc,
        "rb": max(0, int(rc * 0.8)),
        "rs": max(0, int(rc * 0.65)),
        "bw": st["border"],
        "font": st["font"],
        "card": grad(card),
        "card_border": _rgba(border, 160 if not dark else 200),
        "panel_bg": grad_h(panel_bg, 220 if not dark else 240),
        "hero": grad_h(
            [_mix(card[0], surface, 0.35), _mix(card[3], surface, 0.35)], alpha - 8
        ),
        "hero_border": _rgba(
            QColor("#ffffff") if not dark else border, 200 if not dark else 180
        ),
        "soft_bg": _rgba(surface, 190 if not dark else 160),
        "soft_border": _rgba(border, 150),
        "row_bg": row_bg,
        "row_border": _rgba(border, 170),
        "field_bg": field_bg,
        "text": _hx(text_main),
        "sub": _hx(text_sub),
        "soft": _hx(text_soft),
        "accent": _hx(accent),
        "accent2": _hx(accent2),
        "accent_grad": grad_h([accent, accent2], 255),
        "accent_grad2": grad_h([accent, grad2], 255),
        "accent_text": "#ffffff" if not dark else "#1a1420",
        "border": _rgba(border, 210),
        "coin_bg": coin_bg,
        "coin_border": coin_border,
        "coin_text": coin_text,
        "ok": _hx(ok),
        "quick_bg": quick_bg,
        "quick_hover": _rgba(_mix(accent, surface, 0.72), 235),
        "quick_press": _rgba(_mix(accent, surface, 0.55), 240),
        "action_bg": (
            f"qlineargradient(x1:0, y1:0, x2:0, y2:1, "
            f"stop:0 {_rgba(surface, 250)}, "
            f"stop:1 {_rgba(card[0], 255)})"
            if st["gradient"]
            else _rgba(surface, 250)
        ),
        "surface_a": surface_a,
        "bar_bg": _rgba(surface, 200 if not dark else 140),
        # 给自绘卡片用（PaintedCard）：不用 QSS，直接画渐变
        "card_stops": [QColor(c) for c in card],
        "card_alpha": alpha,
        "border_color": QColor(border),
        # 对话框/菜单底色：浅色主题用偏白的卡片色，深色主题用深底
        "dialog_bg": (
            _hx(_mix(surface, card[0], 0.35))
            if not dark
            else _hx(_mix("#221d2b", card[0], 0.10))
        ),
    }


def bar_color(
    key: str, style_key: str | None = None, palette_key: str | None = None
) -> str:
    """四条数值条的颜色：跟着配色走，暗色风格下稍微提亮一点。"""
    pa = PALETTES.get(palette_key or _theme["palette"], PALETTES["dream"])
    dark = STYLES.get(style_key or _theme["style"], STYLES["soft"])["dark"]
    base = {
        "hunger": ("#ffd79a", "#ffb07c"),
        "mood": (pa["accent"], pa["accent2"]),
        "energy": ("#b6c8fb", "#94a9f5"),
        "clean": ("#a8e7d4", "#7fd8c0"),
    }[key]
    a, b = (_mix(c, "#ffffff", 0.18) if dark else _qc(c) for c in base)
    return (
        f"qlineargradient(x1:0, y1:0, x2:1, y2:0, " f"stop:0 {_hx(a)}, stop:1 {_hx(b)})"
    )


def level_bar_color() -> str:
    """等级条：主色到渐变色。"""
    pa = PALETTES.get(_theme["palette"], PALETTES["dream"])
    return (
        f"qlineargradient(x1:0, y1:0, x2:1, y2:0, "
        f"stop:0 {pa['accent']}, stop:1 {pa['grad2']})"
    )


def theme_qss(style_key: str | None = None, palette_key: str | None = None) -> str:
    """生成整套界面样式表。

    不传参数就用当前主题；设置窗口固定传 ("soft", "dream")，
    这样它永远是原始配色，不会跟着主界面变。
    """
    t = theme_tokens(style_key, palette_key)
    rc, rb, rs, bw = t["rc"], t["rb"], t["rs"], t["bw"]
    font_rule = f'* {{ font-family: {t["font"]}; }}' if t["font"] else ""
    return f"""
{font_rule}
#Card {{
    border: {bw}px solid {t['card_border']};
    border-radius: {rc}px;
    background: {t['card']};
}}
#DragBar {{
    border: {bw}px solid {t['border']};
    border-radius: {rs}px;
    background: {t['panel_bg']};
}}
#DragBar:hover {{ background: {t['accent_grad2']}; }}
#Grip      {{ font-size: 15px; color: {t['soft']}; background: transparent; }}
#DragHint  {{ font-size: 10px; color: {t['sub']}; background: transparent; }}
#Hero {{
    border: {bw}px solid {t['hero_border']};
    border-radius: {rb}px;
    background: {t['hero']};
}}
#Soft {{
    border: {bw}px solid {t['soft_border']};
    border-radius: {rb}px;
    background: {t['soft_bg']};
}}
#Title {{ font-size: 17px; font-weight: bold; color: {t['text']}; }}
#Coin {{ font-size: 13px; font-weight: bold; color: {t['coin_text']}; }}
#CoinBox {{
    background: {t['coin_bg']}; border: {bw}px solid {t['coin_border']};
    border-radius: {rs}px; padding: 3px 10px; color: {t['coin_text']};
    font-size: 12px; font-weight: bold;
}}
#LvBadge {{
    background: {t['accent_grad2']};
    border-radius: {rs}px; padding: 3px 9px; color: {t['accent_text']};
    font-size: 11px; font-weight: bold;
}}
#Sub    {{ font-size: 11px; color: {t['sub']}; }}
#Name   {{ font-size: 12px; color: {t['sub']}; }}
#Status {{ font-size: 11px; color: {t['sub']}; }}
#Dialogue {{
    background: {t['field_bg']}; border: {bw}px solid {t['row_border']};
    border-radius: {rb}px; padding: 10px 13px; color: {t['text']};
    font-size: 13px;
}}
#Quick {{
    background: {t['quick_bg']}; border: {bw}px solid {t['row_border']};
    border-radius: {rs}px; padding: 5px 4px; color: {t['soft']};
    font-size: 12px;
}}
#Quick:hover {{ background: {t['quick_hover']}; border-color: {t['accent']}; }}
#Quick:pressed {{ background: {t['quick_press']}; }}
#Action {{
    background: {t['action_bg']};
    border: {bw}px solid {t['row_border']};
    border-radius: {rb}px; padding: 8px 2px;
    color: {t['text']}; font-size: 12px; font-weight: bold;
}}
#Action:hover {{ background: {t['quick_hover']}; border-color: {t['accent']}; }}
#Action:pressed {{ background: {t['quick_press']}; }}
#Action:disabled {{ color: {t['sub']}; border-color: {t['row_border']}; }}
#ActionIcon  {{ background: transparent; font-size: 18px; }}
#ActionTitle {{ background: transparent; font-size: 12px;
                font-weight: bold; color: {t['text']}; }}
#ActionSub   {{ background: transparent; font-size: 10px;
                color: {t['sub']}; }}
#Say {{
    background: {t['accent_grad']};
    color: {t['accent_text']}; border: none; border-radius: {rs}px;
    padding: 8px 20px; font-size: 13px; font-weight: bold;
}}
#Say:hover {{ background: {t['accent2']}; }}
#Input {{
    border: {bw}px solid {t['row_border']}; border-radius: {rs}px;
    padding: 8px 14px; background: {t['field_bg']}; font-size: 12px;
    color: {t['text']};
}}
#Bar {{
    border: none; border-radius: {max(0, rc // 3)}px;
    background: {t['bar_bg']}; text-align: center;
    color: {t['sub']}; font-size: 10px;
}}
#Bar::chunk {{ border-radius: {max(0, rc // 3)}px; }}
#Tab {{
    background: {t['quick_bg']};
    border: {bw}px solid {t['border']};
    border-radius: {rs}px; padding: 7px 6px; color: {t['soft']};
    font-size: 12px; font-weight: bold;
}}
#Tab:hover {{ background: {t['quick_hover']}; }}
#Tab:checked {{
    background: {t['accent_grad2']};
    color: {t['accent_text']}; border-color: {t['accent']};
}}
#ShopRow {{
    background: {t['row_bg']};
    border: {bw}px solid {t['row_border']};
    border-radius: {rb}px;
}}
#ItemName {{ font-size: 13px; font-weight: bold; color: {t['text']}; }}
#ItemDesc {{ font-size: 11px; color: {t['sub']}; }}
#Price    {{ font-size: 11px; color: {t['coin_text']}; font-weight: bold; }}
#Buy {{
    background: {t['accent_grad']};
    color: {t['accent_text']}; border: none; border-radius: {rs}px;
    padding: 7px 14px; font-size: 12px; font-weight: bold;
}}
#Buy:hover {{ background: {t['accent2']}; }}
#Buy:disabled {{ background: {t['row_bg']}; color: {t['sub']}; }}
#TaskRow {{ font-size: 12px; color: {t['text']}; }}
#Done    {{ font-size: 12px; color: {t['ok']}; font-weight: bold; }}
#AchRow {{
    background: {t['row_bg']};
    border: {bw}px solid {t['row_border']};
    border-radius: {rb}px;
}}
#AccName {{ font-size: 12px; font-weight: bold; color: {t['text']}; }}
#AccDesc {{ font-size: 11px; color: {t['sub']}; }}
#Locked  {{ color: {t['soft']}; }}
#Got     {{ color: {t['ok']}; font-weight: bold; font-size: 11px; }}
#Log {{
    background: {t['row_bg']};
    border: {bw}px solid {t['row_border']};
    border-radius: {rs}px; padding: 7px 10px; color: {t['soft']};
    font-size: 11px;
}}
#Checkin {{
    background: {t['accent_grad2']};
    color: {t['accent_text']}; border: none; border-radius: {rs}px;
    padding: 7px 14px; font-size: 12px; font-weight: bold;
}}
#Checkin:hover {{ background: {t['accent2']}; }}
#Checkin:disabled {{ background: {t['row_bg']}; color: {t['sub']}; }}
#Scroll {{ background: transparent; border: none; }}
#Scroll > QWidget > QWidget {{ background: transparent; }}
#BagCard {{
    background: {t['row_bg']};
    border: {bw}px solid {t['row_border']};
    border-radius: {rb}px;
}}
#BagName {{ font-size: 13px; font-weight: bold; color: {t['text']}; }}
#BagDesc {{ font-size: 11px; color: {t['sub']}; }}
#BagNum  {{ font-size: 12px; font-weight: bold; color: {t['accent2']}; }}
#Use {{
    background: {t['field_bg']}; color: {t['accent2']};
    border: {bw}px solid {t['accent']}; border-radius: {rs}px;
    padding: 6px 12px; font-size: 12px; font-weight: bold;
}}
#Use:hover {{ background: {t['quick_hover']}; }}
#Use:disabled {{ color: {t['sub']}; border-color: {t['row_border']}; }}
#Drop {{
    background: transparent; color: {t['sub']};
    border: {bw}px solid {t['row_border']}; border-radius: {rs}px;
    padding: 6px 10px; font-size: 12px;
}}
#Drop:hover {{ background: {t['quick_bg']}; color: {t['soft']}; }}
#BagTab {{ font-size: 12px; }}
#Empty  {{ font-size: 12px; color: {t['sub']}; }}
QDialog   {{ background: {t['dialog_bg']}; }}
QMenu {{
    background: {t['dialog_bg']}; color: {t['text']};
    border: {bw}px solid {t['border']}; border-radius: {rs}px;
    padding: 4px;
}}
QMenu::item {{ padding: 6px 20px 6px 14px; border-radius: {max(2, rs - 4)}px; }}
QMenu::item:selected {{ background: {t['quick_hover']}; color: {t['text']}; }}
QMenu::item:disabled {{ color: {t['sub']}; }}
QMenu::separator {{ height: 1px; background: {t['border']}; margin: 4px 8px; }}
QMenu::indicator {{ width: 12px; height: 12px; }}
QToolTip {{
    background: {t['dialog_bg']}; color: {t['text']};
    border: {bw}px solid {t['border']}; padding: 4px 8px;
}}
#Gear {{
    background: {t['field_bg']}; border: {bw}px solid {t['row_border']};
    border-radius: {rs}px; padding: 3px 10px; color: {t['soft']};
    font-size: 11px; font-weight: bold;
}}
#Gear:hover {{ background: {t['quick_hover']}; border-color: {t['accent']}; }}
#CloseBtn {{
    background: {t['field_bg']}; border: {bw}px solid {t['row_border']};
    border-radius: {rs}px; padding: 3px 0px;
    color: {t['accent2']}; font-size: 12px; font-weight: bold;
}}
#CloseBtn:hover {{ background: {t['quick_press']}; border-color: {t['accent']}; }}
#Nav {{
    background: {t['quick_bg']}; border: {bw}px solid {t['row_border']};
    border-radius: {rs}px; padding: 7px 4px; color: {t['soft']};
    font-size: 12px; font-weight: bold;
}}
#Nav:hover {{ background: {t['quick_hover']}; }}
#Nav:checked {{
    background: {t['accent_grad2']}; color: {t['accent_text']};
    border-color: {t['accent']};
}}
#Section {{
    background: {t['quick_bg']}; border: {bw}px solid {t['row_border']};
    border-radius: {rs}px; padding: 7px 10px; text-align: left;
    color: {t['text']}; font-size: 12px; font-weight: bold;
}}
#Section:hover {{ background: {t['quick_hover']}; }}
#Section:checked {{ background: {t['quick_hover']}; }}
#Switch {{
    background: {t['quick_bg']}; border: {bw}px solid {t['row_border']};
    border-radius: {rs}px; padding: 6px 4px; color: {t['sub']};
    font-size: 11px;
}}
#Switch:hover {{ background: {t['quick_hover']}; }}
#Switch:checked {{
    background: {t['accent_grad2']}; color: {t['accent_text']};
    border-color: {t['accent']}; font-weight: bold;
}}
#StyleBtn {{
    background: {t['quick_bg']}; border: {bw}px solid {t['row_border']};
    border-radius: {rs}px; padding: 5px 8px; color: {t['soft']};
    font-size: 11px;
}}
#StyleBtn:hover {{ background: {t['quick_hover']}; }}
#StyleBtn:checked {{
    background: {t['accent_grad2']}; color: {t['accent_text']};
    border-color: {t['accent']}; font-weight: bold;
}}
#ColorChip {{
    border: 2px solid transparent; border-radius: {max(2, rs)}px;
    min-width: 26px; min-height: 22px;
}}
#ColorChip:checked {{ border-color: {t['text']}; }}
QComboBox {{
    border: {bw}px solid {t['row_border']}; border-radius: {rs}px;
    padding: 3px 8px; background: {t['field_bg']}; color: {t['text']};
    font-size: 12px;
}}
QComboBox::drop-down {{ border: none; width: 16px; }}
QComboBox QAbstractItemView {{
    background: {t['dialog_bg']}; color: {t['text']};
    selection-background-color: {t['quick_hover']};
    border: {bw}px solid {t['border']};
}}
#SetRow {{
    background: {t['row_bg']};
    border: {bw}px solid {t['row_border']};
    border-radius: {rs}px;
}}
#Save {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {_hx(_mix(t['ok'], '#ffffff', 0.35))},
                stop:1 {t['ok']});
    color: #ffffff; border: none; border-radius: {rs}px;
    padding: 7px 16px; font-size: 12px; font-weight: bold;
}}
#Save:hover {{ background: {_hx(_mix(t['ok'], '#000000', 0.12))}; }}
#Del {{
    background: transparent; color: {t['accent2']};
    border: {bw}px solid {t['accent']}; border-radius: {rs}px;
    padding: 6px 12px; font-size: 12px;
}}
#Del:hover {{ background: {t['quick_hover']}; }}
"""


def panel_ui_qss(scale: float) -> str:
    """按比例生成界面样式表（连 font-size 一起缩放）。"""
    qss = theme_qss()
    if abs(scale - 1.0) < 0.01:
        return qss

    def bump(m) -> str:
        return f"font-size: {float(m.group(1)) * scale:.1f}px"

    return re.sub(r"font-size:\s*([\d.]+)px", bump, qss)
