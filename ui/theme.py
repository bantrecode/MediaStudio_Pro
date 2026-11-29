"""
Theme Manager - MediaStudio Pro
Quản lý giao diện Sáng / Tối / Theo hệ thống (Light, Dark, System),
bảng token màu sắc, sinh QSS động và quản lý SVG icon đổi màu theo theme.
Hỗ trợ WCAG AA contrast, cỡ chữ linh hoạt và màu nhấn (accent color).
"""

import os
import sys
import math
from enum import Enum
from typing import Optional, Dict, Any

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QObject, Signal, Qt, QByteArray, QSettings
from PySide6.QtGui import QGuiApplication, QIcon, QPixmap, QPainter, QColor
from PySide6.QtSvg import QSvgRenderer


class ThemeMode(str, Enum):
    SYSTEM = "system"
    DARK = "dark"
    LIGHT = "light"


class FontSize(str, Enum):
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"


FONT_SIZES = {
    FontSize.SMALL: {
        "base": "12px",
        "small": "10px",
        "heading": "16px",
        "subheading": "11px",
        "code": "11px",
        "btn_padding": "6px 14px",
    },
    FontSize.MEDIUM: {
        "base": "13px",
        "small": "11px",
        "heading": "18px",
        "subheading": "12px",
        "code": "12px",
        "btn_padding": "8px 18px",
    },
    FontSize.LARGE: {
        "base": "15px",
        "small": "12px",
        "heading": "20px",
        "subheading": "13px",
        "code": "13px",
        "btn_padding": "10px 20px",
    },
}

ACCENT_PRESETS = {
    "Copper":  {"accent": "#D9742F", "hover": "#C8662A", "active": "#B05823", "light": "#F0A06A"},
    "Cobalt":  {"accent": "#3E7BE0", "hover": "#346BC8", "active": "#2B5BAD", "light": "#7AA7F0"},
    "Indigo":  {"accent": "#6366F1", "hover": "#4F46E5", "active": "#4338CA", "light": "#818CF8"},
    "Emerald": {"accent": "#1F9D6B", "hover": "#188559", "active": "#126D48", "light": "#4FC596"},
    "Rose":    {"accent": "#D6405A", "hover": "#BE354D", "active": "#A02B40", "light": "#F07A8E"},
    "Violet":  {"accent": "#8A5CF5", "hover": "#7547DF", "active": "#6038C2", "light": "#B093FA"},
}
DEFAULT_ACCENT = "Copper"

# ---------------------------------------------------------------------------
# Bộ icon: nét 1.75px, đầu bo tròn, lưới 24px (cùng một họ hình học).
# Chỉ lưu phần thân; _svg() bọc lại để mọi icon đồng nhất.
# ---------------------------------------------------------------------------
_ICON_BODIES = {
    "converter": '<path d="M3 12a9 9 0 0 1 15-6.7L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-15 6.7L3 16"/><path d="M3 21v-5h5"/>',
    "downloader": '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
    "merger": '<path d="m8 6 4-4 4 4"/><path d="M12 2v10.3a4 4 0 0 1-1.2 2.9L4 22"/><path d="m20 22-5-5"/>',
    "cutter": '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.1 15.9"/><path d="m14.5 14.5 5.5 5.5"/><path d="m8.1 8.1 3.9 3.9"/>',
    "settings": '<path d="M4 21v-7"/><path d="M4 10V3"/><path d="M12 21v-9"/><path d="M12 8V3"/><path d="M20 21v-5"/><path d="M20 12V3"/><path d="M1 14h6"/><path d="M9 8h6"/><path d="M17 16h6"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "play": '<path d="M7 4.5v15l12-7.5z" fill="{color}"/>',
    "pause": '<rect x="6" y="5" width="4" height="14" rx="1" fill="{color}"/><rect x="14" y="5" width="4" height="14" rx="1" fill="{color}"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2" fill="{color}"/>',
    "trash": '<path d="M3 6h18"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "moon": '<path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z"/>',
    "monitor": '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
    "refresh": '<path d="M3 12a9 9 0 0 1 15-6.7L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-15 6.7L3 16"/><path d="M3 21v-5h5"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    "paste": '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "x": '<path d="M18 6 6 18M6 6l12 12"/>',
    "chevron_down": '<path d="m6 9 6 6 6-6"/>',
    "chevron_up": '<path d="m18 15-6-6-6 6"/>',
    "arrow_up": '<path d="M12 19V5"/><path d="m5 12 7-7 7 7"/>',
    "arrow_down": '<path d="M12 5v14"/><path d="m19 12-7 7-7-7"/>',
    "queue": '<path d="M8 6h13M8 12h13M8 18h13"/><path d="M3 6h.01M3 12h.01M3 18h.01"/>',
    "log": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M16 13H8M16 17H8"/>',
    "copy": '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    "panel": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18"/>',
    "film": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M7 3v18M17 3v18M3 8h4M3 12h4M3 16h4M17 8h4M17 12h4M17 16h4"/>',
    "music": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    "alert": '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
    "link": '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
    "mark_in": '<path d="M6 4v16"/><path d="M6 4h5M6 20h5"/><path d="M12 12h9"/><path d="m17 8 4 4-4 4"/>',
    "mark_out": '<path d="M18 4v16"/><path d="M18 4h-5M18 20h-5"/><path d="M12 12H3"/><path d="m7 8-4 4 4 4"/>',
    "eye": '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "upload": '<path d="M12 15V3"/><path d="m7 8 5-5 5 5"/><path d="M5 21h14"/>',
    "bolt": '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
}


def _svg(body: str) -> str:
    return (
        '<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round">' + body + '</svg>'
    )


SVG_ICONS = {name: _svg(body) for name, body in _ICON_BODIES.items()}

# ---------------------------------------------------------------------------
# Token màu. Thang xám trung tính + MỘT màu nhấn. Tương phản chữ đạt WCAG AA.
# ---------------------------------------------------------------------------
DARK_TOKENS = {
    "bg_app": "#111214",
    "bg_surface": "#16171A",
    "bg_card": "#1B1C20",
    "bg_input": "#131417",
    "bg_hover": "#212328",
    "border": "#2C2E34",
    "border_strong": "#3A3D45",
    "border_subtle": "#222428",
    "text_main": "#E9EAEC",
    "text_secondary": "#C9CBD0",
    "text_muted": "#9C9FA8",
    "text_dim": "#6F727B",
    "success": "#4FB27F",
    "success_bg": "#14301F",
    "success_text": "#6FCB98",
    "warning": "#D4A03A",
    "warning_bg": "#36290E",
    "warning_text": "#E2B65A",
    "danger": "#E0594F",
    "danger_bg": "#3A1A18",
    "danger_text": "#F0847B",
    "log_bg": "#0E0F11",
    "log_text": "#C2C5CB",
    "scrollbar_bg": "#111214",
    "scrollbar_handle": "#2F3238",
    "scrollbar_handle_hover": "#454952",
    "table_alt": "#15161A",
    "empty_state_bg": "#131417",
    "empty_state_border": "#2C2E34",
}

LIGHT_TOKENS = {
    "bg_app": "#F3F3F1",
    "bg_surface": "#FAFAF9",
    "bg_card": "#FFFFFF",
    "bg_input": "#FFFFFF",
    "bg_hover": "#ECECE9",
    "border": "#D6D6D1",
    "border_strong": "#BDBDB7",
    "border_subtle": "#E4E4DF",
    "text_main": "#17181B",
    "text_secondary": "#2F3136",
    "text_muted": "#55585F",
    "text_dim": "#80838A",
    "success": "#1F8A57",
    "success_bg": "#DDF1E6",
    "success_text": "#14633F",
    "warning": "#A86A0A",
    "warning_bg": "#F6E8C8",
    "warning_text": "#7A4C05",
    "danger": "#C23A31",
    "danger_bg": "#F8DEDB",
    "danger_text": "#8F2620",
    "log_bg": "#F0F0ED",
    "log_text": "#2F3136",
    "scrollbar_bg": "#F3F3F1",
    "scrollbar_handle": "#CFCFCA",
    "scrollbar_handle_hover": "#B0B0AA",
    "table_alt": "#F8F8F6",
    "empty_state_bg": "#FFFFFF",
    "empty_state_border": "#D6D6D1",
}


def _hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _luminance(h: str) -> float:
    def ch(c):
        c /= 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = _hex_to_rgb(h)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def _mix(c1: str, c2: str, t: float) -> str:
    """Trộn c1 với c2; t = lượng c1 (0..1)."""
    a, b = _hex_to_rgb(c1), _hex_to_rgb(c2)
    return "#%02X%02X%02X" % tuple(round(a[i] * t + b[i] * (1 - t)) for i in range(3))


def readable_text_on(bg: str) -> str:
    """Chọn chữ trắng hoặc gần đen, tùy cái nào tương phản tốt hơn trên nền bg."""
    lum = _luminance(bg)
    white = 1.05 / (lum + 0.05)
    dark = (lum + 0.05) / (_luminance("#16110C") + 0.05)
    return "#FFFFFF" if white >= dark else "#16110C"


class ThemeManager(QObject):
    """
    Singleton ThemeManager điều phối giao diện sáng/tối/theo hệ thống,
    cỡ chữ, màu nhấn và sinh CSS động.
    """
    theme_changed = Signal(str)  # Emits "dark" or "light"

    _instance: Optional["ThemeManager"] = None

    def __init__(self):
        super().__init__()
        self.settings = QSettings("MediaStudio", "MediaStudioPro")
        self._mode = self.settings.value("theme_mode", ThemeMode.SYSTEM.value, type=str)
        self._font_size = self.settings.value("font_size", FontSize.MEDIUM.value, type=str)
        # Thiết kế v2: đặt lại màu nhấn mặc định một lần để người dùng thấy giao diện mới
        if self.settings.value("design_version", 1, type=int) < 2:
            self.settings.setValue("accent_preset", DEFAULT_ACCENT)
            self.settings.setValue("accent_color", ACCENT_PRESETS[DEFAULT_ACCENT]["accent"])
            self.settings.setValue("design_version", 2)
        self._accent_name = self.settings.value("accent_preset", DEFAULT_ACCENT, type=str)
        self._custom_accent = self.settings.value("accent_color", ACCENT_PRESETS[DEFAULT_ACCENT]["accent"], type=str)
        self._app: Optional[QApplication] = None
        self._connected_hints = False

    @classmethod
    def get_instance(cls) -> "ThemeManager":
        if cls._instance is None:
            cls._instance = ThemeManager()
        return cls._instance

    def init_app(self, app: QApplication):
        """Khởi tạo và kết nối ThemeManager với QApplication."""
        self._app = app

        # Lắng nghe thay đổi theme từ hệ thống qua QGuiApplication.styleHints() (Qt >= 6.5)
        if not self._connected_hints:
            try:
                style_hints = QGuiApplication.styleHints()
                if hasattr(style_hints, "colorSchemeChanged"):
                    style_hints.colorSchemeChanged.connect(self._on_system_scheme_changed)
                    self._connected_hints = True
            except Exception as e:
                print(f"[ThemeManager] Không thể lắng nghe colorSchemeChanged: {e}")

        self.apply_theme()

    def _on_system_scheme_changed(self, scheme):
        if self._mode == ThemeMode.SYSTEM.value:
            self.apply_theme()

    def get_system_theme(self) -> str:
        """
        Xác định theme của hệ điều hành:
        1. Thử QGuiApplication.styleHints().colorScheme() (Qt >= 6.5)
        2. Fallback: Đọc Windows Registry AppsUseLightTheme
        3. Fallback mặc định: "dark"
        """
        # 1. Qt 6.5+ styleHints
        try:
            hints = QGuiApplication.styleHints()
            if hasattr(hints, "colorScheme"):
                scheme = hints.colorScheme()
                if hasattr(Qt, "ColorScheme"):
                    if scheme == Qt.ColorScheme.Dark:
                        return "dark"
                    elif scheme == Qt.ColorScheme.Light:
                        return "light"
        except Exception:
            pass

        # 2. Windows Registry Fallback
        if sys.platform == "win32":
            try:
                import winreg
                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
                )
                val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                winreg.CloseKey(key)
                return "light" if val == 1 else "dark"
            except Exception:
                pass

        return "dark"

    def get_effective_theme(self) -> str:
        """Trả về theme thực sự áp dụng: 'dark' hoặc 'light'."""
        if self._mode == ThemeMode.SYSTEM.value:
            return self.get_system_theme()
        return self._mode

    def is_dark(self) -> bool:
        return self.get_effective_theme() == "dark"

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def font_size(self) -> str:
        return self._font_size

    @property
    def accent_name(self) -> str:
        return self._accent_name

    def set_mode(self, mode: str):
        if mode in [ThemeMode.SYSTEM.value, ThemeMode.DARK.value, ThemeMode.LIGHT.value]:
            self._mode = mode
            self.settings.setValue("theme_mode", mode)
            self.apply_theme()

    def set_font_size(self, size: str):
        if size in [FontSize.SMALL.value, FontSize.MEDIUM.value, FontSize.LARGE.value]:
            self._font_size = size
            self.settings.setValue("font_size", size)
            self.apply_theme()

    def set_accent_preset(self, name: str):
        if name in ACCENT_PRESETS:
            self._accent_name = name
            preset = ACCENT_PRESETS[name]
            self._custom_accent = preset["accent"]
            self.settings.setValue("accent_preset", name)
            self.settings.setValue("accent_color", preset["accent"])
            self.apply_theme()

    def get_tokens(self) -> Dict[str, Any]:
        """Tạo bảng token tổng hợp từ theme, font-size và accent hiện tại."""
        eff = self.get_effective_theme()
        base_tokens = dict(DARK_TOKENS if eff == "dark" else LIGHT_TOKENS)

        # Merge Accent
        preset = ACCENT_PRESETS.get(self._accent_name, ACCENT_PRESETS[DEFAULT_ACCENT])
        base_tokens["accent"] = preset["accent"]
        base_tokens["accent_hover"] = preset["hover"]
        base_tokens["accent_active"] = preset["active"]
        base_tokens["accent_light"] = preset["light"]
        base_tokens["accent_text"] = readable_text_on(preset["accent"])
        # Nền nhấn mờ (badge đang chạy, vùng thả file): trộn màu nhấn vào nền thẻ
        base_tokens["accent_bg"] = _mix(preset["accent"], base_tokens["bg_card"], 0.16)
        base_tokens.update(self._ensure_icon_files(base_tokens))

        # Merge Font Sizes
        f_size_enum = FontSize(self._font_size) if self._font_size in [f.value for f in FontSize] else FontSize.MEDIUM
        f_data = FONT_SIZES[f_size_enum]
        base_tokens["font_base"] = f_data["base"]
        base_tokens["font_small"] = f_data["small"]
        base_tokens["font_heading"] = f_data["heading"]
        base_tokens["font_subheading"] = f_data["subheading"]
        base_tokens["font_code"] = f_data["code"]
        base_tokens["font_btn_padding"] = f_data["btn_padding"]
        base_tokens["effective_theme"] = eff

        return base_tokens

    def generate_qss(self) -> str:
        """Sinh stylesheet QSS động từ template và bảng token."""
        from ui.qss_template import render_qss
        return render_qss(self.get_tokens())

    def _ensure_icon_files(self, tokens: Dict[str, Any]) -> Dict[str, str]:
        """Ghi icon SVG (mũi tên combobox, dấu tick) ra file vì QSS chỉ nhận url(), theo màu theme hiện tại."""
        try:
            from core.system import get_appdata_dir
            d = get_appdata_dir() / "theme_icons"
            d.mkdir(parents=True, exist_ok=True)
            files = {
                "icon_chevron": ("chevron_down", tokens["text_muted"]),
                "icon_check": ("check", tokens["accent_text"]),
            }
            out = {}
            for key, (icon, color) in files.items():
                svg = SVG_ICONS[icon].replace("{color}", color).replace('stroke-width="1.75"', 'stroke-width="2.4"')
                f = d / f"{icon}_{color.lstrip('#')}.svg"
                if not f.exists():
                    f.write_text(svg, encoding="utf-8")
                out[key] = f.as_posix()
            # Chấm tròn của radio
            dot = d / f"radio_{tokens['accent_text'].lstrip('#')}.svg"
            if not dot.exists():
                dot.write_text(
                    '<svg viewBox="0 0 16 16" xmlns="http://www.w3.org/2000/svg">'
                    f'<circle cx="8" cy="8" r="3" fill="{tokens["accent_text"]}"/></svg>', encoding="utf-8")
            out["icon_radio"] = dot.as_posix()
            return out
        except Exception:
            return {"icon_chevron": "", "icon_check": "", "icon_radio": ""}

    def apply_theme(self):
        """Áp dụng stylesheet cho toàn bộ ứng dụng và phát tín hiệu theme_changed."""
        app = self._app or QApplication.instance()
        if app:
            qss = self.generate_qss()
            app.setStyleSheet(qss)
        self.theme_changed.emit(self.get_effective_theme())

    def get_svg_icon(self, name_or_svg: str, color: Optional[str] = None, size: int = 20) -> QIcon:
        """
        Tạo QIcon từ vector SVG, recolor theo màu chỉ định (hoặc theo theme).
        """
        if color is None:
            tokens = self.get_tokens()
            color = tokens["text_muted"]

        svg_data = SVG_ICONS.get(name_or_svg, name_or_svg)
        svg_colored = svg_data.replace("{color}", color).replace("currentColor", color)
        if not svg_colored.strip().startswith("<svg"):
            return QIcon()

        try:
            renderer = QSvgRenderer(QByteArray(svg_colored.encode("utf-8")))
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            renderer.render(painter)
            painter.end()
            return QIcon(pixmap)
        except Exception as e:
            return QIcon()

    def get_log_color(self, level: str) -> str:
        """Trả về mã màu log phù hợp với theme hiện tại."""
        tokens = self.get_tokens()
        lvl = level.upper()
        if "SUCCESS" in lvl:
            return tokens["success_text"]
        elif "WARN" in lvl:
            return tokens["warning_text"]
        elif "ERR" in lvl or "FAIL" in lvl:
            return tokens["danger_text"]
        elif "INFO" in lvl:
            return tokens["accent_light"] if self.is_dark() else tokens["accent"]
        return tokens["text_muted"]


def _stateful_icon(self, name: str, size: int = 18) -> QIcon:
    """Icon 2 trạng thái: bình thường (màu phụ) và đang chọn/checked (màu chính)."""
    t = self.get_tokens()
    icon = QIcon()
    normal = self.get_svg_icon(name, color=t["text_muted"], size=size).pixmap(size, size)
    active = self.get_svg_icon(name, color=t["text_main"], size=size).pixmap(size, size)
    icon.addPixmap(normal, QIcon.Normal, QIcon.Off)
    icon.addPixmap(active, QIcon.Normal, QIcon.On)
    icon.addPixmap(active, QIcon.Active, QIcon.Off)
    icon.addPixmap(active, QIcon.Active, QIcon.On)
    return icon


ThemeManager.get_stateful_icon = _stateful_icon
