"""
Dark-glass theme for SkyAutoMusic.
Inspired by github.com/fjasl/qt_player-re
""" 
from PySide6 import QtGui, QtWidgets
from PySide6.QtGui import QFont, QFontDatabase

# ═══════════════════  COLOUR PALETTE  ═══════════════════

THEME = {
    # Glass frame
    "glass":          "#1AFFFFFF",
    # Panel backgrounds
    "panel":          "#0A0A0F",
    "card":           "#14142A",
    "card_hover":     "#1C1C38",
    # Accent
    "accent":         "#00CED1",
    "accent_dark":    "#00A8AB",
    "accent_light":   "#4DD9DB",
    "accent_glow":    "rgba(0,206,209,0.13)",
    # Danger
    "danger":         "#FF4757",
    "danger_dark":    "#E63946",
    # Text
    "text":           "#E0E0E8",
    "text_sec":       "#8888AA",
    "text_dim":       "#555566",
    # Surfaces
    "input_bg":       "#10101E",
    "border":         "rgba(255,255,255,0.06)",
    "border_hover":   "rgba(255,255,255,0.12)",
    "track":          "rgba(255,255,255,0.08)",
    "scrollbar":      "rgba(255,255,255,0.10)",
}


def _pick_font_family() -> str:
    try:
        families = QFontDatabase.families()
    except Exception:
        return "Segoe UI"
    for name in (
        "Segoe UI Variable", "Segoe UI", "SF Pro Text",
        "Helvetica Neue", "Microsoft YaHei UI", "Arial",
    ):
        if name in families:
            return name
    return "Segoe UI"


def apply_qt_theme(app: QtWidgets.QApplication):
    T = THEME
    ff = _pick_font_family()
    app.setFont(QFont(ff, 10))

    qss = f"""
    /* ── base ── */
    QWidget {{
        background: transparent;
        color: {T['text']};
        font-family: "{ff}";
        border: none;
    }}

    /* ── line-edit ── */
    QLineEdit {{
        background: {T['input_bg']};
        border: 1px solid {T['border']};
        border-radius: 8px;
        padding: 6px 10px;
        color: {T['text']};
        font-size: 12pt;
        selection-background-color: {T['accent_dark']};
    }}
    QLineEdit:focus {{
        border-color: {T['accent']};
    }}

    /* ── list ── */
    QListWidget {{
        background: {T['input_bg']};
        border: 1px solid {T['border']};
        border-radius: 8px;
        padding: 4px;
        outline: none;
        font-size: 11pt;
    }}
    QListWidget::item {{
        padding: 5px 8px;
        border-radius: 6px;
        color: {T['text']};
    }}
    QListWidget::item:hover {{
        background: rgba(255,255,255,0.04);
    }}
    QListWidget::item:selected {{
        background: {T['accent_glow']};
        color: {T['accent']};
    }}

    /* ── scrollbar ── */
    QScrollBar:vertical {{
        width: 6px; background: transparent;
    }}
    QScrollBar::handle:vertical {{
        background: {T['scrollbar']};
        border-radius: 3px; min-height: 20px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: rgba(255,255,255,0.18);
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    /* ── slider ── */
    QSlider::groove:horizontal {{
        height: 4px;
        background: {T['track']};
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: {T['accent']};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        width: 14px; height: 14px;
        background: {T['accent']};
        border-radius: 7px;
        margin: -5px 0;
    }}
    QSlider::handle:horizontal:hover {{
        background: {T['accent_light']};
        width: 16px; height: 16px;
        border-radius: 8px;
        margin: -6px 0;
    }}

    /* ── checkbox ── */
    QCheckBox {{
        spacing: 8px;
        color: {T['text']};
        font-size: 12pt;
    }}
    QCheckBox::indicator {{
        width: 18px; height: 18px;
        border-radius: 5px;
        border: 2px solid {T['border_hover']};
        background: {T['input_bg']};
    }}
    QCheckBox::indicator:checked {{
        background: {T['accent']};
        border-color: {T['accent']};
    }}

    /* ── progress bar (fallback) ── */
    QProgressBar {{
        background: {T['track']};
        border: none; border-radius: 3px;
        max-height: 6px;
        text-align: center; color: transparent;
    }}
    QProgressBar::chunk {{
        background: white; border-radius: 3px;
    }}

    /* ── context menu ── */
    QMenu {{
        background: {T['card']};
        border: 1px solid {T['border_hover']};
        border-radius: 8px; padding: 4px;
    }}
    QMenu::item {{
        padding: 6px 18px;
        border-radius: 5px;
        color: {T['text']};
    }}
    QMenu::item:selected {{
        background: {T['accent_glow']};
        color: {T['accent']};
    }}

    /* ── message box ── */
    QMessageBox {{
        background: {T['panel']};
    }}
    QMessageBox QLabel {{
        color: {T['text']};
    }}

    /* ── tooltip ── */
    QToolTip {{
        background: {T['card']};
        color: {T['text']};
        border: 1px solid {T['border_hover']};
        border-radius: 6px;
        padding: 4px 8px;
    }}
 
    /* ── size grip ── */
    QSizeGrip {{
        background: transparent;
        width: 14px; height: 14px;
    }}
    """
    app.setStyleSheet(qss)
    return THEME
