"""玩家自定义台词。"""

from __future__ import annotations

import random

from .config import _read_json, _write_json, texts_path
from .constants import DEFAULT_CUSTOM_TEXTS, TEXT_KINDS, TEXT_LEN_MAX


class Texts:
    """玩家自定义台词：按用途分成三类。"""

    def __init__(self) -> None:
        self.pools: dict[str, list[str]] = {k: [] for k in TEXT_KINDS}

    def to_dict(self) -> dict:
        return {k: list(v) for k, v in self.pools.items()}

    def load(self, raw) -> None:
        if not isinstance(raw, dict):
            return
        for kind in TEXT_KINDS:
            vals = raw.get(kind)
            if not isinstance(vals, list):
                continue
            cleaned = []
            for v in vals:
                if isinstance(v, str):
                    v = v.strip()[:TEXT_LEN_MAX]
                    if v:
                        cleaned.append(v)
            self.pools[kind] = cleaned

    @property
    def empty(self) -> bool:
        return not any(self.pools.values())

    def add(self, kind: str, text: str) -> bool:
        text = (text or "").strip()[:TEXT_LEN_MAX]
        if not text or kind not in TEXT_KINDS:
            return False
        if text in self.pools[kind]:
            return False
        self.pools[kind].append(text)
        return True

    def remove(self, kind: str, idx: int) -> bool:
        pool = self.pools.get(kind) or []
        if 0 <= idx < len(pool):
            pool.pop(idx)
            return True
        return False

    def pick(self, kind: str) -> str | None:
        pool = self.pools.get(kind) or []
        return random.choice(pool) if pool else None


def load_texts() -> Texts:
    """读自定义台词；文件不存在或内容为空就预置一批示例。"""
    t = Texts()
    path = texts_path()
    if path.exists():
        t.load(_read_json(path))
        if not t.empty:
            return t
    t.load(DEFAULT_CUSTOM_TEXTS)
    save_texts(t)
    return t


def save_texts(t: Texts) -> None:
    _write_json(texts_path(), t.to_dict())
