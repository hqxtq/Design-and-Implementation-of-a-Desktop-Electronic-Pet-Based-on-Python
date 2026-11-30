"""路径、配置读写、开机自启。"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .constants import APP_NAME

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


# ---- 可用环境变量微调（方便测试 / 二次开发）----
#   DESHPET_GIF        自定义素材路径
#   DESHPET_SCALE      缩放，默认 1.0
#   DESHPET_NO_TRAY    设为 1 则不创建托盘图标
#   DESHPET_AUTOCLOSE  跑 N 秒后自动退出（自测用）
#   DESHPET_NO_PANEL   设为 1 则不自动弹出主界面
#   DESHPET_RESET      设为 1 则忽略存档，从全新状态开始（测试用）
_env_scale_raw = os.environ.get("DESHPET_SCALE", "1.0")


try:
    _env_scale = float(_env_scale_raw)
except ValueError:
    _env_scale = 1.0


# --------------------------------------------------------------------------
# 路径与配置
# --------------------------------------------------------------------------
def app_dir() -> Path:
    """项目根目录（不是 app/ 包目录）；打包后取解包目录。

    config.py 住在 app/ 里，所以源码运行时要多上跳一级。
    """
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def config_path() -> Path:
    base = Path(os.environ.get("APPDATA", Path.home()))
    d = base / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d / "config.json"


def stats_path() -> Path:
    return config_path().with_name("stats.json")


def texts_path() -> Path:
    """自定义台词存这里（和进度分开，方便单独备份/删除）。"""
    return config_path().with_name("texts.json")


def _read_json(path: Path) -> dict:
    try:
        # utf-8-sig：带 BOM 的文件也能读（用记事本或别的工具改过就会带 BOM，
        # 用纯 utf-8 读会抛异常，然后整个存档被当成空的——静默丢数据）
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def _write_json(path: Path, data: dict) -> None:
    try:
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass


def load_config() -> dict:
    return _read_json(config_path())


def save_config(cfg: dict) -> None:
    _write_json(config_path(), cfg)


def set_autostart(enable: bool) -> bool:
    """开机自启：写 HKCU Run 项，无需管理员权限。"""
    if os.name != "nt":
        return False
    try:
        import winreg
    except ImportError:
        return False

    if getattr(sys, "frozen", False):
        cmd = f'"{sys.executable}"'
    else:
        entry = app_dir() / "main.py"
        cmd = f'"{sys.executable}" "{entry}"'

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enable:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def is_autostart_on() -> bool:
    if os.name != "nt":
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, APP_NAME)
        return True
    except Exception:
        return False
