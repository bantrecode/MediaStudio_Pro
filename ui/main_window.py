"""
Main Window Shell
Khung cửa sổ chính của All-in-One Media Studio:
- Sidebar tự động nạp các BaseModule, có thể thu gọn (220px <-> 64px)
- Workspace điều hướng mượt mà
- QSplitter dọc giữa Workspace và BottomPanel (mặc định 80:20, lưu/khôi phục QSettings)
- Tự động mở panel Hàng đợi khi có job mới được thêm
- Tự động thu gọn Sidebar khi cửa sổ < 1100px
- Kéo-thả thông minh (Smart Drag & Drop Routing) giữa các tab
- Thông báo âm thanh / Tự động tắt máy khi hoàn tất hàng đợi.
"""

import os
import sys
import subprocess
import threading
from pathlib import Path
from typing import List
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget,
    QTabWidget, QMessageBox, QApplication, QSplitter, QPushButton,
    QSystemTrayIcon
)
from PySide6.QtCore import Qt, Slot, QSettings, QByteArray, QMetaObject, Q_ARG, QSize, QTimer
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from modules.base_module import BaseModule
from ui.components.sidebar import Sidebar
from ui.components.job_queue_panel import JobQueuePanel
from ui.components.log_console import LogConsole
from ui.components.update_banner import UpdateBanner
from ui.dialogs.settings_dialog import SettingsDialog
from ui.dialogs.about_dialog import AboutDialog
from ui.dialogs.help_dialog import HelpDialog
from ui.bridge import JobQueueBridge
from ui.theme import ThemeManager
from core.config import ConfigManager
from core.logger import get_logger
from core.power_manager import play_completion_sound, shutdown_computer, cancel_shutdown, sleep_computer
from core.watch_folder import WatchFolderService
from core.ytdlp_runner import YtDlpRunner

MEDIA_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".flv", ".ts", ".m4v"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg", ".wma"}


class MainWindow(QMainWindow):
    def __init__(self, modules: List[BaseModule], bridge: JobQueueBridge):
        super().__init__()
        self.modules = modules
        self.bridge = bridge
        self.config_mgr = ConfigManager.get_instance()
        self.settings = QSettings("MediaStudio", "MediaStudioPro")

        self.setWindowTitle("MediaStudio")
        self.resize(1240, 800)
        self.setMinimumSize(1000, 640)
        self.setAcceptDrops(True)

        # Khởi tạo System Tray Icon cho Toast Notification
        self.tray_icon = QSystemTrayIcon(self)
        try:
            self.tray_icon.setIcon(ThemeManager.get_instance().get_svg_icon("converter", size=24))
            self.tray_icon.show()
        except Exception:
            pass

        self._setup_ui()
        self._connect_signals()

        # 1. Khôi phục hàng đợi bền vững từ SQLite
        self._loading_persisted = True   # job nạp lại từ lần chạy trước không được tự bật hàng đợi
        self.bridge.queue_manager.load_persisted_jobs()
        self._loading_persisted = False

        # 2. Khởi động Watch Folder nếu được kích hoạt
        if self.config_mgr.get("watch_folder_enabled", False):
            WatchFolderService.get_instance().start()

        # 2b. Kiểm tra bản cập nhật ứng dụng (GitHub Releases), trễ 3 giây để không làm chậm lúc khởi động
        if self.config_mgr.get("auto_check_app_update", True):
            QTimer.singleShot(3000, lambda: self.update_banner.check(manual=False))

        # 3. Tự động kiểm tra cập nhật yt-dlp ở chế độ nền
        if self.config_mgr.get("auto_check_ytdlp_update", True):
            threading.Thread(target=self._check_ytdlp_startup, daemon=True).start()

    def _log_threadsafe(self, message: str, level: str = "INFO"):
        """Ghi log vào console UI từ thread nền một cách an toàn."""
        QMetaObject.invokeMethod(
            self.log_console, "append_log", Qt.QueuedConnection,
            Q_ARG(str, message), Q_ARG(str, level)
        )

    def _check_ytdlp_startup(self):
        """Nền: nếu yt-dlp cũ hơn bản mới nhất thì tự cập nhật (YouTube hay đổi, bản cũ => lỗi tải)."""
        try:
            newer, local, latest = YtDlpRunner.is_update_available()
            if not latest:
                return
            if not newer:
                self._log_threadsafe(f"yt-dlp đã là bản mới nhất ({local}).", "INFO")
                return
            self._log_threadsafe(f"Có yt-dlp mới {latest} (đang dùng {local or 'chưa có'}), đang tự cập nhật...", "INFO")
            ok, msg = YtDlpRunner.update_ytdlp_binary()
            self._log_threadsafe(msg, "SUCCESS" if ok else "WARNING")
        except Exception:
            pass

    BAR_H = 40            # chiều cao thanh tab khi ngăn kéo thu gọn
    DEFAULT_OPEN_H = 260  # chiều cao ngăn kéo khi mở

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. Sidebar
        self.sidebar = Sidebar(self.modules)
        main_layout.addWidget(self.sidebar)

        # 2. Vùng làm việc + ngăn kéo hàng đợi
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self.update_banner = UpdateBanner()
        right_layout.addWidget(self.update_banner)

        self.splitter = QSplitter(Qt.Vertical)
        self.splitter.setObjectName("MainSplitter")
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(1)

        self.workspace = QStackedWidget()
        self.workspace.setObjectName("Workspace")
        self.view_widgets = []
        for mod in self.modules:
            view_widget = mod.create_widget(self.workspace, self.bridge)
            self.workspace.addWidget(view_widget)
            self.view_widgets.append(view_widget)
        self.splitter.addWidget(self.workspace)

        # 3. Ngăn kéo: Hàng đợi | Nhật ký
        self.bottom_tabs = QTabWidget()
        self.bottom_tabs.setObjectName("BottomPanel")
        self.bottom_tabs.setMinimumHeight(self.BAR_H)
        self.queue_panel = JobQueuePanel(self.bridge)
        self.log_console = LogConsole()
        self.bottom_tabs.addTab(self.queue_panel, "Hàng đợi")
        self.bottom_tabs.addTab(self.log_console, "Nhật ký")

        self.btn_toggle_bottom = QPushButton()
        self.btn_toggle_bottom.setObjectName("BtnToggleBottom")
        self.btn_toggle_bottom.setCursor(Qt.PointingHandCursor)
        self.btn_toggle_bottom.setIconSize(QSize(16, 16))
        self.btn_toggle_bottom.clicked.connect(self._toggle_bottom_panel)
        self.bottom_tabs.setCornerWidget(self.btn_toggle_bottom, Qt.TopRightCorner)
        # Bấm vào tab khi đang thu gọn -> tự mở
        self.bottom_tabs.tabBarClicked.connect(self._on_bottom_tab_clicked)

        self.splitter.addWidget(self.bottom_tabs)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setCollapsible(1, False)

        self._saved_bottom_size = int(self.settings.value("bottom_panel_height", self.DEFAULT_OPEN_H))
        # Mặc định thu gọn: nhường toàn bộ chỗ cho vùng làm việc
        self._bottom_collapsed = not self.settings.value("bottom_drawer_open", False, type=bool)
        QTimer.singleShot(0, self._apply_bottom_state)

        right_layout.addWidget(self.splitter)
        main_layout.addWidget(right_container, 1)

        self._update_queue_badge()
        ThemeManager.get_instance().theme_changed.connect(lambda _: self._refresh_chrome_icons())
        self._refresh_chrome_icons()

    def showEvent(self, event):
        super().showEvent(event)
        # Chiều cao thật chỉ có sau khi cửa sổ hiện: áp lại trạng thái ngăn kéo
        QTimer.singleShot(0, self._apply_bottom_state)

    def _refresh_chrome_icons(self):
        tm = ThemeManager.get_instance()
        self.bottom_tabs.setTabIcon(0, tm.get_svg_icon("queue", size=16))
        self.bottom_tabs.setTabIcon(1, tm.get_svg_icon("log", size=16))
        self.btn_toggle_bottom.setIcon(
            tm.get_svg_icon("chevron_down" if not self._bottom_collapsed else "chevron_up", size=16))

    def _apply_bottom_state(self):
        total = max(self.splitter.height(), 400)
        if self._bottom_collapsed:
            # Khóa chiều cao = thanh tab để chắc chắn không bị nội dung trang đẩy ra
            self.bottom_tabs.setMaximumHeight(self.BAR_H)
            self.splitter.setSizes([total - self.BAR_H, self.BAR_H])
        else:
            self.bottom_tabs.setMaximumHeight(16777215)
            h = max(160, self._saved_bottom_size)
            self.splitter.setSizes([total - h, h])
        self._refresh_chrome_icons()
        self.btn_toggle_bottom.setToolTip("Mở rộng hàng đợi" if self._bottom_collapsed else "Thu gọn hàng đợi")

    def _is_bottom_collapsed(self) -> bool:
        return self._bottom_collapsed

    def _collapse_bottom_panel(self, save: bool = True):
        sizes = self.splitter.sizes()
        if len(sizes) >= 2 and sizes[1] > self.BAR_H + 20:
            self._saved_bottom_size = sizes[1]
            self.settings.setValue("bottom_panel_height", sizes[1])
        self._bottom_collapsed = True
        self._apply_bottom_state()
        if save:
            self.settings.setValue("bottom_drawer_open", False)

    def _expand_bottom_panel(self, save: bool = True):
        self._bottom_collapsed = False
        self._apply_bottom_state()
        if save:
            self.settings.setValue("bottom_drawer_open", True)

    def _toggle_bottom_panel(self):
        if self._bottom_collapsed:
            self._expand_bottom_panel()
        else:
            self._collapse_bottom_panel()

    def _on_bottom_tab_clicked(self, index: int):
        if self._bottom_collapsed:
            self.bottom_tabs.setCurrentIndex(index)
            self._expand_bottom_panel()

    def _update_queue_badge(self, *_):
        """Hiển thị số tác vụ đang chạy / chờ ngay trên tab, để biết tiến độ khi ngăn kéo thu gọn."""
        try:
            from core.job_queue.job_model import JobStatus
            jobs = list(self.bridge.queue_manager.jobs.values())
            running = sum(1 for j in jobs if j.status == JobStatus.RUNNING)
            waiting = sum(1 for j in jobs if j.status == JobStatus.PENDING)
        except Exception:
            running = waiting = 0
        if running or waiting:
            parts = []
            if running:
                parts.append(f"{running} đang chạy")
            if waiting:
                parts.append(f"{waiting} chờ")
            self.bottom_tabs.setTabText(0, "Hàng đợi  ·  " + ", ".join(parts))
        else:
            self.bottom_tabs.setTabText(0, "Hàng đợi")

    def _connect_signals(self):
        self.sidebar.page_changed.connect(self._on_page_changed)
        self.sidebar.open_help.connect(self._open_help)
        self.sidebar.open_settings.connect(self._open_settings)
        self.sidebar.open_about.connect(self._open_about)

        # Cầu nối Queue log vào console
        self.bridge.job_log.connect(lambda job, line: self.log_console.append_log(f"[{job.name}] {line}"))
        self.bridge.all_jobs_finished.connect(self._on_all_jobs_finished)

        # Tự động mở bảng Hàng Đợi khi có job mới được thêm
        self.bridge.job_added.connect(self._on_job_added_auto_expand)
        for sig in (self.bridge.job_added, self.bridge.job_updated, self.bridge.job_finished):
            sig.connect(self._update_queue_badge)

    @Slot(object)
    def _on_job_added_auto_expand(self, job):
        """Khi có job mới được thêm vào hàng đợi, tự động mở bảng nếu đang ẩn."""
        # Chỉ hiện nhanh hàng đợi ở lần thêm job đầu tiên của phiên; sau đó tôn trọng lựa chọn của người dùng
        if getattr(self, "_loading_persisted", False):
            return
        if self._is_bottom_collapsed() and not getattr(self, "_auto_opened_once", False):
            self._auto_opened_once = True
            self._expand_bottom_panel(save=False)
        self.bottom_tabs.setCurrentIndex(0)

    def _on_page_changed(self, index: int):
        self.workspace.setCurrentIndex(index)
        if index < len(self.modules):
            self.log_console.append_log(f"Chuyển sang module: {self.modules[index].display_name}", "INFO")

    def _open_help(self):
        dlg = HelpDialog(self)
        dlg.exec()

    def _open_settings(self):
        dlg = SettingsDialog(self)
        if dlg.exec():
            new_max = self.config_mgr.get("max_concurrent_jobs", 2)
            self.bridge.queue_manager.set_max_concurrent(new_max)
            self.log_console.append_log(f"Đã cập nhật cài đặt (Max jobs song song: {new_max})", "SUCCESS")

    def _open_about(self):
        dlg = AboutDialog(self)
        dlg.exec()

    @Slot()
    def _on_all_jobs_finished(self):
        self.log_console.append_log("TẤT CẢ TÁC VỤ TRONG HÀNG ĐỢI ĐÃ HOÀN TẤT!", "SUCCESS")

        # 1. Âm thanh thông báo
        if self.config_mgr.get("play_sound_when_finished", True):
            play_completion_sound()

        # 2. Thông báo Windows Toast Notification
        if self.config_mgr.get("toast_notification", True) and hasattr(self, "tray_icon"):
            try:
                self.tray_icon.showMessage(
                    "MediaStudio Pro",
                    "Tất cả tác vụ trong hàng đợi đã hoàn tất thành công!",
                    QSystemTrayIcon.Information,
                    4000
                )
            except Exception:
                pass

        # 3. Hành động khi hoàn thành (Tắt máy / Ngủ)
        act = self.config_mgr.get("action_when_finished", "none")
        if act == "shutdown" or self.config_mgr.get("shutdown_when_finished", False):
            self.log_console.append_log("Đang kích hoạt hẹn giờ tắt máy tính trong 60 giây...", "WARNING")
            shutdown_computer(60)
            ret = QMessageBox.warning(
                self, "Tự Động Tắt Máy",
                "Hàng đợi đã hoàn tất. Máy tính sẽ tắt sau 60 giây.\nBấm 'Cancel' để hủy tắt máy.",
                QMessageBox.Cancel | QMessageBox.Ok
            )
            if ret == QMessageBox.Cancel:
                cancel_shutdown()
                self.log_console.append_log("Đã hủy lệnh tắt máy tính.", "INFO")
        elif act == "sleep":
            self.log_console.append_log("Đang đưa máy tính vào chế độ Ngủ (Sleep)...", "WARNING")
            sleep_computer()

    def resizeEvent(self, event):
        """Tự động thu gọn Sidebar khi cửa sổ < 1100px để nhường chỗ cho Workspace."""
        super().resizeEvent(event)
        new_width = event.size().width()
        if new_width < 1100 and not self.sidebar.is_collapsed:
            self.sidebar.collapse(animate=True, auto=True)
        elif new_width >= 1100 and getattr(self.sidebar, "_auto_collapsed", False):
            self.sidebar.expand(animate=True)

    def closeEvent(self, event):
        """Lưu trạng thái Splitter và panel trước khi đóng ứng dụng."""
        if not self._bottom_collapsed:
            sizes = self.splitter.sizes()
            if len(sizes) >= 2 and sizes[1] > self.BAR_H + 20:
                self.settings.setValue("bottom_panel_height", sizes[1])
        self.settings.setValue("bottom_drawer_open", not self._bottom_collapsed)
        event.accept()

    # ==========================================
    # KÉO THẢ THÔNG MINH (Smart Drag & Drop Routing)
    # ==========================================
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls() or event.mimeData().hasText():
            event.acceptProposedAction()

    def _index_of(self, module_id: str) -> int:
        for i, m in enumerate(self.modules):
            if m.module_id == module_id:
                return i
        return -1

    def _goto(self, module_id: str):
        i = self._index_of(module_id)
        if i >= 0:
            self.sidebar.set_active_page(i)
            self.workspace.setCurrentIndex(i)
        return i

    def dropEvent(self, event: QDropEvent):
        mime = event.mimeData()
        text_data = mime.text().strip()
        urls_data = [u.toLocalFile() for u in mime.urls() if u.isLocalFile()]
        raw_urls = [u.toString() for u in mime.urls() if not u.isLocalFile()]

        # 1. Link web -> luôn chuyển sang Tải video và đọc thông tin
        link_target = None
        if text_data.startswith(("http://", "https://")):
            link_target = text_data.splitlines()[0].strip()
        elif raw_urls and raw_urls[0].startswith(("http://", "https://")):
            link_target = raw_urls[0]
        if link_target:
            i = self._goto("downloader")
            view = self.view_widgets[i] if i >= 0 else None
            if view is not None and hasattr(view, "txt_url"):
                view.txt_url.setText(link_target)
                if hasattr(view, "_inspect_video"):
                    view._inspect_video()
            return

        # 2. File / thư mục cục bộ
        if urls_data:
            self.open_files(urls_data)

    def open_files(self, file_paths: List[str]):
        """
        Nhận file từ kéo thả / dòng lệnh / chuột phải và chuyển tới module phù hợp:
        - Đang ở module nhận file (Chuyển đổi, Ghép, Cắt) -> nạp vào đó
        - Đang ở Tải video (không nhận file cục bộ) -> 1 video: Cắt; nhiều video: Ghép; chỉ audio: Chuyển đổi
        - Cắt chỉ xử lý 1 video: nếu thả nhiều video thì sang Ghép
        """
        all_files = []
        for p in file_paths or []:
            if os.path.isfile(p):
                all_files.append(p)
            elif os.path.isdir(p):
                for r, _, fs in os.walk(p):
                    all_files.extend(os.path.join(r, f) for f in fs)

        videos = [f for f in all_files if Path(f).suffix.lower() in MEDIA_EXTENSIONS]
        audios = [f for f in all_files if Path(f).suffix.lower() in AUDIO_EXTENSIONS]
        if not videos and not audios:
            self.log_console.append_log("Không có file video/audio được hỗ trợ trong nội dung vừa thả.", "WARNING")
            return

        cur = self.modules[self.workspace.currentIndex()].module_id
        if cur == "downloader" or cur not in ("converter", "merger", "cutter"):
            cur = "cutter" if len(videos) == 1 and not audios else ("merger" if len(videos) > 1 else "converter")
        elif cur == "cutter" and len(videos) > 1:
            cur = "merger"
            self.log_console.append_log("Cắt video chỉ nhận 1 file; đã chuyển sang Ghép video.", "INFO")

        i = self._goto(cur)
        view = self.view_widgets[i]
        if cur == "converter" and hasattr(view, "_load_files_into_table"):
            view._load_files_into_table(videos + audios)
        elif cur == "merger":
            if videos and hasattr(view, "_queue_probe_files"):
                view._queue_probe_files(videos)
            if audios and hasattr(view, "txt_bgm_file"):
                view.txt_bgm_file.setText(audios[0])
        elif cur == "cutter" and videos and hasattr(view, "_load_video"):
            view._load_video(videos[0])
        self.log_console.append_log(f"Đã nhận {len(videos)} video, {len(audios)} audio.", "INFO")
