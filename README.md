# SkyAutoMusic 自动弹琴

## 界面预览
![主界面](assets/image.png)
![曲库界面](assets/image1.png)

## 项目简介
SkyAutoMusic 是一款用于演奏《Sky 光遇》游戏内乐器的 Python 工具。支持多乐谱选择、按键映射、现代美观的 Qt GUI、全局热键控制，并可自动检测游戏窗口并自动切回。

## 主要功能
- Qt 深色玻璃风格 GUI，圆角与动效
- 播放页、乐谱页、文件页（壁纸设置）、设置页分离
- 乐谱列表搜索、收藏、右键菜单
- 进度条拖动跳转、BPM 调节与重置
- 全局热键控制：播放/暂停、脚本窗口置顶
- 支持 TXT 格式乐谱

## 安装依赖
建议使用 Python 3.8 及以上版本（Windows）。

```bash
pip install PySide6 pyautogui keyboard psutil pywin32
```

## 使用方法
1. 将乐谱TXT 格式放入 `Sheet Music` 文件夹。
2. 运行程序：
   ```bash
   python play_music_main.py
   ```
3. 在界面中选择乐谱，点击“开始演奏”或使用热键控制。
4. 程序会自动检测 Sky/光遇窗口并切回，未检测到会提示。

## 热键说明
- `F5`：开始/暂停/继续（切换）
- `F6`：脚本窗口置顶/取消置顶（快速切回游戏）

## 配置与数据文件
- `config.json`：保存窗口位置、壁纸与链接等
- `favorites.json`：收藏曲谱列表
- `Sheet Music/`：放置乐谱 TXT 文件
- `wallpaper/`：壁纸目录（用于介绍页背景）

## 壁纸与介绍页
- 壁纸仅在“介绍页”显示，不影响播放页
- 将图片放入 `wallpaper/` 后，在“文件页”刷新选择
- 介绍页右下角提供 GitHub 与交流群链接复制

## 乐谱文件格式
- 乐谱为 TXT 文件。

## 许可证
本项目采用非商业许可，允许修改与再发布，但禁止商业用途。详见 `LICENSE`。

## 免责声明
本工具仅供个人学习与娱乐，请勿用于破坏游戏公平性。
