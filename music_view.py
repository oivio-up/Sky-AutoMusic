import os

from PySide6.QtCore import (
    Qt,
    QPropertyAnimation,
    QEasingCurve,
    QPoint,
    QRectF,
    Signal,
    Property,
)
from PySide6.QtGui import (
    QColor,
    QPainter,
    QCursor,
    QPainterPath,
    QRegion,
    QIntValidator,
    QPixmap,
    QIcon,
    QAction,
)
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QPushButton,
    QLabel,
    QLineEdit,
    QListWidget,
    QSlider,
    QToolButton,
    QButtonGroup,
    QComboBox,
    QSizeGrip,
)
from PySide6.QtSvg import QSvgRenderer



def icon_path(icon_dir, relative):
    """Return absolute path to an icon SVG."""
    return os.path.join(icon_dir, relative)


def _create_colored_renderer(svg_file, color):
    """Load SVG, replace fill color, return QSvgRenderer for crisp vector rendering."""
    try:
        with open(svg_file, "r", encoding="utf-8") as f:
            svg_data = f.read()
    except Exception:
        return None
    hex_color = color.name()
    svg_data = svg_data.replace('fill="#ffffff"', f'fill="{hex_color}"')
    svg_data = svg_data.replace("fill='#ffffff'", f"fill='{hex_color}'")
    if hex_color not in svg_data:
        import re
        svg_data = re.sub(r'fill="[^"]*"', f'fill="{hex_color}"', svg_data)
    renderer = QSvgRenderer(svg_data.encode("utf-8"))
    return renderer if renderer.isValid() else None


def _render_svg_icon(svg_file, color, size):
    renderer = _create_colored_renderer(svg_file, color)
    if not renderer:
        return None
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    renderer.render(p)
    p.end()
    return pm


class RoundedPanel(QWidget):
    """Black rounded-corner container (like RoundCornorContainer in ref)."""

    def __init__(self, radius=14, bg=QColor(10, 10, 15), parent=None):
        super().__init__(parent)
        self._radius = radius
        self._bg = bg

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(self._bg)
        p.drawRoundedRect(QRectF(self.rect()), self._radius, self._radius)
        p.end()


class WallpaperPanel(QWidget):
    """Panel that paints a scaled wallpaper image as background."""

    def __init__(self, radius=14, bg=QColor(16, 16, 28), parent=None):
        super().__init__(parent)
        self._radius = radius
        self._bg = bg
        self._pixmap = QPixmap()

    def set_image(self, path):
        if path and os.path.exists(path):
            pm = QPixmap(path)
            self._pixmap = pm if not pm.isNull() else QPixmap()
        else:
            self._pixmap = QPixmap()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)
        p.setClipPath(path)

        if self._pixmap.isNull():
            p.setPen(Qt.NoPen)
            p.setBrush(self._bg)
            p.drawRoundedRect(rect, self._radius, self._radius)
            p.end()
            return

        # Cover-fit scaling
        pm = self._pixmap
        sw = rect.width()
        sh = rect.height()
        if sw <= 0 or sh <= 0:
            p.end()
            return
        scale = max(sw / pm.width(), sh / pm.height())
        w = pm.width() * scale
        h = pm.height() * scale
        x = rect.x() + (sw - w) / 2
        y = rect.y() + (sh - h) / 2
        p.drawPixmap(int(x), int(y), int(w), int(h), pm)
        p.end()


class NavButton(QWidget):
    """Sidebar navigation button with SVG icon and hover/press scale animation."""

    clicked = Signal()

    def __init__(self, svg_file: str, icon_size=18, parent=None):
        super().__init__(parent)
        self._svg_file = svg_file
        self._icon_size = icon_size
        self._checked = False
        self._hovered = False
        self._pressed = False
        self._scale = 1.0
        self.setFixedSize(42, 42)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setAttribute(Qt.WA_Hover)
        self._anim = QPropertyAnimation(self, b"scale_prop", self)
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.OutQuad)
        self._renderer_cache = {}

    def _get_renderer(self, color):
        key = color.name()
        if key not in self._renderer_cache:
            self._renderer_cache[key] = _create_colored_renderer(
                self._svg_file, color
            )
        return self._renderer_cache[key]

    def _get_scale(self):
        return self._scale

    def _set_scale(self, v):
        self._scale = v
        self.update()

    scale_prop = Property(float, _get_scale, _set_scale)

    def set_checked(self, c):
        self._checked = c
        self.update()

    def is_checked(self):
        return self._checked

    def _animate_to(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event):
        self._hovered = True
        if not self._pressed:
            self._animate_to(0.8)
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self._pressed = False
        self._animate_to(1.0)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self._hovered = True
            self._animate_to(0.7)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = False
            if self._hovered:
                self._animate_to(0.8)
                self.clicked.emit()
            else:
                self._animate_to(1.0)
            event.accept()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())

        if self._checked:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 206, 209, 38))
            inset_x = max(0, (r.width() - 42) / 2)
            inset_y = max(0, (r.height() - 42) / 2)
            p.drawRoundedRect(
                r.adjusted(inset_x, inset_y, -inset_x, -inset_y), 12, 12
            )

        p.save()
        c = r.center()
        p.translate(c)
        p.scale(self._scale, self._scale)
        p.translate(-c)

        color = QColor(0, 206, 209) if self._checked else QColor(136, 136, 170)
        if self._hovered and not self._checked:
            color = QColor(200, 200, 220)

        renderer = self._get_renderer(color)
        if renderer:
            icon_rect = QRectF(0, 0, self._icon_size, self._icon_size)
            icon_rect.moveCenter(r.center())
            renderer.render(p, icon_rect)
        p.restore()
        p.end()


class LogoButton(QWidget):
    """Top logo button with the same hover/press feel as nav icons."""

    clicked = Signal()

    def __init__(self, text="♪", parent=None):
        super().__init__(parent)
        self._text = text
        self._checked = False
        self._hovered = False
        self._pressed = False
        self._scale = 1.0
        self.setFixedSize(42, 42)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setAttribute(Qt.WA_Hover)
        self._anim = QPropertyAnimation(self, b"logo_scale", self)
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.OutQuad)

    def _get_scale(self):
        return self._scale

    def _set_scale(self, v):
        self._scale = v
        self.update()

    logo_scale = Property(float, _get_scale, _set_scale)

    def set_checked(self, c):
        self._checked = c
        self.update()

    def is_checked(self):
        return self._checked

    def _animate_to(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event):
        self._hovered = True
        if not self._pressed:
            self._animate_to(0.8)
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self._pressed = False
        self._animate_to(1.0)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self._hovered = True
            self._animate_to(0.7)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = False
            if self._hovered:
                self._animate_to(0.8)
                self.clicked.emit()
            else:
                self._animate_to(1.0)
            event.accept()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())

        if self._checked:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 206, 209, 38))
            p.drawRoundedRect(r, 12, 12)

        p.save()
        c = r.center()
        p.translate(c)
        p.scale(self._scale, self._scale)
        p.translate(-c)

        color = QColor(0, 206, 209)
        if self._hovered:
            color = QColor(64, 225, 228)
        p.setPen(color)
        font = p.font()
        font.setPixelSize(26)
        font.setBold(True)
        p.setFont(font)
        fm = p.fontMetrics()
        br = fm.boundingRect(self._text)
        x = (r.width() - br.width()) / 2 - br.x()
        y = (r.height() - br.height()) / 2 - br.y()
        p.drawText(int(x), int(y), self._text)
        p.restore()
        p.end()


class ControlButton(QWidget):
    """Playback control button with SVG icon and hover/press scale animation."""

    clicked = Signal()

    def __init__(self, svg_file: str, size=40, icon_size=18, parent=None):
        super().__init__(parent)
        self._svg_file = svg_file
        self._hovered = False
        self._pressed = False
        self._scale = 1.0
        self._sz = size
        self._icon_size = icon_size
        self.setFixedSize(size, size)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setAttribute(Qt.WA_Hover)
        self._anim = QPropertyAnimation(self, b"ctrl_scale", self)
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.OutQuad)
        self._renderer_cache = {}

    def _get_scale(self):
        return self._scale

    def _set_scale(self, v):
        self._scale = v
        self.update()

    ctrl_scale = Property(float, _get_scale, _set_scale)

    def _animate_to(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event):
        self._hovered = True
        if not self._pressed:
            self._animate_to(0.8)
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self._pressed = False
        self._animate_to(1.0)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self._animate_to(0.7)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = False
            if self._hovered:
                self._animate_to(0.8)
                self.clicked.emit()
            else:
                self._animate_to(1.0)

    def set_icon(self, svg_file):
        self._svg_file = svg_file
        self._renderer_cache.clear()
        self.update()

    def _get_renderer(self, color):
        key = color.name()
        if key not in self._renderer_cache:
            self._renderer_cache[key] = _create_colored_renderer(
                self._svg_file, color
            )
        return self._renderer_cache[key]

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        c = r.center()
        p.save()
        p.translate(c)
        p.scale(self._scale, self._scale)
        p.translate(-c)
        color = QColor(240, 240, 245) if self._hovered else QColor(200, 200, 210)
        renderer = self._get_renderer(color)
        if renderer:
            icon_rect = QRectF(0, 0, self._icon_size, self._icon_size)
            icon_rect.moveCenter(r.center())
            renderer.render(p, icon_rect)
        p.restore()
        p.end()


class FuncButton(QWidget):
    """Small function icon button (heart, shuffle, etc.) with hover/press scale."""

    clicked = Signal()

    def __init__(self, svg_file: str, size=28, icon_size=14, parent=None):
        super().__init__(parent)
        self._svg_file = svg_file
        self._hovered = False
        self._pressed = False
        self._scale = 1.0
        self._icon_size = icon_size
        self.setFixedSize(size, size)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setAttribute(Qt.WA_Hover)
        self._anim = QPropertyAnimation(self, b"func_scale", self)
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.OutQuad)
        self._renderer_cache = {}

    def _get_scale(self):
        return self._scale

    def _set_scale(self, v):
        self._scale = v
        self.update()

    func_scale = Property(float, _get_scale, _set_scale)

    def _animate_to(self, target):
        self._anim.stop()
        self._anim.setStartValue(self._scale)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event):
        self._hovered = True
        if not self._pressed:
            self._animate_to(0.8)
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self._pressed = False
        self._animate_to(1.0)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = True
            self._animate_to(0.7)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._pressed = False
            if self._hovered:
                self._animate_to(0.8)
                self.clicked.emit()
            else:
                self._animate_to(1.0)

    def set_icon(self, svg_file):
        self._svg_file = svg_file
        self._renderer_cache.clear()
        self.update()

    def _get_renderer(self, color):
        key = color.name()
        if key not in self._renderer_cache:
            self._renderer_cache[key] = _create_colored_renderer(
                self._svg_file, color
            )
        return self._renderer_cache[key]

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        c = r.center()
        p.save()
        p.translate(c)
        p.scale(self._scale, self._scale)
        p.translate(-c)
        color = QColor(200, 200, 210) if self._hovered else QColor(136, 136, 170)
        renderer = self._get_renderer(color)
        if renderer:
            icon_rect = QRectF(0, 0, self._icon_size, self._icon_size)
            icon_rect.moveCenter(r.center())
            renderer.render(p, icon_rect)
        p.restore()
        p.end()


class WinButton(QWidget):
    """Tiny window-control button (minimize / close)."""

    clicked = Signal()

    def __init__(self, text, hover_bg=QColor(255, 255, 255, 20), parent=None):
        super().__init__(parent)
        self._text = text
        self._hover_bg = hover_bg
        self._hovered = False
        self.setFixedSize(28, 28)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setAttribute(Qt.WA_Hover)

    def enterEvent(self, e):
        self._hovered = True
        self.update()

    def leaveEvent(self, e):
        self._hovered = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if self._hovered:
            p.setPen(Qt.NoPen)
            p.setBrush(self._hover_bg)
            p.drawRoundedRect(r, 7, 7)
        p.setPen(QColor(180, 180, 190) if not self._hovered else QColor(240, 240, 245))
        font = p.font()
        font.setPixelSize(13)
        p.setFont(font)
        p.drawText(r, Qt.AlignCenter, self._text)
        p.end()


class SlidingStack(QWidget):
    """Pages stacked vertically; animated slide on switch."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pages = []
        self._current = 0
        self._container = QWidget(self)
        self._anim = QPropertyAnimation(self._container, b"pos", self)
        self._anim.setDuration(380)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def add_page(self, page):
        page.setParent(self._container)
        self._pages.append(page)
        self._relayout()

    def slide_to(self, index):
        if index == self._current or index < 0 or index >= len(self._pages):
            return
        self._current = index
        h = self.height()
        self._anim.stop()
        self._anim.setStartValue(self._container.pos())
        self._anim.setEndValue(QPoint(0, -index * h))
        self._anim.start()

    def current_index(self):
        return self._current

    def _relayout(self):
        w, h = self.width(), self.height()
        for i, page in enumerate(self._pages):
            page.setGeometry(0, i * h, w, h)

    def resizeEvent(self, event):
        self._relayout()


class MusicUIViewMixin:
    """UI builder mixin. Expects self._icon_dir and logic handlers to exist."""

    def _icon(self, relative):
        return icon_path(self._icon_dir, relative)

    def set_wallpaper_image(self, path):
        if hasattr(self, "wallpaper_panel"):
            self.wallpaper_panel.set_image(path)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        outer = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 40))
        p.drawRoundedRect(outer, self._OUTER_R, self._OUTER_R)
        p.end()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), self._OUTER_R, self._OUTER_R)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))
        if hasattr(self, "_grip"):
            self._grip.move(self.width() - 16, self.height() - 16)

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(self._PAD, self._PAD, self._PAD, self._PAD)
        root.setSpacing(self._GAP)

        self._sidebar = RoundedPanel(self._PANEL_R, QColor(10, 10, 15))
        self._sidebar.setFixedWidth(self._SIDEBAR_W)
        root.addWidget(self._sidebar)
        self._build_sidebar()

        self._content_panel = RoundedPanel(self._PANEL_R, QColor(10, 10, 15))
        root.addWidget(self._content_panel, 1)
        self._build_content()

        self._grip = QSizeGrip(self)
        self._grip.setFixedSize(14, 14)

    def _build_sidebar(self):
        sb = QVBoxLayout(self._sidebar)
        sb.setContentsMargins(6, 12, 6, 10)
        sb.setSpacing(6)

        logo_btn = LogoButton("♪", parent=self._sidebar)
        logo_btn.setToolTip("介绍")
        logo_btn.clicked.connect(lambda: self._on_nav(idx=0))
        sb.addWidget(logo_btn, 0, Qt.AlignCenter)

        sb.addSpacing(8)

        nav_items = [
            (self._icon("play-solid.svg"), "播放", 20),
            (self._icon("list-ul-solid.svg"), "乐谱", 18),
            (self._icon("file-lines-solid.svg"), "文件", 18),
            (self._icon("gear-solid.svg"), "设置", 18),
        ]
        self._nav_btns = []
        self._nav_btns.append(logo_btn)
        for i, (svg, tp, isz) in enumerate(nav_items, start=1):
            btn = NavButton(svg, icon_size=isz, parent=self._sidebar)
            btn.setToolTip(tp)
            btn.clicked.connect(lambda _idx=i: self._on_nav(idx=_idx))
            self._nav_btns.append(btn)
            sb.addWidget(btn, 0, Qt.AlignCenter)
        sb.addStretch()

        min_btn = WinButton("─", QColor(255, 255, 255, 20), self._sidebar)
        min_btn.setToolTip("最小化")
        min_btn.clicked.connect(self.showMinimized)
        sb.addWidget(min_btn, 0, Qt.AlignCenter)

        close_btn = WinButton("✕", QColor(255, 71, 87, 160), self._sidebar)
        close_btn.setToolTip("关闭")
        close_btn.clicked.connect(self.close)
        sb.addWidget(close_btn, 0, Qt.AlignCenter)

        self._nav_btns[0].set_checked(True)

    def _on_nav(self, idx):
        for i, b in enumerate(self._nav_btns):
            b.set_checked(i == idx)
        if hasattr(self, "on_nav_changed"):
            self.on_nav_changed(idx)
        self._stack.slide_to(idx)

    def _build_content(self):
        lay = QVBoxLayout(self._content_panel)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self._stack = SlidingStack(self._content_panel)
        lay.addWidget(self._stack)

        self.intro_page = QWidget()
        self.player_page = QWidget()
        self.library_page = QWidget()
        self.file_page = QWidget()
        self.settings_page = QWidget()
        self._stack.add_page(self.intro_page)
        self._stack.add_page(self.player_page)
        self._stack.add_page(self.library_page)
        self._stack.add_page(self.file_page)
        self._stack.add_page(self.settings_page)

        self._build_intro_page()
        self._build_player_page()
        self._build_library_page()
        self._build_file_page()
        self._build_settings_page()

    def _build_intro_page(self):
        layout = QVBoxLayout(self.intro_page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.wallpaper_panel = WallpaperPanel(self._PANEL_R, QColor(10, 10, 15))
        layout.addWidget(self.wallpaper_panel)

        overlay = QVBoxLayout(self.wallpaper_panel)
        overlay.setContentsMargins(20, 16, 20, 16)
        overlay.setSpacing(0)

        top_row = QHBoxLayout()
        top_row.setSpacing(0)
        title_card = RoundedPanel(12, QColor(12, 12, 20, 200), self.wallpaper_panel)
        title_card.setFixedHeight(46)
        title_layout = QHBoxLayout(title_card)
        title_layout.setContentsMargins(16, 8, 16, 8)
        title = QLabel("Sky AutoMusic")
        title.setStyleSheet("color: white; font-size: 16pt; font-weight: 700;")
        title_layout.addWidget(title)
        top_row.addWidget(title_card, 0, Qt.AlignLeft)
        top_row.addStretch()
        overlay.addLayout(top_row)

        overlay.addStretch()

        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(0)
        bottom_row.addStretch()

        link_card = RoundedPanel(12, QColor(12, 12, 20, 200), self.wallpaper_panel)
        link_layout = QVBoxLayout(link_card)
        link_layout.setContentsMargins(14, 10, 14, 10)
        link_layout.setSpacing(8)

        def _link_row(label_text):
            row = QHBoxLayout()
            row.setSpacing(8)
            lb = QLabel(label_text)
            lb.setStyleSheet("color: #8888AA; font-size: 10pt;")
            text = QLabel("未设置")
            text.setStyleSheet("color: #E0E0E8; font-size: 10pt;")
            text.setMinimumWidth(160)
            copy_btn = QToolButton()
            copy_btn.setText("复制")
            copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
            copy_btn.setStyleSheet(
                "QToolButton { background: #10101E; color: #8888AA; border: 1px solid rgba(255,255,255,0.06);"
                "border-radius: 8px; padding: 2px 8px; }"
                "QToolButton:hover { border-color: rgba(255,255,255,0.12); color: #E0E0E8; }"
            )
            row.addWidget(lb)
            row.addWidget(text, 1)
            row.addWidget(copy_btn)
            return row, text, copy_btn

        row1, self.github_label, self.copy_github_btn = _link_row("GitHub")
        self.copy_github_btn.clicked.connect(self.copy_github_link)
        link_layout.addLayout(row1)

        row2, self.group_label, self.copy_group_btn = _link_row("交流群")
        self.copy_group_btn.clicked.connect(self.copy_group_link)
        link_layout.addLayout(row2)

        bottom_row.addWidget(link_card, 0, Qt.AlignRight)
        overlay.addLayout(bottom_row)

    def _build_player_page(self):
        outer = QHBoxLayout(self.player_page)
        outer.setContentsMargins(24, 20, 0, 18)
        outer.setSpacing(10)

        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(0)
        outer.addLayout(left, 1)

        self.info_title = QLabel("")
        self.info_title.setStyleSheet("color: white; font-size: 18pt; font-weight: 600;")
        self.info_title.setWordWrap(True)
        left.addWidget(self.info_title)
        left.addSpacing(2)
        self.info_artist = QLabel("")
        self.info_artist.setStyleSheet("color: #8888AA; font-size: 13pt;")
        self.info_artist.setWordWrap(True)
        left.addWidget(self.info_artist)
        left.addSpacing(4)
        self.info_trans = QLabel("")
        self.info_trans.setStyleSheet("color: #555566; font-size: 11pt;")
        left.addWidget(self.info_trans)

        left.addStretch(1)

        func_row = QHBoxLayout()
        func_row.setContentsMargins(0, 0, 0, 0)
        func_row.setSpacing(0)

        self.heart_btn = FuncButton(self._icon("player/heart-regular.svg"), size=36, icon_size=18)
        self.heart_btn.setToolTip("收藏")
        self.heart_btn.clicked.connect(self.toggle_current_favorite)
        func_row.addWidget(self.heart_btn)
        func_row.addSpacing(12)

        self.shuffle_btn = FuncButton(self._icon("player/shuffle-solid.svg"), size=36, icon_size=18)
        self.shuffle_btn.setToolTip("随机播放")
        self.shuffle_btn.clicked.connect(self.play_random_next)
        func_row.addWidget(self.shuffle_btn)
        func_row.addSpacing(12)

        self.list_btn = FuncButton(self._icon("list-ul-solid.svg"), size=36, icon_size=18)
        self.list_btn.setToolTip("歌曲列表")
        self.list_btn.clicked.connect(lambda: self._on_nav(idx=2))
        func_row.addWidget(self.list_btn)

        left.addLayout(func_row)
        left.addSpacing(10)

        self.progress_bar = QSlider(Qt.Horizontal)
        self.progress_bar.setRange(0, 1000)
        self.progress_bar.setValue(0)
        self.progress_bar.setTracking(True)
        self._user_dragging_progress = False
        self.progress_bar.sliderPressed.connect(self._on_progress_pressed)
        self.progress_bar.sliderReleased.connect(self._on_progress_released)
        self.progress_bar.sliderMoved.connect(self._on_progress_moved)
        left.addWidget(self.progress_bar)
        left.addSpacing(4)

        time_row = QHBoxLayout()
        time_row.setContentsMargins(0, 0, 0, 0)
        self.elapsed_label = QLabel("0:00")
        self.elapsed_label.setStyleSheet("color: gray; font-size: 12pt;")
        self.total_label = QLabel("0:00")
        self.total_label.setStyleSheet("color: gray; font-size: 12pt;")
        time_row.addWidget(self.elapsed_label)
        time_row.addStretch()
        time_row.addWidget(self.total_label)
        left.addLayout(time_row)
        left.addSpacing(14)

        ctrl_row = QHBoxLayout()
        ctrl_row.setContentsMargins(0, 0, 0, 0)
        ctrl_row.setSpacing(0)

        self.prev_btn = ControlButton(self._icon("player/backward-step-solid.svg"), size=32, icon_size=14)
        self.prev_btn.setToolTip("上一首")
        self.prev_btn.clicked.connect(self.play_prev)

        self.play_btn = ControlButton(self._icon("play-solid.svg"), size=56, icon_size=28)
        self.play_btn.setToolTip("开始演奏")
        self.play_btn.clicked.connect(self.toggle_play)

        self.next_btn = ControlButton(self._icon("player/forward-step-solid.svg"), size=32, icon_size=14)
        self.next_btn.setToolTip("下一首")
        self.next_btn.clicked.connect(self.play_next)

        ctrl_row.addStretch()
        ctrl_row.addWidget(self.prev_btn)
        ctrl_row.addSpacing(32)
        ctrl_row.addWidget(self.play_btn)
        ctrl_row.addSpacing(32)
        ctrl_row.addWidget(self.next_btn)
        ctrl_row.addStretch()
        left.addLayout(ctrl_row)
        left.addSpacing(8)

        self.status_label = QLabel("请选择乐谱并点击开始演奏")
        self.status_label.setStyleSheet("color: #555566; font-size: 11pt;")
        self.status_label.setAlignment(Qt.AlignCenter)
        left.addWidget(self.status_label)

        right_panel = QWidget(self.player_page)
        right_panel.setFixedWidth(170)
        outer.addWidget(right_panel)

        bpm_box = RoundedPanel(16, QColor(16, 16, 28), right_panel)
        bpm_box.setFixedWidth(70)
        bpm_box_layout = QVBoxLayout(right_panel)
        bpm_box_layout.setContentsMargins(0, 0, 20, 0)
        bpm_box_layout.addStretch()
        bpm_box_layout.addWidget(bpm_box, 0, Qt.AlignRight)
        bpm_box_layout.addStretch()

        bpm_col = QVBoxLayout(bpm_box)
        bpm_col.setContentsMargins(14, 10, 14, 10)
        bpm_col.setSpacing(6)

        bpm_icon = QLabel("♩")
        bpm_icon.setAlignment(Qt.AlignCenter)
        bpm_icon.setStyleSheet("color: #00CED1; font-size: 14pt;")
        bpm_col.addWidget(bpm_icon)

        bpm_lbl = QLabel("BPM")
        bpm_lbl.setAlignment(Qt.AlignCenter)
        bpm_lbl.setStyleSheet("color: #555566; font-size: 8pt; letter-spacing: 1px;")
        bpm_col.addWidget(bpm_lbl)
        bpm_col.addSpacing(2)

        self.bpm_slider = QSlider(Qt.Vertical)
        self.bpm_slider.setRange(40, 600)
        self.bpm_slider.setValue(120)
        self.bpm_slider.setFixedWidth(36)
        self.bpm_slider.setStyleSheet(
            "QSlider::groove:vertical {"
            "  background: rgba(255,255,255,0.04); border-radius: 4px;"
            "  width: 8px;"
            "}"
            "QSlider::handle:vertical {"
            "  background: #00CED1; border-radius: 5px;"
            "  height: 10px; margin: 0 -4px;"
            "}"
            "QSlider::sub-page:vertical { background: rgba(255,255,255,0.06); border-radius: 4px; }"
            "QSlider::add-page:vertical { background: qlineargradient("
            "  x1:0, y1:0, x2:0, y2:1,"
            "  stop:0 #00CED1, stop:1 rgba(0,206,209,0.25)); border-radius: 4px; }"
        )
        self.bpm_slider.valueChanged.connect(self.on_bpm_slider)
        bpm_col.addWidget(self.bpm_slider, 1, Qt.AlignHCenter)
        bpm_col.addSpacing(4)

        self.bpm_val_label = QLabel("120")
        self.bpm_val_label.setAlignment(Qt.AlignCenter)
        self.bpm_val_label.setStyleSheet(
            "color: #E0E0E8; font-size: 13pt; font-weight: 600;"
        )
        bpm_col.addWidget(self.bpm_val_label)

        self.bpm_entry = QLineEdit("120")
        self.bpm_entry.setFixedWidth(44)
        self.bpm_entry.setAlignment(Qt.AlignCenter)
        self.bpm_entry.setValidator(QIntValidator(40, 600))
        self.bpm_entry.editingFinished.connect(self.on_bpm_entry)
        self.bpm_entry.setStyleSheet(
            "background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.06);"
            "border-radius: 6px; padding: 2px 4px; color: #8888AA; font-size: 9pt;"
        )
        self.bpm_entry.setToolTip("输入精确 BPM")
        bpm_col.addWidget(self.bpm_entry, 0, Qt.AlignHCenter)
        bpm_col.addSpacing(4)

        reset_btn = QPushButton("↺")
        reset_btn.setFixedSize(28, 28)
        reset_btn.setStyleSheet(
            "QPushButton { background: rgba(255,255,255,0.04); color: #555566;"
            "border: 1px solid rgba(255,255,255,0.06); border-radius: 8px; font-size: 14pt; }"
            "QPushButton:hover { border-color: #00CED1; color: #00CED1; }"
        )
        reset_btn.setCursor(QCursor(Qt.PointingHandCursor))
        reset_btn.setToolTip("重置为默认 BPM")
        reset_btn.clicked.connect(self.on_bpm_reset)
        bpm_col.addWidget(reset_btn, 0, Qt.AlignHCenter)

    def _build_library_page(self):
        layout = QVBoxLayout(self.library_page)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.tab_group = QButtonGroup(self)
        self.tab_all = QToolButton()
        self.tab_all.setText("全部乐谱")
        self.tab_all.setCheckable(True)
        self.tab_all.setChecked(True)
        self.tab_all.setCursor(QCursor(Qt.PointingHandCursor))
        self.tab_all.setStyleSheet(
            "QToolButton { background: #10101E; color: #8888AA; border: 1px solid rgba(255,255,255,0.06);"
            "border-radius: 8px; padding: 5px 10px; font-weight: 600; font-size: 11pt; }"
            "QToolButton:hover { border-color: rgba(255,255,255,0.12); color: #E0E0E8; }"
            "QToolButton:checked { background: rgba(0,206,209,0.13); color: #00CED1;"
            "border-color: rgba(0,206,209,0.3); }"
        )
        self.tab_fav = QToolButton()
        self.tab_fav.setText("收藏乐谱")
        self.tab_fav.setCheckable(True)
        self.tab_fav.setCursor(QCursor(Qt.PointingHandCursor))
        self.tab_fav.setStyleSheet(self.tab_all.styleSheet())
        self.tab_group.addButton(self.tab_all, 0)
        self.tab_group.addButton(self.tab_fav, 1)
        self.tab_group.buttonToggled.connect(self.on_music_tab_changed)
        top.addWidget(self.tab_all)
        top.addWidget(self.tab_fav)
        top.addStretch()

        self.search_entry = QLineEdit()
        self.search_entry.setPlaceholderText("搜索乐谱…")
        self.search_entry.setFixedWidth(240)
        self.search_entry.textChanged.connect(self.on_search)
        icon_pm = _render_svg_icon(
            self._icon("list/magnifying-glass-solid.svg"),
            QColor(136, 136, 170),
            16,
        )
        if icon_pm:
            search_action = QAction(self.search_entry)
            search_action.setIcon(QIcon(icon_pm))
            self.search_entry.addAction(search_action, QLineEdit.LeadingPosition)
        top.addWidget(self.search_entry)
        layout.addLayout(top)

        self.music_list = QListWidget()
        self.music_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.music_list.setStyleSheet(
            "QListWidget {"
            "  background: #10101E;"
            "  border: 1px solid rgba(255,255,255,0.06);"
            "  border-radius: 8px;"
            "  padding: 4px;"
            "  outline: none;"
            "  font-size: 11pt;"
            "}"
            "QListWidget::item {"
            "  padding: 5px 8px;"
            "  border-radius: 6px;"
            "  color: #E0E0E8;"
            "}"
            "QListWidget::item:hover {"
            "  background: rgba(255,255,255,0.04);"
            "}"
            "QListWidget::item:selected {"
            "  background: rgba(0,206,209,0.13);"
            "  color: #00CED1;"
            "}"
            "QScrollBar:vertical {"
            "  width: 10px;"
            "  background: transparent;"
            "  margin: 6px 4px 6px 0;"
            "}"
            "QScrollBar::handle:vertical {"
            "  background: rgba(255,255,255,0.18);"
            "  border-radius: 5px;"
            "  min-height: 30px;"
            "}"
            "QScrollBar::handle:vertical:hover {"
            "  background: rgba(0,206,209,0.55);"
            "}"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {"
            "  height: 0px;"
            "}"
            "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {"
            "  background: transparent;"
            "}"
        )
        self.music_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.music_list.customContextMenuRequested.connect(self.on_music_list_context_menu)
        self.music_list.itemSelectionChanged.connect(self.on_list_selection)
        self.music_list.itemDoubleClicked.connect(self._on_lib_double_click)
        layout.addWidget(self.music_list, 1)

        self.lib_status = QLabel("")
        self.lib_status.setStyleSheet("color: #555566; font-size: 10pt;")
        layout.addWidget(self.lib_status)

    def _build_file_page(self):
        layout = QVBoxLayout(self.file_page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        t1 = QLabel("🖼  壁纸")
        t1.setStyleSheet("color: #00CED1; font-size: 13pt; font-weight: 600;")
        layout.addWidget(t1)

        wp_row = QHBoxLayout()
        wp_row.setSpacing(8)

        self.wallpaper_combo = QComboBox()
        self.wallpaper_combo.setFixedWidth(240)
        self.wallpaper_combo.setCursor(QCursor(Qt.PointingHandCursor))
        self.wallpaper_combo.setStyleSheet(
            "QComboBox { background: #10101E; color: #E0E0E8; border: 1px solid rgba(255,255,255,0.06);"
            "border-radius: 8px; padding: 4px 8px; font-size: 10pt; }"
            "QComboBox:hover { border-color: rgba(255,255,255,0.12); }"
        )
        self.wallpaper_combo.currentIndexChanged.connect(self.on_wallpaper_selected)
        wp_row.addWidget(self.wallpaper_combo)

        refresh_btn = QToolButton()
        refresh_btn.setText("刷新")
        refresh_btn.setCursor(QCursor(Qt.PointingHandCursor))
        refresh_btn.setStyleSheet(
            "QToolButton { background: #10101E; color: #8888AA; border: 1px solid rgba(255,255,255,0.06);"
            "border-radius: 8px; padding: 4px 10px; }"
            "QToolButton:hover { border-color: rgba(255,255,255,0.12); color: #E0E0E8; }"
        )
        refresh_btn.clicked.connect(self.on_wallpaper_refresh)
        wp_row.addWidget(refresh_btn)

        clear_btn = QToolButton()
        clear_btn.setText("清除")
        clear_btn.setCursor(QCursor(Qt.PointingHandCursor))
        clear_btn.setStyleSheet(refresh_btn.styleSheet())
        clear_btn.clicked.connect(self.on_wallpaper_clear)
        wp_row.addWidget(clear_btn)

        wp_row.addStretch()
        layout.addLayout(wp_row)

        wp_hint = QLabel("将图片放入 wallpaper 文件夹后点击刷新")
        wp_hint.setStyleSheet("color: #555566; font-size: 9pt;")
        layout.addWidget(wp_hint)
        layout.addStretch()

    def _build_settings_page(self):
        layout = QVBoxLayout(self.settings_page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        t2 = QLabel("⌨  快捷键")
        t2.setStyleSheet("color: #00CED1; font-size: 13pt; font-weight: 600;")
        layout.addWidget(t2)

        key_grid = QGridLayout()
        key_grid.setContentsMargins(0, 0, 0, 0)
        key_grid.setHorizontalSpacing(12)
        key_grid.setVerticalSpacing(4)

        labels = [
            ("开始 / 停止:", self.hotkeys["toggle"]),
            ("显示脚本:", self.hotkeys["focus"]),
        ]
        for i, (label, key) in enumerate(labels):
            lb = QLabel(label)
            lb.setStyleSheet("color: #8888AA; font-size: 11pt;")
            key_grid.addWidget(lb, i, 0, Qt.AlignRight)
            val = QLabel(key)
            val.setStyleSheet("color: #E0E0E8; font-size: 12pt; font-weight: 600;")
            key_grid.addWidget(val, i, 1, Qt.AlignLeft)

        layout.addLayout(key_grid)
        layout.addStretch()
