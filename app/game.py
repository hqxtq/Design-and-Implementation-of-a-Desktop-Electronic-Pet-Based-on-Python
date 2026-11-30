"""背包、成就、每日任务、签到等进度数据。"""

from __future__ import annotations

import time

from .content import KIND_TO_BAG, SHOP_ITEMS


class GameData:
    """背包、已购、永久加成、成就解锁、每日任务进度、连续签到。"""

    def __init__(self) -> None:
        self.counters: dict[str, int] = {}
        self.inventory: dict[str, int] = {}  # 背包：食物 / 玩具的持有数量
        self.owned: list[str] = []  # 已买的装扮 / 永久升级
        self.accessory: str | None = None  # 当前佩戴
        self.rate_bonus: dict[str, float] = {}  # 永久减速
        self.work_bonus = 0.0  # 工作收益永久加成
        self.work_discount = 0.0  # 工作消耗永久减免
        self.shop_discount = 0.0  # 商店折扣
        self.double_until = 0.0  # 双倍金币到期时间戳
        self.unlocked: list[str] = []
        self.daily_date = ""
        self.daily_done: list[str] = []
        self.daily_all_awarded = False
        self.last_login = ""
        self.streak = 0

    # ---- 序列化 ----
    def to_dict(self) -> dict:
        return {
            "counters": self.counters,
            "inventory": self.inventory,
            "owned": self.owned,
            "accessory": self.accessory,
            "rate_bonus": self.rate_bonus,
            "work_bonus": self.work_bonus,
            "work_discount": self.work_discount,
            "shop_discount": self.shop_discount,
            "double_until": self.double_until,
            "unlocked": self.unlocked,
            "daily_date": self.daily_date,
            "daily_done": self.daily_done,
            "daily_all_awarded": self.daily_all_awarded,
            "last_login": self.last_login,
            "streak": self.streak,
        }

    def load(self, data: dict) -> None:
        for k in ("counters", "inventory", "rate_bonus"):
            v = data.get(k)
            if isinstance(v, dict):
                setattr(self, k, v)
        for k in ("owned", "unlocked", "daily_done"):
            v = data.get(k)
            if isinstance(v, list):
                setattr(self, k, [str(x) for x in v])
        for k in ("work_bonus", "work_discount", "shop_discount", "double_until"):
            try:
                setattr(self, k, float(data.get(k, 0.0)))
            except (TypeError, ValueError):
                pass
        acc = data.get("accessory")
        self.accessory = str(acc) if acc else None
        self.daily_date = str(data.get("daily_date", ""))
        self.last_login = str(data.get("last_login", ""))
        self.daily_all_awarded = bool(data.get("daily_all_awarded", False))
        try:
            self.streak = int(data.get("streak", 0))
        except (TypeError, ValueError):
            self.streak = 0

    # ---- 查询 ----
    def count(self, key: str) -> int:
        return int(self.counters.get(key, 0))

    def has(self, key: str) -> bool:
        return key in self.unlocked

    def owns(self, key: str) -> bool:
        return key in self.owned

    def stock(self, key: str) -> int:
        return int(self.inventory.get(key, 0))

    def food_kinds(self) -> int:
        return sum(
            1
            for k in self.inventory
            if self.stock(k) > 0 and SHOP_ITEMS.get(k, {}).get("kind") == "food"
        )

    def bag_items(self, bag: str) -> list[tuple[str, int]]:
        """某分类下的物品 [(key, 数量)]，按价格排序。

        食物 / 玩具看背包库存；装扮看"已购买"（买下即入衣柜，数量恒为 1）。
        """
        if bag == "装扮":
            out = [
                (k, 1)
                for k in SHOP_ITEMS
                if SHOP_ITEMS[k]["kind"] == "cosmetic" and self.owns(k)
            ]
        else:
            out = [
                (k, self.stock(k))
                for k in SHOP_ITEMS
                if KIND_TO_BAG.get(SHOP_ITEMS[k]["kind"]) == bag and self.stock(k) > 0
            ]
        out.sort(key=lambda kv: SHOP_ITEMS[kv[0]]["price"])
        return out

    @property
    def double_active(self) -> bool:
        return time.time() < self.double_until

    def double_left(self) -> float:
        return max(0.0, self.double_until - time.time())

    def price_of(self, key: str) -> int:
        base = SHOP_ITEMS[key]["price"]
        return max(1, int(round(base * (1.0 - self.shop_discount))))

    # ---- 背包操作（返回新的数量）----
    def add_item(self, key: str, amount: int = 1) -> int:
        self.inventory[key] = self.stock(key) + int(amount)
        return self.inventory[key]

    def take_item(self, key: str, amount: int = 1) -> bool:
        if self.stock(key) < amount:
            return False
        left = self.stock(key) - int(amount)
        if left > 0:
            self.inventory[key] = left
        else:
            self.inventory.pop(key, None)
        return True


# --------------------------------------------------------------------------
# 日期相关（放在类外，方便单测）
# --------------------------------------------------------------------------
def _today() -> str:
    return time.strftime("%Y-%m-%d")


def _days_between(a: str, b: str) -> int:
    """两个 YYYY-MM-DD 相差几天；解析失败返回 999。"""
    try:
        ta = time.mktime(time.strptime(a, "%Y-%m-%d"))
        tb = time.mktime(time.strptime(b, "%Y-%m-%d"))
        return int(round((tb - ta) / 86400.0))
    except Exception:
        return 999


def _roll_daily(self: GameData) -> bool:
    """跨天就把每日任务清零，返回是否发生了重置。"""
    today = _today()
    if self.daily_date == today:
        return False
    self.daily_date = today
    self.daily_done = []
    self.daily_all_awarded = False
    for key in ("daily_feed", "daily_work", "daily_play", "daily_chat", "daily_bathe"):
        self.counters.pop(key, None)
    return True


def _can_checkin(self: GameData) -> bool:
    return self.last_login != _today()


def _do_checkin(self: GameData) -> int:
    """签到并更新连续天数，返回当前连续天数。"""
    today = _today()
    gap = _days_between(self.last_login, today) if self.last_login else 999
    if gap == 1:
        self.streak += 1
    else:
        self.streak = 1
    self.last_login = today
    return self.streak


def _daily_left(self: GameData) -> int:
    lt = time.localtime()
    remain = 24 * 3600 - (lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec)
    return max(0, int(remain // 3600))


GameData.roll_daily = _roll_daily


GameData.can_checkin = _can_checkin


GameData.do_checkin = _do_checkin


GameData.daily_left = _daily_left
