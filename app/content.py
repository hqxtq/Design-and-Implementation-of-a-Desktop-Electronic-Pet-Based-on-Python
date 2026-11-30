"""游戏内容数据：商店物品、成就、每日任务、签到奖励、装扮位置。"""

# --------------------------------------------------------------------------
# 商店 / 物品 配置
# --------------------------------------------------------------------------
# kind: food 食物（进背包，慢慢喂）| toy 玩具（进背包，可反复玩）
#       cosmetic 装扮（买下后可戴可摘）| consumable 立即生效 | permanent 永久升级
SHOP_ITEMS = {
    # ---------------- 食物 ----------------
    "rice": {
        "name": "白米饭",
        "price": 8,
        "kind": "food",
        "emoji": "🍚",
        "desc": "饱食 +14",
        "effect": {"hunger": 14},
        "use_text": "呜…是熟悉的味道",
    },
    "apple": {
        "name": "小苹果",
        "price": 12,
        "kind": "food",
        "emoji": "🍎",
        "desc": "饱食 +16 · 心情 +4",
        "effect": {"hunger": 16, "mood": 4},
        "use_text": "咔嚓咔嚓～",
    },
    "bread": {
        "name": "奶油面包",
        "price": 18,
        "kind": "food",
        "emoji": "🥐",
        "desc": "饱食 +24 · 心情 +6",
        "effect": {"hunger": 24, "mood": 6},
        "use_text": "软软的，好香！",
    },
    "bun": {
        "name": "肉包子",
        "price": 30,
        "kind": "food",
        "emoji": "🍞",
        "desc": "饱食 +40 · 心情 +5",
        "effect": {"hunger": 40, "mood": 5},
        "use_text": "唔姆！这个好吃！",
    },
    "milk": {
        "name": "热牛奶",
        "price": 22,
        "kind": "food",
        "emoji": "🥛",
        "desc": "饱食 +12 · 精力 +16",
        "effect": {"hunger": 12, "energy": 16},
        "use_text": "暖暖的～",
    },
    "coffee": {
        "name": "咖啡",
        "price": 28,
        "kind": "food",
        "emoji": "☕",
        "desc": "精力 +34 · 清洁 −4",
        "effect": {"energy": 34, "clean": -4},
        "use_text": "呜…好苦，但精神了！",
    },
    "soda": {
        "name": "波子汽水",
        "price": 26,
        "kind": "food",
        "emoji": "🥤",
        "desc": "心情 +18 · 饱食 +8",
        "effect": {"mood": 18, "hunger": 8},
        "use_text": "咕嘟咕嘟…嗝！",
    },
    "sushi": {
        "name": "手作寿司",
        "price": 55,
        "kind": "food",
        "emoji": "🍣",
        "desc": "饱食 +46 · 心情 +14 · 清洁 −3",
        "effect": {"hunger": 46, "mood": 14, "clean": -3},
        "use_text": "好精致！舍不得吃…还是吃了",
    },
    "cake": {
        "name": "草莓蛋糕",
        "price": 85,
        "kind": "food",
        "emoji": "🍰",
        "desc": "饱食 +26 · 心情 +32",
        "effect": {"hunger": 26, "mood": 32},
        "use_text": "甜甜的～好幸福",
    },
    "icecream": {
        "name": "冰淇淋",
        "price": 45,
        "kind": "food",
        "emoji": "🍦",
        "desc": "心情 +38 · 精力 +6 · 清洁 −6",
        "effect": {"mood": 38, "energy": 6, "clean": -6},
        "use_text": "凉丝丝的，脑袋有点疼但好开心",
    },
    # ---------------- 玩具 ----------------
    "bell": {
        "name": "小铃铛",
        "price": 20,
        "kind": "toy",
        "pack": 8,
        "emoji": "🔔",
        "desc": "玩一次心情 +30",
        "effect": {"mood_bonus": 4},
        "use_text": "叮铃叮铃～",
    },
    "ball": {
        "name": "小球",
        "price": 40,
        "kind": "toy",
        "pack": 10,
        "emoji": "🎾",
        "desc": "玩一次心情 +34",
        "effect": {"mood_bonus": 8},
        "use_text": "球球！接住！",
    },
    "bubble": {
        "name": "泡泡水",
        "price": 60,
        "kind": "toy",
        "pack": 12,
        "emoji": "🫧",
        "desc": "玩一次心情 +40 · 清洁 +3",
        "effect": {"mood_bonus": 14, "clean": 3},
        "use_text": "好大的泡泡！",
    },
    "block": {
        "name": "积木",
        "price": 90,
        "kind": "toy",
        "pack": 20,
        "emoji": "🧱",
        "desc": "玩一次心情 +48",
        "effect": {"mood_bonus": 22},
        "use_text": "搭高高——哎呀倒了",
    },
    "kite": {
        "name": "小风筝",
        "price": 150,
        "kind": "toy",
        "pack": 25,
        "emoji": "🪁",
        "desc": "玩一次心情 +60 · 饱食 −6",
        "effect": {"mood_bonus": 34, "hunger": -6},
        "use_text": "飞起来啦——！",
    },
    # ---------------- 装扮 ----------------
    "bow": {
        "name": "蝴蝶结",
        "price": 60,
        "kind": "cosmetic",
        "emoji": "🎀",
        "desc": "戴在头上的装扮",
        "effect": {"acc": "bow"},
        "use_text": "好看吗？嘿嘿",
    },
    "ribbon": {
        "name": "星星缎带",
        "price": 70,
        "kind": "cosmetic",
        "emoji": "✨",
        "desc": "亮闪闪的缎带",
        "effect": {"acc": "ribbon"},
        "use_text": "一闪一闪的！",
    },
    "hat": {
        "name": "小帽子",
        "price": 90,
        "kind": "cosmetic",
        "emoji": "🎩",
        "desc": "一顶小帽子",
        "effect": {"acc": "hat"},
        "use_text": "出发去冒险！",
    },
    "glasses": {
        "name": "圆眼镜",
        "price": 90,
        "kind": "cosmetic",
        "emoji": "👓",
        "desc": "看起来很有学问",
        "effect": {"acc": "glasses"},
        "use_text": "唔…让我研究一下",
    },
    "crown": {
        "name": "小皇冠",
        "price": 260,
        "kind": "cosmetic",
        "emoji": "👑",
        "desc": "本店最贵气的饰品",
        "effect": {"acc": "crown"},
        "use_text": "从今天起我是公主！",
    },
    "scarf": {
        "name": "条纹围巾",
        "price": 120,
        "kind": "cosmetic",
        "emoji": "🧣",
        "desc": "围在脖子上的装扮",
        "effect": {"acc": "scarf"},
        "use_text": "暖乎乎的～",
    },
    # ---------------- 永久升级 ----------------
    "up_hunger": {
        "name": "自动喂食器",
        "price": 260,
        "kind": "permanent",
        "emoji": "⚙️",
        "desc": "饱食衰减速度永久 −35%",
        "effect": {"rate": "hunger", "cut": 0.35},
        "use_text": "以后不容易饿啦",
    },
    "up_energy": {
        "name": "柔软床垫",
        "price": 240,
        "kind": "permanent",
        "emoji": "🛏️",
        "desc": "精力衰减速度永久 −35%，睡觉回得更快",
        "effect": {"rate": "energy", "cut": 0.35},
        "use_text": "睡觉真舒服…",
    },
    "up_mood": {
        "name": "音乐盒",
        "price": 300,
        "kind": "permanent",
        "emoji": "🎵",
        "desc": "心情衰减速度永久 −35%",
        "effect": {"rate": "mood", "cut": 0.35},
        "use_text": "一直有好听的音乐～",
    },
    "up_clean": {
        "name": "自动洗澡机",
        "price": 180,
        "kind": "permanent",
        "emoji": "🚿",
        "desc": "清洁衰减速度永久 −40%",
        "effect": {"rate": "clean", "cut": 0.40},
        "use_text": "身上一直香香的",
    },
    "up_work": {
        "name": "人体工学椅",
        "price": 320,
        "kind": "permanent",
        "emoji": "🪑",
        "desc": "工作消耗永久 −25%",
        "effect": {"work_discount": 0.25},
        "use_text": "坐着就不那么累了",
    },
    # ---------------- 立即生效 ----------------
    "card": {
        "name": "双倍金币卡",
        "price": 160,
        "kind": "consumable",
        "emoji": "💰",
        "desc": "接下来 10 分钟金币翻倍",
        "effect": {"double_minutes": 10},
        "use_text": "赚钱速度翻倍！",
    },
}


BAG_TABS = ("食物", "玩具", "装扮")


KIND_TO_BAG = {"food": "食物", "toy": "玩具", "cosmetic": "装扮"}


# 成就：(key, 名称, 说明, 触发统计项, 阈值, 奖励金币, 奖励描述)
ACHIEVEMENTS = (
    ("first_feed", "第一口饭", "第一次喂食", "feed_count", 1, 10, None),
    ("feed_10", "干饭专家", "累计喂食 10 次", "feed_count", 10, 30, None),
    ("feed_50", "饲养员", "累计喂食 50 次", "feed_count", 50, 80, None),
    ("work_1", "打工人", "完成 1 轮工作", "work_rounds", 1, 10, None),
    (
        "work_30",
        "资深打工人",
        "累计工作 30 轮",
        "work_rounds",
        30,
        60,
        "工作收益永久 +10%",
    ),
    (
        "work_100",
        "卷王",
        "累计工作 100 轮",
        "work_rounds",
        100,
        150,
        "工作收益永久 +25%",
    ),
    ("play_1", "一起玩", "第一次游玩（用玩具）", "play_count", 1, 10, None),
    ("play_30", "玩伴", "累计游玩 30 次", "play_count", 30, 60, None),
    ("talk_10", "话痨", "累计对话 10 次", "chat_count", 10, 25, None),
    ("clean_5", "爱干净", "累计洗澡 5 次", "bathe_count", 5, 30, None),
    ("gift_1", "送礼的人", "第一次送礼物", "gift_count", 1, 20, None),
    ("shop_1", "第一次购物", "在商店买过东西", "purchase_count", 1, 15, None),
    ("food_5", "小小美食家", "背包里同时有 5 种食物", "food_kinds", 5, 40, None),
    ("rich_1", "小富翁", "持有 500 金币", "coins_now", 500, 50, None),
    ("rich_2", "大富翁", "持有 2000 金币", "coins_now", 2000, 200, "工作消耗永久 −10%"),
    ("lv_5", "成长中", "等级达到 5", "level_now", 5, 60, None),
    ("lv_10", "老伙计", "等级达到 10", "level_now", 10, 200, None),
    ("perfect_1", "无微不至", "四项数值同时 ≥ 90", "perfect_now", 1, 40, None),
    ("streak_3", "常来玩", "连续签到 3 天", "streak_now", 3, 30, None),
    ("streak_7", "老熟客", "连续签到 7 天", "streak_now", 7, 100, "商店全场 9 折"),
    ("task_all", "今日全清", "一天内完成全部每日任务", "daily_all", 1, 50, None),
)


# 每日任务：(key, 名称, 目标统计项, 目标值, 奖励金币)
DAILY_TASKS = (
    ("d_feed", "投喂 3 次", "daily_feed", 3, 20),
    ("d_work", "完成 2 轮工作", "daily_work", 2, 25),
    ("d_play", "陪它玩 2 次", "daily_play", 2, 20),
    ("d_chat", "和它聊天 3 次", "daily_chat", 3, 15),
    ("d_bathe", "洗 1 次澡", "daily_bathe", 1, 15),
)


DAILY_ALL_BONUS = 30  # 全部完成的额外金币


# 连续签到奖励（金币），第 7 天及以后取最后一个
CHECKIN_REWARDS = (10, 15, 20, 25, 30, 40, 60)


# 装扮的绘制参数（emoji, x 比例, y 比例）
ACCESSORY_DRAW = {
    "bow": ("🎀", 0.52, 0.05),
    "ribbon": ("✨", 0.62, 0.12),
    "hat": ("🎩", 0.50, -0.03),
    "glasses": ("👓", 0.52, 0.29),
    "crown": ("👑", 0.50, -0.08),
    "scarf": ("🧣", 0.50, 0.60),
}
