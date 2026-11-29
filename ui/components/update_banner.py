"""
Thanh thông báo cập nhật ứng dụng (ẩn mặc định, hiện ở đầu vùng làm việc khi có bản mới).
Luồng: kiểm tra GitHub -> "Cập nhật ngay" -> tải (có tiến độ) -> chạy bộ cài im lặng -> thoát để cài đè và mở lại.
"""

from PySide6.QtCore import QThread, Signal, Qt, QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QProgressBar, QApplication

from core import app_updater
from core.version import APP_VERSION


class _CheckWorker(QThread):
    done = Signal(bool, str)      # (kiểm tra được, tag mới nhất)

    def run(self):
        ok, tag = app_updater.check_latest()
        self.done.emit(ok, tag)


class _DownloadWorker(QThread):
    progress = Signal(int, int)   # (đã tải, tổng)
    finished_ok = Signal(str)     # đường dẫn bộ cài
    failed = Signal(str)

    def __init__(self):
        super().__init__()
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            path = app_updater.download_setup(
                progress=lambda d, t: self.progress.emit(d, t),
                cancelled=lambda: self._cancel)
            self.finished_ok.emit(path)
        except Exception as e:
            self.failed.emit(str(e))


class UpdateBanner(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("UpdateBanner")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setVisible(False)
        self._tag = ""
        self._check_worker = None
        self._dl_worker = None

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 8, 12, 8)
        lay.setSpacing(12)
        self.lbl = QLabel("")
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(220)
        self.progress.setVisible(False)
        self.btn_update = QPushButton("Cập nhật ngay")
        self.btn_update.setProperty("class", "btn-primary")
        self.btn_update.clicked.connect(self._start_download)
        self.btn_later = QPushButton("Để sau")
        self.btn_later.setProperty("class", "btn-ghost")
        self.btn_later.clicked.connect(self._dismiss)
        lay.addWidget(self.lbl, 1)
        lay.addWidget(self.progress)
        lay.addWidget(self.btn_update)
        lay.addWidget(self.btn_later)

    # ---- kiểm tra ----
    def check(self, manual: bool = False):
        """manual=True: báo cả khi đã là bản mới nhất hoặc lỗi mạng."""
        if self._check_worker and self._check_worker.isRunning():
            return
        self._manual = manual
        if manual:
            self._show_message("Đang kiểm tra bản cập nhật...", buttons=False)
        self._check_worker = _CheckWorker()
        self._check_worker.done.connect(self._on_checked)
        self._check_worker.start()

    def _on_checked(self, ok: bool, tag: str):
        if ok and app_updater.is_newer(tag):
            self._tag = tag
            self.lbl.setText(f"Có phiên bản mới {tag} (bạn đang dùng v{APP_VERSION}).")
            self.progress.setVisible(False)
            self.btn_update.setVisible(True)
            self.btn_update.setEnabled(True)
            self.btn_later.setVisible(True)
            self.setVisible(True)
        elif self._manual:
            msg = (f"Bạn đang dùng bản mới nhất (v{APP_VERSION})." if ok
                   else "Không kiểm tra được bản cập nhật. Kiểm tra kết nối mạng hoặc thử lại sau.")
            self._show_message(msg, buttons=False)
            QTimer.singleShot(5000, lambda: self.setVisible(False))
        else:
            self.setVisible(False)

    def _show_message(self, text: str, buttons: bool):
        self.lbl.setText(text)
        self.progress.setVisible(False)
        self.btn_update.setVisible(buttons)
        self.btn_later.setVisible(buttons)
        self.setVisible(True)

    def _dismiss(self):
        self.setVisible(False)

    # ---- tải & cài ----
    def _start_download(self):
        self.btn_update.setEnabled(False)
        self.btn_later.setText("Hủy")
        self.btn_later.clicked.disconnect()
        self.btn_later.clicked.connect(self._cancel_download)
        self.progress.setRange(0, 0)       # chưa biết tổng dung lượng
        self.progress.setVisible(True)
        self.lbl.setText(f"Đang tải {self._tag}...")
        self._dl_worker = _DownloadWorker()
        self._dl_worker.progress.connect(self._on_progress)
        self._dl_worker.finished_ok.connect(self._on_downloaded)
        self._dl_worker.failed.connect(self._on_failed)
        self._dl_worker.start()

    def _on_progress(self, done: int, total: int):
        if total > 0:
            self.progress.setRange(0, 100)
            self.progress.setValue(int(done * 100 / total))
            self.lbl.setText(f"Đang tải {self._tag}: {done // (1024 * 1024)} / {total // (1024 * 1024)} MB")
        else:
            self.lbl.setText(f"Đang tải {self._tag}: {done // (1024 * 1024)} MB")

    def _cancel_download(self):
        if self._dl_worker:
            self._dl_worker.cancel()

    def _reset_buttons(self):
        self.btn_later.setText("Để sau")
        try:
            self.btn_later.clicked.disconnect()
        except Exception:
            pass
        self.btn_later.clicked.connect(self._dismiss)
        self.btn_update.setEnabled(True)
        self.progress.setVisible(False)

    def _on_failed(self, msg: str):
        self._reset_buttons()
        self.lbl.setText(msg)

    def _on_downloaded(self, path: str):
        self.lbl.setText("Đang cài đặt... ứng dụng sẽ tự khởi động lại.")
        self.progress.setVisible(False)
        self.btn_update.setVisible(False)
        self.btn_later.setVisible(False)
        try:
            app_updater.launch_installer(path)
        except Exception as e:
            self._reset_buttons()
            self.btn_update.setVisible(True)
            self.lbl.setText(f"Không chạy được bộ cài: {e}")
            return
        QTimer.singleShot(600, QApplication.quit)
