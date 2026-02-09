import os
import json
import time
import threading
from collections import defaultdict

os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.window=false")

import pyautogui
import win32gui
import win32process
import win32con
import psutil
import ctypes

from PySide6.QtCore import Qt, QTimer, QPoint, Signal, Slot, QObject, QThread
from PySide6.QtWidgets import QApplication, QWidget, QMenu, QMessageBox

from qt_theme import apply_qt_theme
from music_view import MusicUIViewMixin
from music_parser import load_json, extract_metadata, extract_song_notes, get_bpm


def resource_path(relative_path):
    base_path = getattr(
        __import__("sys"), "_MEIPASS", os.path.dirname(os.path.abspath(__file__))
    )
    return os.path.join(base_path, relative_path)


SHEET_MUSIC_DIR = resource_path("Sheet Music")
if not os.path.exists(SHEET_MUSIC_DIR):
    os.makedirs(SHEET_MUSIC_DIR)

ICON_DIR = resource_path("icons")
WALLPAPER_DIR = resource_path("wallpaper")
if not os.path.exists(WALLPAPER_DIR):
    os.makedirs(WALLPAPER_DIR)

CONFIG_FILE = resource_path("config.json")

note_to_key = {
    "1Key0": "y",
    "1Key1": "u",
    "1Key2": "i",
    "1Key3": "o",
    "1Key4": "p",
    "1Key5": "h",
    "1Key6": "j",
    "1Key7": "k",
    "1Key8": "l",
    "1Key9": "semicolon",
    "1Key10": "n",
    "1Key11": "m",
    "1Key12": "comma",
    "1Key13": "period",
    "1Key14": "slash",
    "2Key0": "y",
    "2Key1": "u",
    "2Key2": "i",
    "2Key3": "o",
    "2Key4": "p",
    "2Key5": "h",
    "2Key6": "j",
    "2Key7": "k",
    "2Key8": "l",
    "2Key9": "semicolon",
    "2Key10": "n",
    "2Key11": "m",
    "2Key12": "comma",
    "2Key13": "period",
    "2Key14": "slash",
}


def _ensure_modifier_keys_released():
    try:
        import keyboard
    except Exception:
        keyboard = None
    modifiers = (
        "ctrl",
        "left ctrl",
        "right ctrl",
        "alt",
        "left alt",
        "right alt",
        "shift",
        "left shift",
        "right shift",
        "win",
        "windows",
        "left windows",
        "right windows",
        "command",
        "option",
    )
    fallback_map = {
        "ctrl": "ctrl",
        "left ctrl": "ctrlleft",
        "right ctrl": "ctrlright",
        "alt": "alt",
        "left alt": "altleft",
        "right alt": "altright",
        "shift": "shift",
        "left shift": "shiftleft",
        "right shift": "shiftright",
        "win": "win",
        "windows": "win",
        "left windows": "winleft",
        "right windows": "winright",
        "command": "command",
        "option": "option",
    }
    for mod in modifiers:
        if keyboard:
            try:
                while keyboard.is_pressed(mod):
                    keyboard.release(mod)
                    time.sleep(0.01)
                keyboard.release(mod)
                continue
            except Exception:
                pass
        py_key = fallback_map.get(mod)
        if not py_key:
            continue
        try:
            pyautogui.keyUp(py_key)
        except Exception:
            pass


class PlayerWorker(QObject):
    status = Signal(str)
    progress = Signal(float)
    elapsed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        notes_by_time,
        sorted_times,
        bpm_getter,
        ensure_game_window_active,
        allow_reactivate_getter,
    ):
        super().__init__()
        self.notes_by_time = notes_by_time
        self.sorted_times = sorted_times
        self.bpm_getter = bpm_getter
        self.ensure_game_window_active = ensure_game_window_active
        self.allow_reactivate_getter = allow_reactivate_getter
        self._stop = threading.Event()
        self._pause = threading.Event()
        self._pause.set()
        self._seek_idx = -1  # 负数表示不跳转
        self._lock = threading.Lock()

    def stop(self):
        self._stop.set()
        self._pause.set()  # 确保不会卡在暂停循环

    def pause(self):
        self._pause.clear()

    def resume(self):
        self._pause.set()

    def seek(self, idx):
        """Request the worker to jump to a specific note index."""
        with self._lock:
            self._seek_idx = idx
        # If paused, briefly un-pause so the loop picks up the seek
        self._pause.set()

    @Slot()
    def run(self):
        try:
            import keyboard
        except Exception:
            keyboard = None
        if not self.sorted_times or not self.notes_by_time:
            self.status.emit("未加载乐谱，无法演奏")
            self.finished.emit()
            return
        total = len(self.sorted_times)
        t0 = self.sorted_times[0]

        time.sleep(0.5)
        idx = 0
        while idx < total:
            if self._stop.is_set():
                break
            # 检查是否有 seek 请求
            with self._lock:
                if self._seek_idx >= 0:
                    idx = max(0, min(self._seek_idx, total - 1))
                    self._seek_idx = -1
            while not self._pause.is_set():
                if self._stop.is_set():
                    break
                # 暂停期间也检查 seek
                with self._lock:
                    if self._seek_idx >= 0:
                        idx = max(0, min(self._seek_idx, total - 1))
                        self._seek_idx = -1
                        break
                time.sleep(0.05)
            if self._stop.is_set():
                break
            allow_reactivate = self.allow_reactivate_getter()
            if not self.ensure_game_window_active(allow_reactivate=allow_reactivate):
                self.status.emit("检测到游戏窗口不在前台，等待玩家返回...")
                while not self._stop.is_set() and not self.ensure_game_window_active(
                    allow_reactivate=allow_reactivate
                ):
                    time.sleep(0.2)
                if self._stop.is_set():
                    break
            t = self.sorted_times[idx]
            keys = self.notes_by_time[t]
            _ensure_modifier_keys_released()
            for k in keys:
                key = note_to_key.get(k)
                if not key:
                    continue
                if keyboard:
                    try:
                        keyboard.press(key)
                        continue
                    except Exception:
                        pass
                try:
                    pyautogui.keyDown(key)
                except Exception:
                    pass
            time.sleep(0.05)
            for k in keys:
                key = note_to_key.get(k)
                if not key:
                    continue
                if keyboard:
                    try:
                        keyboard.release(key)
                        continue
                    except Exception:
                        pass
                try:
                    pyautogui.keyUp(key)
                except Exception:
                    pass
            elapsed_sec = max(0, (t - t0) / 1000)
            m, s = divmod(int(elapsed_sec), 60)
            self.elapsed.emit(f"{m}:{s:02d}")
            self.progress.emit((idx + 1) / total)
            self.status.emit(f"演奏进度: {idx + 1}/{total}")

            if idx < total - 1:
                try:
                    current_bpm = int(self.bpm_getter())
                    bpm_factor = 120.0 / current_bpm if current_bpm > 0 else 1.0
                except Exception:
                    bpm_factor = 1.0
                interval = (self.sorted_times[idx + 1] - t) / 1000.0 * bpm_factor
                if interval > 0:
                    time.sleep(interval)
            idx += 1

        self.finished.emit()


# ═══════════════════════════════════════════════════════════════
#   CUSTOM WIDGETS — matching fjasl/qt_player-re design
# ═══════════════════════════════════════════════════════════════


class MusicWindow(MusicUIViewMixin, QWidget):
    _OUTER_R = 20
    _PANEL_R = 14
    _PAD = 18
    _GAP = 8
    _SIDEBAR_W = 54

    # 信号：用于将keyboard热键回调安全转发到主线程
    _sig_toggle_play = Signal()
    _sig_focus_window = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("SkyAutoMusic 自动弹琴")
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowMinimizeButtonHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(720, 380)

        # drag state
        self._dragging = False
        self._drag_pos = QPoint()

        # ── load config ──
        self.config_state = {}
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    self.config_state = json.load(f)
            except Exception:
                self.config_state = {}
        cfg = self.config_state
        if cfg.get("x") is not None and cfg.get("y") is not None:
            self.move(cfg["x"], cfg["y"])

        self.wallpaper_name = cfg.get("wallpaper", "")
        self.github_url = cfg.get("github_url", "")
        self.group_url = cfg.get("group_url", "")
        self.hotkeys = {"toggle": "F5", "focus": "F6"}
        self._is_playing = False
        self._is_paused = False
        self._is_topmost = False  # 脚本窗口置顶状态

        self.favorite_file = resource_path("favorites.json")
        self.favorites = set()
        self.load_favorites()

        self.player_thread = None
        self.player_worker = None
        self.notes_by_time = None
        self.sorted_times = None
        self.game_hwnd = None
        self.current_loaded_music = None
        self._playing_music_name = None   # 正在播放的曲目名
        self.bpm_original = 120

        self._icon_dir = ICON_DIR
        self._build_ui()
        self._init_wallpaper_settings()
        self.refresh_music_list(auto_select_first=False)
        self._setup_timers()
        # 初始化欢迎信息
        self._show_welcome_screen()

        # 连接热键信号到主线程槽
        self._sig_toggle_play.connect(self.toggle_play, Qt.QueuedConnection)
        self._sig_focus_window.connect(self.focus_script_window, Qt.QueuedConnection)

    # ══════════════  GLASS-FRAME PAINTING  ══════════════

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._drag_pos = event.globalPosition().toPoint() - self.pos()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._dragging and (event.buttons() & Qt.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._dragging = False

    # 窗口已固定尺寸，禁用双击全屏功能
    # def mouseDoubleClickEvent(self, event):
    #     if self.isMaximized():
    #         self.showNormal()
    #     else:
    #         self.showMaximized()

    # ══════════════  UI CONSTRUCTION  ══════════════

    def on_nav_changed(self, idx):
        if idx == 1 and self._is_playing and self._playing_music_name:
            self._update_song_display(self._playing_music_name)
            self.update_heart_icon()

    def _setup_timers(self):
        self.dir_timer = QTimer(self)
        self.dir_timer.timeout.connect(self.check_music_dir)
        self.dir_timer.start(1000)

    def _list_wallpapers(self):
        exts = (".png", ".jpg", ".jpeg", ".bmp", ".webp")
        try:
            files = [
                f
                for f in os.listdir(WALLPAPER_DIR)
                if f.lower().endswith(exts)
            ]
        except Exception:
            return []
        return sorted(files)

    def _refresh_wallpaper_list(self, select=None):
        files = self._list_wallpapers()
        self.wallpaper_combo.blockSignals(True)
        self.wallpaper_combo.clear()
        self.wallpaper_combo.addItem("无", "")
        for f in files:
            self.wallpaper_combo.addItem(f, f)
        if select and select in files:
            idx = self.wallpaper_combo.findData(select)
            if idx >= 0:
                self.wallpaper_combo.setCurrentIndex(idx)
            else:
                self.wallpaper_combo.setCurrentIndex(0)
        else:
            self.wallpaper_combo.setCurrentIndex(0)
        self.wallpaper_combo.blockSignals(False)

    def _apply_wallpaper(self, name):
        if not name:
            self.wallpaper_name = ""
            self.set_wallpaper_image("")
            return
        path = os.path.join(WALLPAPER_DIR, name)
        if not os.path.exists(path):
            self.wallpaper_name = ""
            self.set_wallpaper_image("")
            return
        self.wallpaper_name = name
        self.set_wallpaper_image(path)

    def _init_wallpaper_settings(self):
        self._refresh_wallpaper_list(select=self.wallpaper_name)
        # Default to the first image if not set
        if not self.wallpaper_combo.currentData() and self.wallpaper_combo.count() > 1:
            self.wallpaper_combo.setCurrentIndex(1)
        self._apply_wallpaper(self.wallpaper_combo.currentData())
        self._update_intro_links()

    def on_wallpaper_selected(self, idx):
        if idx < 0:
            return
        self._apply_wallpaper(self.wallpaper_combo.currentData())

    def on_wallpaper_refresh(self):
        current = self.wallpaper_combo.currentData()
        self._refresh_wallpaper_list(select=current)
        self._apply_wallpaper(self.wallpaper_combo.currentData())

    def on_wallpaper_clear(self):
        self.wallpaper_combo.setCurrentIndex(0)

    def _short_link(self, url, max_len=28):
        if not url:
            return "未设置"
        try:
            from urllib.parse import urlparse

            p = urlparse(url)
            host = p.netloc or p.path.split("/")[0]
            path = p.path.strip("/")
            tail = path.split("/")[-1] if path else ""
            text = host
            if tail:
                text = f"{host}/…/{tail}" if "/" in path else f"{host}/{tail}"
            if len(text) > max_len:
                return text[: max_len - 1] + "…"
            return text
        except Exception:
            return url if len(url) <= max_len else url[: max_len - 1] + "…"

    def _copy_to_clipboard(self, text):
        if not text:
            return False
        QApplication.clipboard().setText(text)
        return True

    def _flash_copy_success(self, btn):
        if not btn:
            return
        if btn.property("_orig_text") is None:
            btn.setProperty("_orig_text", btn.text())
        if btn.property("_orig_style") is None:
            btn.setProperty("_orig_style", btn.styleSheet())
        btn.setText("✔")
        btn.setStyleSheet(
            "QToolButton { background: rgba(0,206,209,0.16); color: #00CED1;"
            "border: 1px solid rgba(0,206,209,0.6); border-radius: 8px; padding: 2px 8px; }"
        )

        def _restore():
            orig_text = btn.property("_orig_text")
            orig_style = btn.property("_orig_style")
            if orig_text is not None:
                btn.setText(orig_text)
            if orig_style is not None:
                btn.setStyleSheet(orig_style)

        QTimer.singleShot(2000, _restore)

    def copy_github_link(self):
        if self._copy_to_clipboard(self.github_url):
            self._flash_copy_success(self.copy_github_btn)

    def copy_group_link(self):
        if self._copy_to_clipboard(self.group_url):
            self._flash_copy_success(self.copy_group_btn)

    def _update_intro_links(self):
        if hasattr(self, "github_label"):
            self.github_label.setText(self._short_link(self.github_url))
        if hasattr(self, "group_label"):
            self.group_label.setText(self._short_link(self.group_url))
        if hasattr(self, "copy_github_btn"):
            self.copy_github_btn.setEnabled(bool(self.github_url))
        if hasattr(self, "copy_group_btn"):
            self.copy_group_btn.setEnabled(bool(self.group_url))

    def on_music_tab_changed(self):
        self.refresh_music_list()

    def on_search(self):
        self.refresh_music_list()

    def refresh_music_list(self, keep_selection=None, auto_select_first=True):
        self.all_music_files = self.get_all_music_files()
        keyword = self.search_entry.text().lower().strip()
        files = self.all_music_files[:]
        if keyword:
            files = [f for f in files if keyword in f.lower()]
        if self.tab_fav.isChecked():
            files = [f for f in files if self._fav_key(f) in self.favorites]
        self.filtered_music_files = files
        self.music_list.clear()
        for f in files:
            self.music_list.addItem(f)
        if files:
            if keep_selection and keep_selection in files:
                idx = files.index(keep_selection)
                self.music_list.setCurrentRow(idx)
            elif auto_select_first:
                self.music_list.setCurrentRow(0)
        else:
            self._clear_song_display()
        self.lib_status.setText(f"共 {len(files)} 首乐谱")

    def _on_lib_double_click(self, item):
        """Double-click loads song and switches to player page, stopping current if needed."""
        if item:
            if self._is_playing:
                self.stop_play()
            self.on_list_selection()
            if self.load_music():
                self._on_nav(idx=1)
                self.start_play()

    def get_all_music_files(self):
        files = [
            f
            for f in os.listdir(SHEET_MUSIC_DIR)
            if f.lower().endswith((".json", ".txt"))
        ]
        # Prefer .txt when both .json and .txt exist with the same stem
        by_stem = {}
        for f in files:
            stem, ext = os.path.splitext(f)
            ext = ext.lower()
            if stem not in by_stem or ext == ".txt":
                by_stem[stem] = f
        return sorted(by_stem.values())

    def on_list_selection(self):
        item = self.music_list.currentItem()
        if item:
            filename = item.text()
            # 总是更新播放页显示（播放中切歌也需要更新）
            self._update_song_display(filename)
            # 更新心形图标以显示该曲子是否被收藏
            if self._fav_key(filename) in self.favorites:
                self.heart_btn.set_icon(self._icon("player/heart-solid.svg"))
            else:
                self.heart_btn.set_icon(self._icon("player/heart-regular.svg"))
            # 读取该歌曲文件的BPM值，更新bpm_original（用于重置按钮）
            self._load_file_bpm(filename)

    def _clear_song_display(self):
        self.info_title.setText("")
        self.info_artist.setText("")
        self.info_trans.setText("")

    def _show_welcome_screen(self):
        """显示欢迎页面"""
        self.info_title.setText("SkyAutoMusic")
        self.info_artist.setText("光遇自动弹琴脚本")
        self.info_trans.setText("请在左侧歌曲列表中选择乐谱，或双击开始播放")
        self.current_loaded_music = None
        self.heart_btn.set_icon(self._icon("player/heart-regular.svg"))
        # 清除列表选中状态
        self.music_list.clearSelection()
        self.music_list.setCurrentRow(-1)

    def _update_song_display(self, filename):
        if not filename:
            self._clear_song_display()
            return
        path = os.path.join(SHEET_MUSIC_DIR, filename)
        try:
            data = load_json(path)
        except Exception:
            self._clear_song_display()
            return
        meta = extract_metadata(data)
        name = meta.get("name") or filename
        author = meta.get("author") or ""
        transcribed = meta.get("transcribed") or ""
        self.info_title.setText(name)
        self.info_artist.setText(author)
        self.info_trans.setText(f"\u5236\u8c31: {transcribed}" if transcribed else "")

    def _load_file_bpm(self, filename):
        """Read BPM from file and update UI."""
        if not filename:
            return
        path = os.path.join(SHEET_MUSIC_DIR, filename)
        try:
            data = load_json(path)
        except Exception:
            return
        file_bpm = get_bpm(data, 120)
        self.bpm_original = file_bpm
        # Update BPM controls when switching songs
        self.bpm_slider.setValue(int(file_bpm))
        self.bpm_val_label.setText(str(int(file_bpm)))
        self.bpm_entry.setText(str(int(file_bpm)))

    def load_music(self):
        item = self.music_list.currentItem()
        if not item:
            QMessageBox.warning(self, "\u63d0\u793a", "\u8bf7\u5148\u9009\u62e9\u4e50\u8c31")
            return False
        selected = item.text()
        path = os.path.join(SHEET_MUSIC_DIR, selected)
        try:
            music_json = load_json(path)
        except Exception as e:
            QMessageBox.critical(self, "\u9519\u8bef", str(e))
            return False
        try:
            song_notes, file_bpm = extract_song_notes(music_json)
        except Exception as e:
            QMessageBox.critical(self, "\u9519\u8bef", str(e))
            return False
        # Keep original BPM from file
        self.bpm_original = file_bpm
        self.current_loaded_music = selected
        notes_by_time = defaultdict(list)
        for note in song_notes:
            notes_by_time[note["time"]].append(note["key"])
        self.notes_by_time = notes_by_time
        self.sorted_times = sorted(notes_by_time.keys())
        if self.sorted_times and len(self.sorted_times) >= 2:
            total_ms = self.sorted_times[-1] - self.sorted_times[0]
            total_sec = max(0, total_ms / 1000)
            m, s = divmod(int(total_sec), 60)
            self.total_label.setText(f"{m}:{s:02d}")
        else:
            self.total_label.setText("0:00")
        self.elapsed_label.setText("0:00")
        self.progress_bar.setValue(0)
        # update player page display
        self._update_song_display(selected)
        return True

    def on_bpm_slider(self, value):
        self.bpm_val_label.setText(str(int(value)))
        self.bpm_entry.setText(str(int(value)))

    def on_bpm_entry(self):
        try:
            val = int(self.bpm_entry.text())
        except Exception:
            val = self.bpm_original
        val = max(40, min(600, val))
        self.bpm_entry.setText(str(val))
        self.bpm_slider.setValue(val)

    def on_bpm_reset(self):
        self.bpm_slider.setValue(int(self.bpm_original))
        self.bpm_val_label.setText(str(int(self.bpm_original)))
        self.bpm_entry.setText(str(int(self.bpm_original)))

    # ══════════════  FAVORITES  ══════════════

    def on_music_list_context_menu(self, pos):
        item = self.music_list.itemAt(pos)
        if not item:
            return
        filename = item.text()
        menu = QMenu(self)
        if self._fav_key(filename) in self.favorites:
            action = menu.addAction("取消收藏")
        else:
            action = menu.addAction("收藏")
        chosen = menu.exec(self.music_list.mapToGlobal(pos))
        if chosen == action:
            self.toggle_favorite(filename)

    def toggle_favorite(self, filename):
        key = self._fav_key(filename)
        if key in self.favorites:
            self.favorites.remove(key)
        else:
            self.favorites.add(key)
        self.save_favorites()
        # 刷新列表但保持当前选中项
        self.refresh_music_list(keep_selection=filename)

    def toggle_current_favorite(self):
        """收藏/取消收藏当前选中的曲子"""
        item = self.music_list.currentItem()
        if not item:
            QMessageBox.information(self, "提示", "请先选择乐谱")
            return
        filename = item.text()
        key = self._fav_key(filename)
        if key in self.favorites:
            self.favorites.remove(key)
            self.status_label.setText(f"已取消收藏: {filename}")
        else:
            self.favorites.add(key)
            self.status_label.setText(f"已收藏: {filename}")
        self.save_favorites()
        # 更新心形图标
        if key in self.favorites:
            self.heart_btn.set_icon(self._icon("player/heart-solid.svg"))
        else:
            self.heart_btn.set_icon(self._icon("player/heart-regular.svg"))
        # 刷新列表但保持当前选中项
        self.refresh_music_list(keep_selection=filename)

    def update_heart_icon(self):
        """根据当前曲子是否被收藏更新心形图标"""
        # 优先使用已加载的歌曲，如果没有则使用列表选中项
        filename = self.current_loaded_music
        if not filename:
            item = self.music_list.currentItem()
            if item:
                filename = item.text()
        
        if filename and self._fav_key(filename) in self.favorites:
            self.heart_btn.set_icon(self._icon("player/heart-solid.svg"))
        else:
            self.heart_btn.set_icon(self._icon("player/heart-regular.svg"))

    def _fav_key(self, filename):
        return os.path.splitext(filename)[0]

    def load_favorites(self):
        try:
            with open(self.favorite_file, "r", encoding="utf-8") as f:
                raw = json.load(f)
                self.favorites = {self._fav_key(x) for x in raw}
        except Exception:
            self.favorites = set()

    def save_favorites(self):
        try:
            with open(self.favorite_file, "w", encoding="utf-8") as f:
                json.dump(list(self.favorites), f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def check_music_dir(self):
        current_files = set(self.get_all_music_files())
        if not hasattr(self, "last_music_files"):
            self.last_music_files = current_files
            return
        if current_files != self.last_music_files:
            self.last_music_files = current_files
            self.refresh_music_list() 

    # ══════════════  PLAYBACK  ══════════════

    def toggle_play(self):
        """F5 / play button: toggle between start, pause, and resume."""
        if self._is_playing and not self._is_paused:
            # 正在播放 → 暂停
            self.pause_play()
        elif self._is_playing and self._is_paused:
            # 已暂停 → 继续
            self.resume_play()
        else:
            # 未播放 → 开始
            self.start_play()

    def pause_play(self):
        """Pause playback without destroying the thread."""
        if self.player_worker:
            self.player_worker.pause()
        self._is_paused = True
        self.play_btn.set_icon(self._icon("play-solid.svg"))
        self.play_btn.setToolTip("继续演奏")
        self.status_label.setText("已暂停")

    def resume_play(self):
        """Resume playback from paused state."""
        if self.player_worker:
            self.player_worker.resume()
        self._is_paused = False
        self.play_btn.set_icon(self._icon("player/pause-solid.svg"))
        self.play_btn.setToolTip("暂停")
        self.status_label.setText("演奏中…")

    def play_prev(self):
        """切换到上一首，如正在播放则自动切歌"""
        was_playing = self._is_playing
        if was_playing:
            self.stop_play()
        row = self.music_list.currentRow()
        if row > 0:
            self.music_list.setCurrentRow(row - 1)
        elif self.music_list.count() > 0:
            self.music_list.setCurrentRow(self.music_list.count() - 1)
        if was_playing:
            self.start_play()

    def play_next(self):
        """切换到下一首，如正在播放则自动切歌"""
        was_playing = self._is_playing
        if was_playing:
            self.stop_play()
        row = self.music_list.currentRow()
        if row < self.music_list.count() - 1:
            self.music_list.setCurrentRow(row + 1)
        elif self.music_list.count() > 0:
            self.music_list.setCurrentRow(0)
        if was_playing:
            self.start_play()

    def play_random_next(self):
        """随机选择一首歌并开始播放"""
        if self.music_list.count() == 0:
            QMessageBox.information(self, "提示", "乐谱列表为空")
            return
        import random
        random_row = random.randint(0, self.music_list.count() - 1)
        self.music_list.setCurrentRow(random_row)
        if self._is_playing:
            self.stop_play()
        self.start_play()

    # ── thread lifecycle helpers ──

    @Slot(float)
    def _on_worker_progress(self, p):
        if not self._user_dragging_progress:
            self.progress_bar.setValue(int(p * 1000))

    def _on_progress_pressed(self):
        self._user_dragging_progress = True

    def _on_progress_moved(self, value):
        """用户正在拖动滑块时实时更新时间显示"""
        if self.sorted_times and len(self.sorted_times) >= 2:
            total = len(self.sorted_times)
            target_idx = int(value / 1000.0 * total)
            target_idx = max(0, min(target_idx, total - 1))
            t = self.sorted_times[target_idx]
            t0 = self.sorted_times[0]
            elapsed_sec = max(0, (t - t0) / 1000)
            m, s = divmod(int(elapsed_sec), 60)
            self.elapsed_label.setText(f"{m}:{s:02d}")

    def _on_progress_released(self):
        self._user_dragging_progress = False
        self._seek_to_progress_value()

    def _seek_to_progress_value(self):
        """根据进度条当前值跳转播放位置"""
        if self.player_worker and self._is_playing:
            total = len(self.sorted_times) if self.sorted_times else 0
            if total > 0:
                target_idx = int(self.progress_bar.value() / 1000.0 * total)
                target_idx = max(0, min(target_idx, total - 1))
                self.player_worker.seek(target_idx)
                # 如果当前是暂停状态，自动继续播放
                if self._is_paused:
                    self.resume_play()

    def _cleanup_thread(self):
        """Safely stop worker and wait for QThread to finish."""
        if self.player_worker:
            self.player_worker.stop()
        if self.player_thread:
            self.player_thread.quit()
            if not self.player_thread.wait(3000):
                self.player_thread.terminate()
                self.player_thread.wait(1000)
        self.player_thread = None
        self.player_worker = None

    def start_play(self):
        if self._is_playing:
            return
        # clean up leftover thread from a previous run
        self._cleanup_thread()
        if not self.check_and_set_game_window():
            return
        if not self.load_music():
            return
        self.player_thread = QThread()
        self.player_worker = PlayerWorker(
            self.notes_by_time,
            self.sorted_times,
            bpm_getter=lambda: self.bpm_slider.value(),
            ensure_game_window_active=self.ensure_game_window_active,
            allow_reactivate_getter=lambda: True,
        )
        self.player_worker.moveToThread(self.player_thread)
        self.player_thread.started.connect(self.player_worker.run)
        self.player_worker.status.connect(self.status_label.setText, Qt.QueuedConnection)
        self.player_worker.progress.connect(self._on_worker_progress, Qt.QueuedConnection)
        self.player_worker.elapsed.connect(self.elapsed_label.setText, Qt.QueuedConnection)
        self.player_worker.finished.connect(self.on_play_finished, Qt.QueuedConnection)
        self.player_thread.start()
        self._is_playing = True
        self._is_paused = False
        self._playing_music_name = self.current_loaded_music
        self.play_btn.set_icon(self._icon("player/pause-solid.svg"))
        self.play_btn.setToolTip("暂停")
        self.status_label.setText("演奏中…")
        self.update_heart_icon()
        # switch to player page
        self._on_nav(idx=1)

    def on_play_finished(self):
        # If stop_play() already cleaned up, skip duplicate UI update
        if not self._is_playing:
            return
        self._cleanup_thread()
        self._is_playing = False
        self._is_paused = False
        self._playing_music_name = None
        self.play_btn.set_icon(self._icon("play-solid.svg"))
        self.play_btn.setToolTip("开始演奏")
        self.status_label.setText("演奏结束")

    def stop_play(self):
        self._cleanup_thread()
        self.progress_bar.setValue(0)
        self.elapsed_label.setText("0:00")
        self._is_playing = False
        self._is_paused = False
        self._playing_music_name = None
        self.play_btn.set_icon(self._icon("play-solid.svg"))
        self.play_btn.setToolTip("开始演奏")
        self.status_label.setText("已停止")
        self.ensure_game_window_active(True)

    # ══════════════  GAME WINDOW  ══════════════

    def ensure_game_window_active(self, allow_reactivate=True):
        hwnd = (
            self.game_hwnd
            if self.game_hwnd and win32gui.IsWindow(self.game_hwnd)
            else None
        )
        if not hwnd:
            if allow_reactivate and self.check_and_set_game_window():
                hwnd = (
                    self.game_hwnd
                    if self.game_hwnd and win32gui.IsWindow(self.game_hwnd)
                    else None
                )
            if not hwnd:
                return False
        fg = win32gui.GetForegroundWindow()
        if fg == hwnd:
            return True
        if not allow_reactivate:
            return False
        try:
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            attach_tid = None
            try:
                target_tid = win32process.GetWindowThreadProcessId(hwnd)[0]
                current_tid = ctypes.windll.kernel32.GetCurrentThreadId()
                if target_tid and current_tid:
                    ctypes.windll.user32.AttachThreadInput(current_tid, target_tid, True)
                    attach_tid = (current_tid, target_tid)
                    win32gui.SetForegroundWindow(hwnd)
            except Exception:
                pass
            finally:
                if attach_tid:
                    ctypes.windll.user32.AttachThreadInput(attach_tid[0], attach_tid[1], False)
        time.sleep(0.05)
        return win32gui.GetForegroundWindow() == hwnd


    def check_and_set_game_window(self):
        def enum_windows_callback(hwnd, result):
            if win32gui.IsWindowVisible(hwnd) and win32gui.IsWindowEnabled(hwnd):
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                try:
                    proc = psutil.Process(pid)
                    name = proc.name()
                    if name.lower().startswith("sky"):
                        result["Sky"] = hwnd
                    elif "光遇" in name:
                        result["光遇"] = hwnd
                except Exception:
                    pass

        result = {}
        win32gui.EnumWindows(enum_windows_callback, result)
        hwnd = result.get("Sky") or result.get("光遇")
        if hwnd:
            self.game_hwnd = hwnd
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
            self.raise_()
            return True
        QMessageBox.warning(
            self,
            "未检测到游戏",
            "未找到进程名为 'Sky' 或 '光遇' 的游戏窗口，请先打开游戏。",
        )
        return False

    # ══════════════  HOTKEYS  ══════════════

    def bind_hotkeys(self):
        try:
            import keyboard
        except Exception as e:
            QMessageBox.warning(self, "热键失败", f"热键模块不可用: {e}")
            return
        try:
            keyboard.unhook_all_hotkeys()
        except Exception:
            pass
        try:
            keyboard.add_hotkey(self.hotkeys["toggle"], lambda: self._sig_toggle_play.emit())
            keyboard.add_hotkey(self.hotkeys["focus"], lambda: self._sig_focus_window.emit())
            # 成功注册热键，显示提示
            self.status_label.setText("热键已启用: F5-播放/停止, F6-窗口置顶")
        except Exception as e:
            QMessageBox.warning(
                self, "热键注册失败",
                f"全局热键注册失败，请以管理员权限运行程序。\n错误: {e}",
            )

    def focus_script_window(self):
        """F6: 切换脚本窗口显示/隐藏到游戏后面"""
        try:
            hwnd = int(self.winId())
            if self._is_topmost:
                # 取消置顶 → 把脚本藏到游戏后面
                win32gui.SetWindowPos(
                    hwnd, win32con.HWND_NOTOPMOST, 0, 0, 0, 0,
                    win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE
                )
                self._is_topmost = False
                # 如果游戏窗口未缓存，先尝试查找
                ghwnd = self.game_hwnd
                if not ghwnd or not win32gui.IsWindow(ghwnd):
                    self.check_and_set_game_window()
                    ghwnd = self.game_hwnd
                # 把游戏窗口拉到前台
                if ghwnd and win32gui.IsWindow(ghwnd):
                    try:
                        win32gui.ShowWindow(ghwnd, win32con.SW_RESTORE)
                        # AttachThreadInput 绕过 Windows 前台限制
                        target_tid = win32process.GetWindowThreadProcessId(ghwnd)[0]
                        cur_tid = ctypes.windll.kernel32.GetCurrentThreadId()
                        ctypes.windll.user32.AttachThreadInput(cur_tid, target_tid, True)
                        win32gui.SetForegroundWindow(ghwnd)
                        ctypes.windll.user32.AttachThreadInput(cur_tid, target_tid, False)
                    except Exception:
                        pass
                self.status_label.setText("脚本已隐藏到游戏后面 (F6)")
            else:
                # 置顶并显示到前台
                win32gui.SetWindowPos(
                    hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0,
                    win32con.SWP_NOMOVE | win32con.SWP_NOSIZE
                )
                self._is_topmost = True
                self.status_label.setText("脚本窗口已置顶 (F6)")
        except Exception as e:
            self.status_label.setText(f"置顶失败: {e}")

    # ══════════════  CLOSE  ══════════════

    def closeEvent(self, event):
        # Stop playback thread first to avoid QThread crash on exit
        self._cleanup_thread()
        try:
            geo = self.geometry()
            cfg = dict(self.config_state) if isinstance(self.config_state, dict) else {}
            cfg.update({
                "x": geo.x(),
                "y": geo.y(),
                "wallpaper": self.wallpaper_name,
            })
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        try:
            import keyboard
            keyboard.unhook_all_hotkeys()
        except Exception:
            pass
        super().closeEvent(event)


# ─────────────────────────  ENTRY POINT  ─────────────────────────


def main():
    app = QApplication([])
    apply_qt_theme(app)
    window = MusicWindow()
    window.bind_hotkeys()
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
 

