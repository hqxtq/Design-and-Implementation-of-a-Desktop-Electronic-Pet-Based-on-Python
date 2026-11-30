"""宠物数值（饱食/心情/精力/清洁/金币/等级/好感）。"""

from __future__ import annotations

import time

from .constants import (
    AFFECTION_PER_LEVEL,
    FLOOR,
    OFFLINE_MIN,
    OFFLINE_TAIL,
    RATES,
    STAT_KEYS,
    STAT_MAX,
)


class PetStats:
    """桌宠的数值：饱食 / 心情 / 精力 / 清洁 / 金币 / 等级 / 好感。"""

    def __init__(self) -> None:
        self.hunger = 85.0
        self.mood = 85.0
        self.energy = 90.0
        self.clean = 90.0
        self.coins = 0
        self.level = 1
        self.affection = 0.0
        self.work_sec = 0.0
        self.last_ts = time.time()

    # ---- 序列化 ----
    def to_dict(self) -> dict:
        d = {k: round(float(getattr(self, k)), 2) for k in STAT_KEYS}
        d.update(
            {
                "coins": int(self.coins),
                "level": int(self.level),
                "affection": round(self.affection, 2),
                "work_sec": round(self.work_sec, 1),
                "last_ts": time.time(),
            }
        )
        return d

    def load(self, data: dict) -> None:
        for k in STAT_KEYS + ("affection", "work_sec"):
            if k in data:
                try:
                    setattr(self, k, float(data[k]))
                except (TypeError, ValueError):
                    pass
        for k in ("coins", "level"):
            if k in data:
                try:
                    setattr(self, k, int(data[k]))
                except (TypeError, ValueError):
                    pass
        self.last_ts = float(data.get("last_ts", time.time()))
        self.clamp()

    def clamp(self) -> None:
        for k in STAT_KEYS:
            setattr(self, k, min(STAT_MAX, max(0.0, getattr(self, k))))
        self.coins = max(0, int(self.coins))
        self.level = max(1, int(self.level))
        self.affection = max(0.0, self.affection)

    # ---- 带保底的读写 ----
    def get_stat(self, key: str) -> float:
        return float(getattr(self, key))

    def set_stat(self, key: str, value: float, floor: float = 0.0) -> None:
        setattr(self, key, min(STAT_MAX, max(floor, value)))

    # ---- 随时间变化 ----
    def tick(self, sec: float, working: bool = False, resting: bool = False) -> None:
        for k, r in RATES.items():
            setattr(self, k, getattr(self, k) + r * sec)

        if resting:  # 睡觉快速回精力
            self.energy += 2.2 * sec
        if working:  # 工作更累、更饿
            self.energy -= 0.22 * sec
            self.hunger -= 0.16 * sec

        self.clamp()

    def offline(self, rate_bonus: dict | None = None) -> float:
        """按离线时长补算衰减，返回离线秒数。

        分两段：前 30 分钟按真实速度，之后每小时只折合 15 分钟，
        再叠 FLOOR 保底——离开一整天回来，宠物会饿会困，但不会直接废掉。
        rate_bonus 用来应用商店买的"永久减速"，值是 0~1 的减免比例。
        """
        dt = max(0.0, time.time() - self.last_ts)
        eff = min(dt, 10 * 3600)
        if eff > 30:
            if eff > OFFLINE_MIN:
                eff = OFFLINE_MIN + (eff - OFFLINE_MIN) * OFFLINE_TAIL
            bonus = rate_bonus or {}
            for k, r in RATES.items():
                cut = 1.0 - float(bonus.get(k, 0.0))
                self.set_stat(k, self.get_stat(k) + r * eff * cut, floor=FLOOR[k])
        return dt

    # ---- 查询 ----
    @property
    def mood_face(self) -> str:
        if self.energy < 20:
            return "(˘ω˘)"
        if self.hunger < 25:
            return "(´～`)"
        if self.mood > 70:
            return "(◍•ᴗ•◍)"
        if self.mood < 30:
            return "(｡•́︿•̀｡)"
        return "(・∀・)"

    def to_next_level(self) -> float:
        return max(0.0, AFFECTION_PER_LEVEL * self.level - self.affection)

    def level_progress(self) -> int:
        need = AFFECTION_PER_LEVEL * self.level
        return 0 if need <= 0 else int(min(100.0, self.affection / need * 100))

    @property
    def top_need(self) -> str | None:
        """当前最需要照顾的是哪一项。"""
        key, val = min(((k, getattr(self, k)) for k in STAT_KEYS), key=lambda kv: kv[1])
        return key if val < 45 else None
