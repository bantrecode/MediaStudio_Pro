"""
Thành phần giao diện dùng chung cho các trang module:
- make_page_header(): tiêu đề trang + một dòng mô tả
- attach_icon(): gắn icon SVG cho nút, tự đổi màu khi đổi theme
- section_label(): nhãn nhóm nhỏ (chữ hoa nhẹ, màu phụ)
"""

import weakref
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QAbstractButton
from PySide6.QtCore import QSize
from ui.theme import ThemeManager

_REGISTRY = []          # [(weakref(button), icon_name, role, size)]
_CONNECTED = False


def _color_for(role: str, tokens: dict) -> str:
    return {
        "primary": tokens["accent_text"],
        "danger": tokens["danger_text"],
        "muted": tokens["text_muted"],
    }.get(role, tokens["text_secondary"])


def _apply(btn: QAbstractButton, icon_name: str, role: str, size: int):
    tm = ThemeManager.get_instance()
    btn.setIcon(tm.get_svg_icon(icon_name, color=_color_for(role, tm.get_tokens()), size=size))
    btn.setIconSize(QSize(size, size))


def _refresh_all(_theme=None):
    alive = []
    for ref, name, role, size in _REGISTRY:
        b = ref()
        if b is not None:
            try:
                _apply(b, name, role, size)
                alive.append((ref, name, role, size))
            except RuntimeError:   # widget C++ đã bị hủy
                pass
    _REGISTRY[:] = alive


def attach_icon(btn: QAbstractButton, icon_name: str, role: str = "secondary", size: int = 16):
    """Gắn icon cho nút. role: 'secondary' | 'primary' (chữ trên nền màu nhấn) | 'danger' | 'muted'."""
    global _CONNECTED
    _apply(btn, icon_name, role, size)
    _REGISTRY.append((weakref.ref(btn), icon_name, role, size))
    if not _CONNECTED:
        ThemeManager.get_instance().theme_changed.connect(_refresh_all)
        _CONNECTED = True
    return btn


def make_page_header(title: str, subtitle: str = "") -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 6)
    lay.setSpacing(2)
    t = QLabel(title)
    t.setProperty("class", "heading")
    lay.addWidget(t)
    if subtitle:
        s = QLabel(subtitle)
        s.setProperty("class", "label-muted")
        s.setWordWrap(True)
        lay.addWidget(s)
    return w


def section_label(text: str) -> QLabel:
    lbl = QLabel(text.upper())
    lbl.setProperty("class", "section")
    return lbl
