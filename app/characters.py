"""角色管理：内置默认形象、上传图片生成、读写角色表。"""

from __future__ import annotations

import time
from pathlib import Path

from .config import _read_json, _write_json, app_dir, config_path
from .constants import NAME_MAX

# ==========================================================================
# 角色（多套形象，可上传图片生成）
# ==========================================================================
CHAR_MAX = 12


UPLOAD_MAX_SIDE = 2400


class Character:
    """一套宠物形象。default_name 在名字没被改过时生效。"""

    def __init__(
        self,
        cid: str,
        name: str,
        gif: Path,
        default_name: str = "",
        source: Path | None = None,
        name_custom: bool = False,
    ) -> None:
        self.id = cid
        self.name = name
        self.gif = Path(gif)
        self.default_name = default_name or name
        self.source = Path(source) if source else None
        self.name_custom = bool(name_custom)

    def to_dict(self) -> dict:
        d = {
            "id": self.id,
            "name": self.name,
            "gif": str(self.gif),
            "default_name": self.default_name,
            "name_custom": self.name_custom,
        }
        if self.source:
            d["source"] = str(self.source)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Character | None":
        try:
            cid = str(d["id"])
            name = str(d["name"])
            gif = Path(d["gif"])
        except (KeyError, TypeError):
            return None
        src = d.get("source")
        return cls(
            cid,
            name,
            gif,
            str(d.get("default_name") or name),
            Path(src) if src else None,
            bool(d.get("name_custom", False)),
        )


class Characters:
    """角色集合，默认带一个内置形象。"""

    def __init__(self, builtin_dir: Path | None = None) -> None:
        base = builtin_dir or (app_dir() / "assets")
        self.custom_dir = config_path().parent / "characters"
        # 只保留一个默认形象（自绘的几何小生物），可用“上传图片做角色”换成自己的
        self.items: list[Character] = [
            Character(
                "default", "小宠", base / "pet_default.gif", "小宠",
                base / "pet_default.png"
            ),
        ]
        self.current = self.items[0].id

    def to_dict(self) -> dict:
        return {"current": self.current, "items": [c.to_dict() for c in self.items]}

    def load(self, data: dict) -> None:
        raw = data.get("items")
        if isinstance(raw, list):
            loaded = [Character.from_dict(x) for x in raw if isinstance(x, dict)]
            keep = [c for c in loaded if c and c.gif.exists()]
            if keep:
                # 内置角色的素材永远用「当前程序目录」下的文件。
                # characters.json 里可能存着别的安装路径（源码目录 / 旧版本 /
                # 打包前后的差异），直接沿用会换成 exe 后找不到图。
                base = app_dir() / "assets"
                for c in keep:
                    if c.id == "default":
                        c.gif = base / "pet_default.gif"
                        c.source = base / "pet_default.png"
                ids = {c.id for c in keep}
                builtins = [c for c in Characters().items if c.id not in ids]
                self.items = (builtins + keep)[:CHAR_MAX]
        cur = data.get("current")
        if isinstance(cur, str) and any(c.id == cur for c in self.items):
            self.current = cur

    def get(self, cid: str | None = None) -> Character:
        cid = cid or self.current
        for c in self.items:
            if c.id == cid:
                return c
        return self.items[0]

    @property
    def cur(self) -> Character:
        return self.get()

    def is_builtin(self, cid: str) -> bool:
        return cid == "default"

    def add(
        self, name: str, gif: Path, default_name: str = "", source: Path | None = None
    ) -> Character:
        cid = f"c{int(time.time())}"
        while any(c.id == cid for c in self.items):
            cid += "x"
        c = Character(
            cid, name.strip()[:NAME_MAX] or "新角色", gif, default_name or name, source
        )
        self.items.append(c)
        if len(self.items) > CHAR_MAX:
            for old in list(self.items):
                if not self.is_builtin(old.id):
                    self.items.remove(old)
                    break
        return c

    def remove(self, cid: str) -> bool:
        if self.is_builtin(cid):
            return False
        for c in list(self.items):
            if c.id == cid:
                self.items.remove(c)
                if self.current == cid:
                    self.current = self.items[0].id
                return True
        return False


def load_characters() -> Characters:
    cs = Characters()
    cs.load(_read_json(config_path().with_name("characters.json")))
    return cs


def save_characters(cs: Characters) -> None:
    _write_json(config_path().with_name("characters.json"), cs.to_dict())


def build_character_gif(src: str | Path, out: str | Path) -> Path:
    """用立绘生成透明动图（切角色 / 上传图片都走这里）。"""
    import build_assets as BA

    return BA.build_sprite_gif(src, out)


def normalize_sprite_source(src: Path, dst: Path) -> Path:
    """把上传的图片规范化到 dst：转 RGBA、限制边长。"""
    from PIL import Image

    with Image.open(src) as im:
        im = im.convert("RGBA")
        if max(im.size) > UPLOAD_MAX_SIDE:
            k = UPLOAD_MAX_SIDE / max(im.size)
            im = im.resize(
                (max(1, round(im.width * k)), max(1, round(im.height * k))),
                Image.LANCZOS,
            )
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, "PNG")
    return dst
