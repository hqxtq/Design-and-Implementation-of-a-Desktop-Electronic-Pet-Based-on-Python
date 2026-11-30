# DeskPet 桌面桌宠

一个用 **Python + PySide6** 写的 Windows 桌面小桌宠：无边框、背景透明、置顶显示，不占用任务栏。

![主界面](docs/panel_home.png)

## 功能

- **养成**：饱食、心情、精力、清洁四项数值随时间衰减；喂食、洗澡、游玩、休息可以回复。
- **金币与商店**：工作赚金币，商店提供食物、玩具、装扮、永久升级与双倍金币卡；背包可查看和使用。
- **任务与成就**：每日 5 项任务、连续签到、21 个成就。
- **外观**：5 种界面风格 × 7 种配色，主界面支持 85%~150% 缩放。
- **动作**：呼吸起伏、自动游走、转身 / 走两步 / 跳跃，三项速度都可调。
- **自定义**：昵称、台词（点击 / 发呆 / 吃东西三类）、台词气泡时长。

## 截图

| 商店 | 设置 |
|---|---|
| ![商店](docs/panel_shop.png) | ![设置](docs/settings.png) |

![主题](docs/themes.png)

## 运行

需要 Python 3.10+，Windows 10 / 11。

双击 `启动桌宠.vbs`（不出现命令窗口），或者：

```bash
pip install -r requirements.txt
python main.py
```

常用快捷键：`Ctrl+O` 主界面、`Ctrl+B` 背包、`Ctrl+,` 设置、`Ctrl+T` 台词编辑器、`Ctrl+Q` 退出。

## 打包

双击 `build.bat`，产物在 `dist\DeskPet\DeskPet.exe`。分发时需要带上整个 `dist\DeskPet` 文件夹。

## 换成自己的角色

![角色选择](docs/character_chooser.png)

设置 → 角色 →「上传图片做角色」，选择一张 PNG / JPG / WebP 图片，程序会自动抠掉背景、裁掉空白并生成待机动图。

## 数据位置

`%APPDATA%\DeskPet`：

| 文件 | 内容 |
|---|---|
| `config.json` | 位置、缩放、主题、开关 |
| `stats.json` | 数值、金币、背包、成就、任务 |
| `texts.json` | 自定义台词 |
| `characters.json` | 角色列表 |

## 协议

[Apache License 2.0](LICENSE)。
