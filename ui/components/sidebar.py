"""
Sidebar - thanh điều hướng bên trái.
- Nút sinh động từ danh sách module; icon SVG đồng nhất, đổi màu theo theme
- Thu gọn 216px / 56px (chỉ icon), trạng thái lưu bằng QSettings
- Mục đang chọn: nền nhạt + vạch màu nhấn bên trái (không tô khối màu)
"""

from typing import List
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QButtonGroup, QFrame
)
from PySide6.QtCore import Qt, Signal, Property, QPropertyAnimation, QEasingCurve, QSettings, QSize
from modules.base_module import BaseModule
from core.gpu import GPUDetector
from ui.theme import ThemeManager


def _label(text: str) -> str:
    """Qt coi '&' là phím tắt và nuốt mất -> phải nhân đôi để hiển thị đúng."""
    return text.replace("&", "&&")


class Sidebar(QWidget):
    page_changed = Signal(int)
    open_settings = Signal()
    open_about = Signal()
    open_help = Signal()

    EXPANDED_WIDTH = 216
    COLLAPSED_WIDTH = 56

    def __init__(self, modules: List[BaseModule], parent=None):
        super().__init__(parent)
        self.modules = modules
        self.setObjectName("Sidebar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.settings = QSettings("MediaStudio", "MediaStudioPro")

        self.is_collapsed = self.settings.value("sidebar_collapsed", False, type=bool)
        self._auto_collapsed = False

        self.button_group = QButtonGroup(self)
        self.button_group.setExclusive(True)

        self._setup_ui()

        self.setFixedWidth(self.COLLAPSED_WIDTH if self.is_collapsed else self.EXPANDED_WIDTH)
        self._update_ui_state(self.is_collapsed)
        ThemeManager.get_instance().theme_changed.connect(lambda _: self._refresh_icons())

    # --- thuộc tính để animate độ rộng ---
    def _get_sidebar_width(self) -> int:
        return self.width()

    def _set_sidebar_width(self, w: int):
        self.setFixedWidth(w)

    sidebar_width = Property(int, _get_sidebar_width, _set_sidebar_width)

    def _nav_button(self, text: str, icon_name: str, tooltip: str) -> QPushButton:
        btn = QPushButton(_label(text))
        btn.setProperty("class", "sidebar-btn")
        btn.setProperty("icon_name", icon_name)
        btn.setProperty("full_text", text)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip(tooltip)
        btn.setIconSize(QSize(18, 18))
        return btn

    def _setup_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 14, 10, 12)
        self.main_layout.setSpacing(2)

        # Thương hiệu + nút thu gọn
        header_row = QHBoxLayout()
        header_row.setContentsMargins(16, 0, 0, 0)
        self.lbl_title = QLabel("MediaStudio")
        self.lbl_title.setObjectName("SidebarTitle")
        header_row.addWidget(self.lbl_title, 1)
        self.btn_toggle = QPushButton()
        self.btn_toggle.setObjectName("SidebarToggle")
        self.btn_toggle.setFixedSize(28, 28)
        self.btn_toggle.setIconSize(QSize(16, 16))
        self.btn_toggle.setCursor(Qt.PointingHandCursor)
        self.btn_toggle.setToolTip("Thu gọn / mở rộng thanh bên")
        self.btn_toggle.clicked.connect(self.toggle_collapse)
        header_row.addWidget(self.btn_toggle)
        self.main_layout.addLayout(header_row)
        self.main_layout.addSpacing(14)

        # Các module
        self.buttons: List[QPushButton] = []
        for index, mod in enumerate(self.modules):
            btn = self._nav_button(mod.display_name, mod.module_id, mod.display_name)
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, idx=index: self.page_changed.emit(idx))
            self.button_group.addButton(btn, index)
            self.buttons.append(btn)
            self.main_layout.addWidget(btn)
        if self.buttons:
            self.buttons[0].setChecked(True)

        self.main_layout.addStretch()

        # Hướng dẫn / Cài đặt / Giới thiệu
        self.btn_help = self._nav_button("Hướng dẫn", "help", "Hướng dẫn sử dụng")
        self.btn_help.clicked.connect(self.open_help.emit)
        self.btn_settings = self._nav_button("Cài đặt", "settings", "Cài đặt")
        self.btn_settings.clicked.connect(self.open_settings.emit)
        self.btn_about = self._nav_button("Giới thiệu", "info", "Giới thiệu")
        self.btn_about.clicked.connect(self.open_about.emit)
        for b in (self.btn_help, self.btn_settings, self.btn_about):
            self.main_layout.addWidget(b)

        # Thông tin bộ tăng tốc
        self.gpu_box = QFrame()
        self.gpu_box.setObjectName("SidebarGpu")
        gpu_layout = QVBoxLayout(self.gpu_box)
        gpu_layout.setContentsMargins(10, 8, 10, 8)
        gpu_layout.setSpacing(1)
        self.lbl_gpu_title = QLabel("Tăng tốc phần cứng")
        self.lbl_gpu_title.setProperty("class", "label-muted")
        self.lbl_gpu_title.setStyleSheet("font-size: 11px;")
        gpu_info = GPUDetector.detect_gpu()
        self.lbl_gpu_name = QLabel(gpu_info["acceleration_name"].split(" (")[0])
        self.lbl_gpu_name.setStyleSheet("font-weight: 600;")
        self.lbl_gpu_name.setWordWrap(True)
        gpu_layout.addWidget(self.lbl_gpu_title)
        gpu_layout.addWidget(self.lbl_gpu_name)
        gpu_wrap = QHBoxLayout()
        gpu_wrap.setContentsMargins(12, 8, 0, 0)
        gpu_wrap.addWidget(self.gpu_box)
        self.gpu_container = QWidget()
        self.gpu_container.setLayout(gpu_wrap)
        self.main_layout.addWidget(self.gpu_container)

        self._refresh_icons()

    def _all_nav(self):
        return self.buttons + [self.btn_help, self.btn_settings, self.btn_about]

    def _refresh_icons(self):
        tm = ThemeManager.get_instance()
        for b in self._all_nav():
            b.setIcon(tm.get_stateful_icon(b.property("icon_name")))
        self.btn_toggle.setIcon(tm.get_svg_icon("panel", size=16))

    def _update_ui_state(self, collapsed: bool):
        for b in self._all_nav():
            b.setText("" if collapsed else _label(b.property("full_text")))
            b.setStyleSheet("padding: 0; text-align: center;" if collapsed else "")
        self.lbl_title.setVisible(not collapsed)
        self.gpu_container.setVisible(not collapsed)
        self.main_layout.setContentsMargins(0, 14, 0 if collapsed else 10, 12)

    # --- thu gọn / mở rộng ---
    def _start_animation(self, target_w: int):
        if hasattr(self, "_anim") and self._anim.state() == QPropertyAnimation.Running:
            self._anim.stop()
        self._anim = QPropertyAnimation(self, b"sidebar_width")
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.setStartValue(self.width())
        self._anim.setEndValue(target_w)
        self._anim.start()

    def collapse(self, animate: bool = True, auto: bool = False):
        if self.is_collapsed:
            return
        self.is_collapsed = True
        self._auto_collapsed = auto
        if not auto:
            self.settings.setValue("sidebar_collapsed", True)
        self._update_ui_state(True)
        if animate:
            self._start_animation(self.COLLAPSED_WIDTH)
        else:
            self.setFixedWidth(self.COLLAPSED_WIDTH)

    def expand(self, animate: bool = True, manual: bool = False):
        if not self.is_collapsed:
            return
        self.is_collapsed = False
        self._auto_collapsed = False
        if manual:
            self.settings.setValue("sidebar_collapsed", False)
        self._update_ui_state(False)
        if animate:
            self._start_animation(self.EXPANDED_WIDTH)
        else:
            self.setFixedWidth(self.EXPANDED_WIDTH)

    def toggle_collapse(self):
        if self.is_collapsed:
            self.expand(animate=True, manual=True)
        else:
            self.collapse(animate=True, auto=False)

    def set_active_page(self, index: int):
        btn = self.button_group.button(index)
        if btn:
            btn.setChecked(True)
