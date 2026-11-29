"""
Design system - QSS template.

Nguyên tắc thiết kế:
- Một màu nhấn duy nhất (accent), phần còn lại là thang xám trung tính; không gradient, không bóng đổ, không emoji.
- Lưới 4px. Bo góc 6px cho điều khiển, 8px cho khối. Chiều cao điều khiển 32px.
- Phân cấp bằng độ sáng nền + viền 1px, không dùng viền màu.
- Chữ: Segoe UI Variable / Segoe UI. Tiêu đề 20px semibold, thân 13px, phụ 12px.

Cú pháp: ký hiệu @ten_token@ được thay bằng giá trị token (ThemeManager.get_tokens()).
Chọn theo class dùng [class~="..."] để hỗ trợ nhiều class trên một widget.
"""

import re

QSS_TEMPLATE = r"""
/* ---------- Nền & chữ mặc định ---------- */
* {
    font-family: "Segoe UI Variable Text", "Segoe UI", sans-serif;
    font-size: @font_base@;
    outline: none;
}
QWidget { background: transparent; color: @text_main@; }
QMainWindow, QDialog { background: @bg_app@; }
QDialog QWidget#qt_scrollarea_viewport { background: transparent; }
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QLabel, QCheckBox, QRadioButton { background: transparent; }
QToolTip {
    background: @bg_card@; color: @text_main@;
    border: 1px solid @border@; padding: 4px 8px;
}
QStackedWidget#Workspace { background: @bg_app@; }

/* ---------- Typography ---------- */
QLabel[class~="heading"]    { font-size: 20px; font-weight: 600; color: @text_main@; }
QLabel[class~="subheading"] { font-size: @font_subheading@; color: @text_muted@; }
QLabel[class~="section"]    { font-size: @font_small@; font-weight: 600; color: @text_muted@; letter-spacing: 0.6px; }
QLabel[class~="label-muted"]   { color: @text_muted@; }
QLabel[class~="label-accent"]  { color: @accent_light@; }
QLabel[class~="label-success"] { color: @success_text@; }
QLabel[class~="label-warning"] { color: @warning_text@; }
QLabel[class~="label-danger"]  { color: @danger_text@; }
QLabel[class~="code-view"] {
    font-family: "Cascadia Mono", Consolas, monospace; font-size: @font_code@;
    color: @log_text@; background: @log_bg@; border: 1px solid @border_subtle@;
    border-radius: 6px; padding: 8px 10px;
}

/* ---------- Khối nội dung ---------- */
QFrame[class~="card"] {
    background: @bg_card@; border: 1px solid @border_subtle@; border-radius: 8px;
}
QFrame[class~="card"] QLabel, QFrame[class~="card"] QCheckBox, QFrame[class~="card"] QRadioButton { border: none; }
QFrame[class~="card-nested"] {
    background: @bg_input@; border: 1px solid @border_subtle@; border-radius: 6px;
}
QFrame[class~="card-nested"] QLabel { border: none; }
QFrame[class~="separator"] { background: @border_subtle@; border: none; max-height: 1px; min-height: 1px; }

/* ---------- Nút ---------- */
QPushButton {
    background: @bg_card@; color: @text_main@;
    border: 1px solid @border@; border-radius: 6px;
    padding: 0 14px; min-height: 30px;
}
QPushButton:hover { background: @bg_hover@; border-color: @border_strong@; }
QPushButton:pressed { background: @border_subtle@; }
QPushButton:disabled { color: @text_dim@; background: transparent; border-color: @border_subtle@; }
QPushButton:focus { border-color: @accent@; }

QPushButton[class~="btn-primary"] {
    background: @accent@; color: @accent_text@; border: 1px solid @accent@; font-weight: 600;
}
QPushButton[class~="btn-primary"]:hover { background: @accent_hover@; border-color: @accent_hover@; }
QPushButton[class~="btn-primary"]:pressed { background: @accent_active@; border-color: @accent_active@; }
QPushButton[class~="btn-primary"]:disabled { background: @bg_hover@; color: @text_dim@; border-color: @bg_hover@; }

QPushButton[class~="btn-secondary"] { background: @bg_card@; }
QPushButton[class~="btn-ghost"] { background: transparent; border-color: transparent; color: @text_muted@; }
QPushButton[class~="btn-ghost"]:hover { background: @bg_hover@; color: @text_main@; }
QPushButton[class~="btn-danger"] { background: transparent; color: @danger_text@; border-color: @danger_bg@; }
QPushButton[class~="btn-danger"]:hover { background: @danger_bg@; border-color: @danger@; }

/* nút biểu tượng vuông trong hàng đợi */
QPushButton[class~="btn-icon"] {
    background: transparent; border: 1px solid transparent; padding: 0; min-height: 28px; min-width: 28px;
}
QPushButton[class~="btn-icon"]:hover { background: @bg_hover@; border-color: @border@; }
QPushButton[class~="btn-icon"]:disabled { background: transparent; border-color: transparent; }

/* ---------- Sidebar ---------- */
#Sidebar { background: @bg_surface@; border-right: 1px solid @border_subtle@; }
#SidebarTitle { font-size: 15px; font-weight: 700; color: @text_main@; letter-spacing: 0.2px; }
#SidebarSubtitle { font-size: @font_small@; color: @text_dim@; }
#SidebarToggle {
    background: transparent; border: none; padding: 0; min-height: 28px; min-width: 28px; border-radius: 6px;
}
#SidebarToggle:hover { background: @bg_hover@; }
QPushButton[class~="sidebar-btn"] {
    background: transparent; color: @text_muted@;
    border: none; border-left: 2px solid transparent; border-radius: 0 6px 6px 0;
    text-align: left; padding: 0 12px; min-height: 36px; font-weight: 500;
}
QPushButton[class~="sidebar-btn"]:hover { background: @bg_hover@; color: @text_main@; }
QPushButton[class~="sidebar-btn"]:checked {
    background: @bg_hover@; color: @text_main@; border-left: 2px solid @accent@; font-weight: 600;
}
QFrame#SidebarGpu { background: transparent; border: 1px solid @border_subtle@; border-radius: 6px; }
QFrame#SidebarGpu QLabel { border: none; }

/* ---------- Ô nhập ---------- */
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background: @bg_input@; color: @text_main@;
    border: 1px solid @border@; border-radius: 6px;
    padding: 0 10px; min-height: 30px;
    selection-background-color: @accent@; selection-color: @accent_text@;
}
QTextEdit, QPlainTextEdit { padding: 6px 10px; }
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover { border-color: @border_strong@; }
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: @accent@;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { color: @text_dim@; background: transparent; }
QLineEdit[readOnly="true"] { background: transparent; }

QComboBox { padding-right: 28px; }
QComboBox::drop-down { border: none; width: 26px; subcontrol-origin: padding; subcontrol-position: center right; }
QComboBox::down-arrow { image: url(@icon_chevron@); width: 12px; height: 12px; }
QComboBox QAbstractItemView {
    background: @bg_card@; color: @text_main@; border: 1px solid @border@; border-radius: 6px;
    padding: 4px; outline: none; selection-background-color: @bg_hover@; selection-color: @text_main@;
}
QComboBox QAbstractItemView::item { min-height: 28px; padding: 0 8px; border-radius: 4px; }

QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    width: 16px; border: none; background: transparent;
}

/* ---------- Checkbox / Radio ---------- */
QCheckBox, QRadioButton { spacing: 8px; padding: 2px 0; }
QCheckBox::indicator, QRadioButton::indicator {
    width: 16px; height: 16px; background: @bg_input@; border: 1px solid @border_strong@;
}
QCheckBox::indicator { border-radius: 4px; }
QRadioButton::indicator { border-radius: 8px; }
QCheckBox::indicator:hover, QRadioButton::indicator:hover { border-color: @accent@; }
QCheckBox::indicator:checked { background: @accent@; border-color: @accent@; image: url(@icon_check@); }
QRadioButton::indicator:checked { background: @accent@; border-color: @accent@; image: url(@icon_radio@); }
QCheckBox:disabled, QRadioButton:disabled { color: @text_dim@; }

/* ---------- Tab (gạch chân) ---------- */
QTabWidget::pane { border: none; border-top: 1px solid @border_subtle@; top: -1px; background: transparent; }
QTabBar { background: transparent; qproperty-drawBase: 0; }
QTabBar::tab {
    background: transparent; color: @text_muted@;
    padding: 8px 14px; margin-right: 2px; border: none; border-bottom: 2px solid transparent;
}
QTabBar::tab:hover { color: @text_main@; }
QTabBar::tab:selected { color: @text_main@; border-bottom: 2px solid @accent@; font-weight: 600; }

/* ---------- Tiến độ & slider ---------- */
QProgressBar {
    background: @border_subtle@; border: none; border-radius: 3px;
    min-height: 6px; max-height: 6px; text-align: center; color: transparent;
}
QProgressBar::chunk { background: @accent@; border-radius: 3px; }
QProgressBar[state="done"]::chunk { background: @success@; }
QProgressBar[state="error"]::chunk { background: @danger@; }
QProgressBar[state="paused"]::chunk { background: @text_dim@; }

QSlider::groove:horizontal { height: 4px; background: @border@; border-radius: 2px; }
QSlider::sub-page:horizontal { background: @accent@; border-radius: 2px; }
QSlider::handle:horizontal {
    width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
    background: @text_main@; border: 2px solid @bg_app@;
}
QSlider::handle:horizontal:hover { background: @accent_light@; }

/* ---------- Scrollbar ---------- */
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: @scrollbar_handle@; border-radius: 3px; min-height: 28px; margin: 0 2px; }
QScrollBar::handle:vertical:hover { background: @scrollbar_handle_hover@; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: @scrollbar_handle@; border-radius: 3px; min-width: 28px; margin: 2px 0; }
QScrollBar::handle:horizontal:hover { background: @scrollbar_handle_hover@; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; border: none; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* ---------- Splitter ---------- */
QSplitter::handle { background: @border_subtle@; }
QSplitter::handle:vertical { height: 1px; }
QSplitter::handle:horizontal { width: 1px; }

/* ---------- Bảng ---------- */
QTableWidget, QTableView, QListWidget {
    background: @bg_input@; alternate-background-color: @table_alt@;
    border: 1px solid @border_subtle@; border-radius: 6px; gridline-color: @border_subtle@;
    selection-background-color: @bg_hover@; selection-color: @text_main@;
}
QTableWidget::item, QListWidget::item { padding: 4px 8px; border: none; }
QHeaderView::section {
    background: @bg_surface@; color: @text_muted@; border: none; border-bottom: 1px solid @border_subtle@;
    padding: 6px 8px; font-weight: 600; font-size: @font_small@;
}
QTableCornerButton::section { background: @bg_surface@; border: none; }

/* ---------- Menu ---------- */
QMenu { background: @bg_card@; border: 1px solid @border@; border-radius: 6px; padding: 4px; }
QMenu::item { padding: 6px 20px; border-radius: 4px; }
QMenu::item:selected { background: @bg_hover@; }
QMenu::separator { height: 1px; background: @border_subtle@; margin: 4px 8px; }

/* ---------- Panel dưới (hàng đợi / nhật ký) ---------- */
QTabWidget#BottomPanel { background: @bg_surface@; }
QTabWidget#BottomPanel::pane { border-top: 1px solid @border_subtle@; background: @bg_surface@; }
QTabWidget#BottomPanel QTabBar::tab { padding: 8px 14px; }
#BtnToggleBottom { background: transparent; border: none; min-height: 28px; min-width: 28px; padding: 0; }
#BtnToggleBottom:hover { background: @bg_hover@; }

#JobItemWidget { background: transparent; border: none; border-bottom: 1px solid @border_subtle@; }
#JobItemWidget:hover { background: @bg_input@; }

QLabel[class~="status-badge"] {
    border-radius: 3px; padding: 2px 8px; font-size: @font_small@; font-weight: 600;
    background: @bg_hover@; color: @text_muted@;
}
QLabel[class~="status-running"]   { background: @accent_bg@; color: @accent_light@; }
QLabel[class~="status-success"]   { background: @success_bg@; color: @success_text@; }
QLabel[class~="status-failed"]    { background: @danger_bg@; color: @danger_text@; }
QLabel[class~="status-paused"]    { background: @warning_bg@; color: @warning_text@; }

#LogConsole { background: @log_bg@; border: none; }
#LogDisplay {
    background: @log_bg@; color: @log_text@; border: none; border-radius: 0; padding: 8px 12px;
    font-family: "Cascadia Mono", Consolas, monospace; font-size: @font_code@;
}

/* ---------- Trạng thái trống / kéo thả ---------- */
#EmptyStateWidget { background: transparent; border: 1px dashed @border@; border-radius: 8px; }
#EmptyStateWidget:hover { border-color: @accent@; background: @accent_bg@; }
#EmptyStateTitle { font-size: 14px; font-weight: 600; color: @text_main@; border: none; }
#EmptyStateSubtitle { color: @text_muted@; border: none; }

/* ---------- Hộp thoại ---------- */
QMessageBox { background: @bg_app@; }
QMessageBox QLabel { color: @text_main@; }
QGroupBox { border: 1px solid @border_subtle@; border-radius: 8px; margin-top: 14px; padding: 12px; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; color: @text_muted@; font-weight: 600; }

/* ---------- Thanh cập nhật ứng dụng ---------- */
#UpdateBanner { background: @accent_bg@; border: none; border-bottom: 1px solid @border_subtle@; }
#UpdateBanner QLabel { color: @text_main@; }

/* ---------- Video / thanh tua ---------- */
QVideoWidget { background: #000000; }
"""


def render_qss(tokens: dict) -> str:
    """Thay @token@ bằng giá trị; ném KeyError rõ ràng nếu thiếu token."""
    def _sub(m):
        key = m.group(1)
        if key not in tokens:
            raise KeyError(f"QSS thiếu token: {key}")
        return str(tokens[key])
    return re.sub(r"@([a-z_]+)@", _sub, QSS_TEMPLATE)
