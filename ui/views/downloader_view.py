"""
Downloader View Component (Module 1 - Phase 2)
Giao diện người dùng Trình Tải Video Đa Năng:
- Tự động bắt link từ Clipboard khi copy
- Kiểm tra link trùng lặp với SQLite Database
- Trích xuất thông tin video (Tiêu đề, Kênh, Thời lượng, Định dạng)
- Hỗ trợ tải đơn link, tải cả Playlist và tải hàng loạt (Batch Mode)
- Đẩy tác vụ vào Job Queue dùng chung
- Dòng Disclaimer miễn trừ trách nhiệm bản quyền
"""

import os
import re
from pathlib import Path
from typing import Optional, List, Dict, Any
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QComboBox, QCheckBox, QFrame, QFileDialog, QMessageBox,
    QTabWidget, QTextEdit, QRadioButton, QButtonGroup, QApplication,
    QScrollArea, QGridLayout
)
from PySide6.QtCore import Qt, Slot, QThread, Signal
from core.ytdlp_engine import YtDlpEngine
from core.database import HistoryDB
from core.config import ConfigManager
from core.system import clean_unicode_filename
from core.job_queue.job_model import Job
from ui.components.page import attach_icon, make_page_header, section_label
from ui.components.page import attach_icon, make_page_header


class InfoExtractorWorker(QThread):
    """Luồng phụ lấy nhanh metadata video để không đơ UI."""
    info_ready = Signal(dict)
    error_occurred = Signal(str)

    def __init__(self, url: str, proxy: str = "", cookies_browser: str = "", cookies_file: str = ""):
        super().__init__()
        self.url = url
        self.proxy = proxy
        self.cookies_browser = cookies_browser
        self.cookies_file = cookies_file

    def run(self):
        try:
            info = YtDlpEngine.extract_info(self.url, proxy=self.proxy,
                                            cookies_browser=self.cookies_browser,
                                            cookies_file=self.cookies_file)
            self.info_ready.emit(info)
        except Exception as e:
            self.error_occurred.emit(str(e))


class DownloaderView(QWidget):
    def __init__(self, bridge, parent=None):
        super().__init__(parent)
        self.bridge = bridge
        self.config_mgr = ConfigManager.get_instance()
        self.db = HistoryDB.get_instance()
        self.info_worker: Optional[InfoExtractorWorker] = None
        self.last_clipboard_url = ""
        self.current_video_info: Optional[Dict[str, Any]] = None

        self._setup_ui()
        self._init_clipboard_monitor()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        outer = QWidget()
        outer_layout = QHBoxLayout(outer)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        container = QWidget()
        container.setMaximumWidth(960)
        col = QVBoxLayout(container)
        col.setContentsMargins(28, 24, 28, 24)
        col.setSpacing(16)
        outer_layout.addStretch(1)
        outer_layout.addWidget(container, 1)
        outer_layout.addStretch(1)

        # ---- Tiêu đề trang + công tắc clipboard ----
        head_row = QHBoxLayout()
        head_row.addWidget(make_page_header(
            "Tải video",
            "Dán liên kết từ YouTube, TikTok, Facebook, Instagram, Bilibili, X... rồi chọn chất lượng."), 1)
        self.chk_clipboard = QCheckBox("Tự nhận liên kết khi sao chép")
        self.chk_clipboard.setChecked(self.config_mgr.get("auto_clipboard", True))
        self.chk_clipboard.setToolTip("Khi bạn sao chép một liên kết video ở bất kỳ đâu, ứng dụng tự điền và đọc thông tin.")
        self.chk_clipboard.toggled.connect(lambda v: self.config_mgr.set("auto_clipboard", bool(v)))
        head_row.addWidget(self.chk_clipboard, 0, Qt.AlignTop | Qt.AlignRight)
        col.addLayout(head_row)

        # ---- 1. Liên kết ----
        self.tabs = QTabWidget()

        tab_single = QWidget()
        sl = QVBoxLayout(tab_single)
        sl.setContentsMargins(0, 14, 0, 0)
        sl.setSpacing(10)

        row_input = QHBoxLayout()
        row_input.setSpacing(8)
        self.txt_url = QLineEdit()
        self.txt_url.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.txt_url.setClearButtonEnabled(True)
        self.txt_url.textChanged.connect(self._on_url_text_changed)
        self.txt_url.returnPressed.connect(self._inspect_video)

        btn_paste = QPushButton("Dán")
        btn_paste.setProperty("class", "btn-secondary")
        btn_paste.setCursor(Qt.PointingHandCursor)
        btn_paste.clicked.connect(self._paste_clipboard)
        attach_icon(btn_paste, "paste")

        self.btn_inspect = QPushButton("Đọc thông tin")
        self.btn_inspect.setProperty("class", "btn-secondary")
        self.btn_inspect.setCursor(Qt.PointingHandCursor)
        self.btn_inspect.clicked.connect(self._inspect_video)
        attach_icon(self.btn_inspect, "search")

        row_input.addWidget(self.txt_url, 1)
        row_input.addWidget(btn_paste)
        row_input.addWidget(self.btn_inspect)
        sl.addLayout(row_input)

        # Thẻ thông tin video
        self.card_info = QFrame()
        self.card_info.setProperty("class", "card-nested")
        il = QVBoxLayout(self.card_info)
        il.setContentsMargins(14, 10, 14, 10)
        il.setSpacing(2)
        self.lbl_video_title = QLabel("Chưa có thông tin video")
        self.lbl_video_title.setStyleSheet("font-weight: 600;")
        self.lbl_video_title.setWordWrap(True)
        self.lbl_video_meta = QLabel("Dán liên kết rồi bấm đọc thông tin để xem thời lượng và độ phân giải tối đa.")
        self.lbl_video_meta.setProperty("class", "label-muted")
        self.lbl_video_meta.setWordWrap(True)
        self.lbl_dedup_warning = QLabel("")
        self.lbl_dedup_warning.setProperty("class", "label-warning")
        self.lbl_dedup_warning.setVisible(False)
        il.addWidget(self.lbl_video_title)
        il.addWidget(self.lbl_video_meta)
        il.addWidget(self.lbl_dedup_warning)
        sl.addWidget(self.card_info)
        self.tabs.addTab(tab_single, "Một liên kết")

        tab_batch = QWidget()
        bl = QVBoxLayout(tab_batch)
        bl.setContentsMargins(0, 14, 0, 0)
        bl.setSpacing(6)
        lbl_batch_hint = QLabel("Mỗi dòng một liên kết.")
        lbl_batch_hint.setProperty("class", "label-muted")
        self.txt_batch_urls = QTextEdit()
        self.txt_batch_urls.setAcceptRichText(False)
        self.txt_batch_urls.setPlaceholderText("https://www.youtube.com/watch?v=...\nhttps://www.tiktok.com/@.../video/...")
        self.txt_batch_urls.setMinimumHeight(110)
        self.txt_batch_urls.setMaximumHeight(160)
        bl.addWidget(lbl_batch_hint)
        bl.addWidget(self.txt_batch_urls)
        self.tabs.addTab(tab_batch, "Nhiều liên kết")
        col.addWidget(self.tabs)

        # ---- 2. Tùy chọn ----
        col.addWidget(section_label("Tùy chọn tải"))
        card = QFrame()
        card.setProperty("class", "card")
        grid = QGridLayout(card)
        grid.setContentsMargins(16, 14, 16, 14)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)

        def lab(text):
            l = QLabel(text)
            l.setProperty("class", "label-muted")
            return l

        type_row = QHBoxLayout()
        type_row.setSpacing(18)
        self.rad_video = QRadioButton("Video kèm âm thanh")
        self.rad_video.setChecked(True)
        self.rad_audio = QRadioButton("Chỉ âm thanh")
        type_group = QButtonGroup(self)
        type_group.addButton(self.rad_video)
        type_group.addButton(self.rad_audio)
        self.rad_video.toggled.connect(self._on_type_changed)
        type_row.addWidget(self.rad_video)
        type_row.addWidget(self.rad_audio)
        type_row.addStretch()
        grid.addWidget(lab("Loại"), 0, 0)
        grid.addLayout(type_row, 0, 1, 1, 3)

        self.cbo_quality = QComboBox()
        self._populate_video_qualities()
        self.cbo_speed_limit = QComboBox()
        self.cbo_speed_limit.addItem("Không giới hạn", "")
        self.cbo_speed_limit.addItem("10 MB/s", "10M")
        self.cbo_speed_limit.addItem("5 MB/s", "5M")
        self.cbo_speed_limit.addItem("2 MB/s", "2M")
        self.cbo_speed_limit.addItem("1 MB/s", "1M")
        self.lbl_quality = lab("Chất lượng")
        grid.addWidget(self.lbl_quality, 1, 0)
        grid.addWidget(self.cbo_quality, 1, 1)
        grid.addWidget(lab("Giới hạn tốc độ"), 1, 2)
        grid.addWidget(self.cbo_speed_limit, 1, 3)

        self.chk_subtitles = QCheckBox("Tải kèm phụ đề (tiếng Việt và tiếng Anh)")
        self.chk_playlist = QCheckBox("Tải cả playlist nếu liên kết là playlist")
        grid.addWidget(self.chk_subtitles, 2, 1)
        grid.addWidget(self.chk_playlist, 2, 3)

        self.cbo_cookies = QComboBox()
        self.cbo_cookies.addItem("Không dùng", "")
        self.cbo_cookies.addItem("Tệp cookies.txt", "file")
        for label, key in (("Chrome", "chrome"), ("Edge", "edge"), ("Firefox", "firefox"),
                           ("Brave", "brave"), ("Opera", "opera")):
            self.cbo_cookies.addItem(label, key)
        idx = self.cbo_cookies.findData(self.config_mgr.get("cookies_browser", ""))
        self.cbo_cookies.setCurrentIndex(max(0, idx))
        self.cbo_cookies.currentIndexChanged.connect(self._on_cookie_mode_changed)
        grid.addWidget(lab("Đăng nhập (cookie)"), 3, 0)
        grid.addWidget(self.cbo_cookies, 3, 1)

        # Ô chọn tệp cookies.txt (chỉ hiện khi chọn "Tệp cookies.txt")
        self.cookie_file_row = QWidget()
        cfr = QHBoxLayout(self.cookie_file_row)
        cfr.setContentsMargins(0, 0, 0, 0)
        cfr.setSpacing(8)
        self.txt_cookie_file = QLineEdit(self.config_mgr.get("cookies_file", ""))
        self.txt_cookie_file.setPlaceholderText("Đường dẫn tới cookies.txt")
        self.txt_cookie_file.textChanged.connect(lambda t: self.config_mgr.set("cookies_file", t.strip()))
        btn_cookie_file = QPushButton("Chọn tệp")
        btn_cookie_file.setProperty("class", "btn-secondary")
        btn_cookie_file.clicked.connect(self._browse_cookie_file)
        attach_icon(btn_cookie_file, "folder")
        cfr.addWidget(self.txt_cookie_file, 1)
        cfr.addWidget(btn_cookie_file)
        grid.addWidget(self.cookie_file_row, 4, 1, 1, 3)
        self.cookie_file_row.setVisible(self.cbo_cookies.currentData() == "file")
        hint = QLabel("Dùng khi video cần đăng nhập (YouTube giới hạn tuổi, Facebook bạn bè, Instagram...). "
                      "Hãy đăng nhập sẵn trong trình duyệt. Firefox ổn định nhất; nếu Chrome/Edge báo lỗi, "
                      "hãy xuất cookies.txt rồi chọn Tệp cookies.txt.")
        hint.setProperty("class", "label-muted")
        hint.setStyleSheet("font-size: 11px;")
        hint.setWordWrap(True)
        grid.addWidget(hint, 3, 2, 1, 2)
        col.addWidget(card)

        # ---- 3. Nơi lưu + hành động ----
        col.addWidget(section_label("Lưu vào"))
        dest_row = QHBoxLayout()
        dest_row.setSpacing(8)
        default_dir = self.config_mgr.get("default_output_dir", str(Path.home() / "Downloads"))
        self.txt_dest = QLineEdit(default_dir)
        btn_browse_dest = QPushButton("Chọn thư mục")
        btn_browse_dest.setProperty("class", "btn-secondary")
        btn_browse_dest.clicked.connect(self._browse_dest)
        attach_icon(btn_browse_dest, "folder")
        dest_row.addWidget(self.txt_dest, 1)
        dest_row.addWidget(btn_browse_dest)
        col.addLayout(dest_row)

        action_row = QHBoxLayout()
        self.lbl_status = QLabel("")
        self.lbl_status.setProperty("class", "label-success")
        action_row.addWidget(self.lbl_status, 1)
        self.btn_submit = QPushButton("Thêm vào hàng đợi")
        self.btn_submit.setProperty("class", "btn-primary")
        self.btn_submit.setMinimumHeight(40)
        self.btn_submit.setMinimumWidth(190)
        self.btn_submit.setCursor(Qt.PointingHandCursor)
        self.btn_submit.clicked.connect(self._submit_to_queue)
        attach_icon(self.btn_submit, "plus", role="primary")
        action_row.addWidget(self.btn_submit)
        col.addLayout(action_row)

        lbl_disclaimer = QLabel("Ứng dụng chỉ cung cấp công cụ kỹ thuật. Bạn tự chịu trách nhiệm về bản quyền của video tải về.")
        lbl_disclaimer.setProperty("class", "label-muted")
        lbl_disclaimer.setStyleSheet("font-size: 11px;")
        lbl_disclaimer.setWordWrap(True)
        col.addWidget(lbl_disclaimer)
        col.addStretch(1)

        scroll.setWidget(outer)
        main_layout.addWidget(scroll)

    def _populate_video_qualities(self):
        self.cbo_quality.clear()
        self.cbo_quality.addItem("Cao nhất có thể", "best")
        self.cbo_quality.addItem("4K (2160p)", "4K")
        self.cbo_quality.addItem("Full HD (1080p)", "1080p")
        self.cbo_quality.addItem("HD (720p)", "720p")
        self.cbo_quality.addItem("SD (480p)", "480p")
        self.cbo_quality.setCurrentIndex(2)

    def _populate_audio_qualities(self):
        self.cbo_quality.clear()
        self.cbo_quality.addItem("MP3 (phổ biến nhất)", "mp3")
        self.cbo_quality.addItem("M4A (AAC)", "m4a")
        self.cbo_quality.addItem("WAV (không nén)", "wav")

    def _on_type_changed(self):
        if self.rad_video.isChecked():
            self._populate_video_qualities()
            self.lbl_quality.setText("Chất lượng")
            self.chk_subtitles.setEnabled(True)
        else:
            self._populate_audio_qualities()
            self.lbl_quality.setText("Định dạng")
            self.chk_subtitles.setEnabled(False)

    def _cookie_args(self):
        """(trình duyệt, tệp) đang chọn; mỗi lần chỉ dùng một cách."""
        mode = self.cbo_cookies.currentData() or ""
        if mode == "file":
            return "", self.txt_cookie_file.text().strip()
        return mode, ""

    def _on_cookie_mode_changed(self, _=None):
        mode = self.cbo_cookies.currentData() or ""
        self.config_mgr.set("cookies_browser", mode)
        self.cookie_file_row.setVisible(mode == "file")

    def _browse_cookie_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Chọn tệp cookies.txt", "", "Cookies (*.txt);;Tất cả (*.*)")
        if path:
            self.txt_cookie_file.setText(path)

    def _browse_dest(self):
        folder = QFileDialog.getExistingDirectory(self, "Chọn Thư Mục Lưu Video", self.txt_dest.text())
        if folder:
            self.txt_dest.setText(folder)

    def _paste_clipboard(self):
        clipboard = QApplication.clipboard()
        text = clipboard.text().strip()
        if text:
            self.txt_url.setText(text)

    def _init_clipboard_monitor(self):
        clipboard = QApplication.clipboard()
        clipboard.dataChanged.connect(self._on_clipboard_changed)

    def _on_clipboard_changed(self):
        if not self.chk_clipboard.isChecked():
            return

        text = QApplication.clipboard().text().strip()
        if not text or text == self.last_clipboard_url:
            return

        video_pattern = r'^(https?://)?(www\.)?(youtube\.com|youtu\.be|tiktok\.com|facebook\.com|fb\.watch|douyin\.com|instagram\.com|bilibili\.com)/.+'
        if re.match(video_pattern, text, re.IGNORECASE):
            self.last_clipboard_url = text
            self.txt_url.setText(text)
            self._inspect_video()

    def _on_url_text_changed(self, text: str):
        url = text.strip()
        if not url:
            self.lbl_video_title.setText("Chưa có thông tin video")
            self.lbl_video_meta.setText("Dán liên kết rồi bấm Đọc thông tin để xem thời lượng và độ phân giải tối đa.")
            self.lbl_dedup_warning.setVisible(False)
            self.current_video_info = None
        else:
            # Kiểm tra xem link đã từng được tải chưa
            if self.db.is_url_downloaded(url):
                self.lbl_dedup_warning.setText("Link này đã được bạn tải thành công trước đó trong lịch sử.")
                self.lbl_dedup_warning.setVisible(True)
            else:
                self.lbl_dedup_warning.setVisible(False)

    def _inspect_video(self):
        url = self.txt_url.text().strip()
        if not url:
            return

        self.btn_inspect.setEnabled(False)
        self.lbl_video_title.setText("Đang đọc thông tin...")

        proxy = self.config_mgr.get("proxy", "")
        self.info_worker = InfoExtractorWorker(
            url, proxy=proxy, cookies_browser=self._cookie_args()[0], cookies_file=self._cookie_args()[1])
        self.info_worker.info_ready.connect(self._on_info_ready)
        self.info_worker.error_occurred.connect(self._on_info_error)
        self.info_worker.start()

    def _on_info_ready(self, info: dict):
        self.btn_inspect.setEnabled(True)
        self.current_video_info = info
        if info.get('is_playlist'):
            self.lbl_video_title.setText(f"Danh sách phát: {info.get('title')} ({info.get('count')} video)")
            self.lbl_video_meta.setText("Tích 'Tải cả playlist' bên dưới nếu muốn tải tất cả video.")
            self.chk_playlist.setChecked(True)
        else:
            self.lbl_video_title.setText(f"{info.get('title')}")
            max_h = info.get("max_height") or 0
            res = f"  |  Tối đa: {max_h}p" if max_h else ""
            self.lbl_video_meta.setText(
                f"Thời lượng: {info.get('duration_str')}  |  Kênh: {info.get('uploader')}{res}")

    def _on_info_error(self, err: str):
        self.btn_inspect.setEnabled(True)
        self.current_video_info = None
        short = (err or "").strip().splitlines()[-1][:200] if err else ""
        self.lbl_video_title.setText("Không đọc được thông tin video")
        self.lbl_video_meta.setText(
            f"{short}\nBạn vẫn có thể bấm Thêm vào hàng đợi. Nếu lỗi xác minh bot, hãy chọn Cookie trình duyệt.")

    def _submit_to_queue(self):
        output_dir = self.txt_dest.text().strip()
        if not output_dir or not os.path.exists(output_dir):
            QMessageBox.warning(self, "Lỗi", "Vui lòng chọn thư mục lưu hợp lệ!")
            return

        urls = []
        is_playlist = False
        if self.tabs.currentIndex() == 0:
            single_url = self.txt_url.text().strip()
            if not single_url:
                QMessageBox.warning(self, "Lỗi", "Vui lòng nhập đường link video!")
                return
            urls = [single_url]
            is_playlist = self.chk_playlist.isChecked()
        else:
            batch_text = self.txt_batch_urls.toPlainText().strip()
            if not batch_text:
                QMessageBox.warning(self, "Lỗi", "Vui lòng nhập danh sách link hàng loạt!")
                return
            urls = [line.strip() for line in batch_text.splitlines() if line.strip()]

        bad = [u for u in urls if not re.match(r"^https?://\S+$", u, re.IGNORECASE)]
        if bad:
            QMessageBox.warning(self, "Link không hợp lệ",
                                "Các dòng sau không phải đường link http(s):\n\n" + "\n".join(bad[:5]))
            return

        audio_only = self.rad_audio.isChecked()
        quality_or_format = self.cbo_quality.currentData()
        quality = quality_or_format if not audio_only else "1080p"
        audio_format = quality_or_format if audio_only else "mp3"
        download_subs = self.chk_subtitles.isChecked()
        limit_rate = self.cbo_speed_limit.currentData()
        proxy = self.config_mgr.get("proxy", "")
        cookies_browser, cookies_file = self._cookie_args()
        if self.cbo_cookies.currentData() == "file" and not os.path.isfile(cookies_file):
            QMessageBox.warning(self, "Thiếu tệp cookie", "Hãy chọn tệp cookies.txt hợp lệ, hoặc đổi sang Không dùng.")
            return

        submitted_count = 0
        for idx, url in enumerate(urls, 1):
            title = self.current_video_info.get("title", f"Video_{idx}") if (self.current_video_info and len(urls) == 1) else f"Video_{idx}"
            clean_title = clean_unicode_filename(title)
            ext = audio_format if audio_only else "mp4"
            expected_out = os.path.join(output_dir, f"{clean_title}.{ext}")

            job = Job(
                module_id="downloader",
                name=f"Download: {title[:40]}",
                output_path=expected_out,
                params={
                    "url": url,
                    "title": title,
                    "output_dir": output_dir,
                    "quality": quality,
                    "audio_only": audio_only,
                    "audio_format": audio_format,
                    "download_subs": download_subs,
                    "is_playlist": is_playlist,
                    "limit_rate": limit_rate,
                    "proxy": proxy,
                    "cookies_browser": cookies_browser,
                    "cookies_file": cookies_file
                }
            )
            self.bridge.submit_job(job)
            submitted_count += 1

        QMessageBox.information(
            self, "Thành Công",
            f"Đã thêm thành công {submitted_count} tác vụ tải vào Hàng Đợi (Job Queue)!\nBạn có thể theo dõi tiến độ ở bảng bên dưới."
        )
        if self.tabs.currentIndex() == 0:
            self.txt_url.clear()
        else:
            self.txt_batch_urls.clear()
