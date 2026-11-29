"""
Downloader Module (Module 1) - Phase 2 Implementation
Trình tải video đa năng yt-dlp qua subprocess CLI độc lập:
- Kế thừa BaseModule để cắm vào Shell UI và Job Queue
- Chạy yt-dlp.exe với cờ CREATE_NO_WINDOW và tiến trình độc lập
- Báo cáo % tiến độ, tốc độ (MB/s, KB/s) và ETA thời gian thực
- Tự động lưu link đã tải vào SQLite để chống tải trùng lặp
- Tiêu diệt sạch cây tiến trình khi người dùng hủy bằng kill_process_tree()
"""

import os
from typing import Dict, Any, Tuple, Optional
from PySide6.QtWidgets import QWidget
from modules.base_module import BaseModule
from core.system import check_disk_space
from core.ytdlp_engine import YtDlpEngine
from core.ytdlp_runner import YtDlpRunner
from core.database import HistoryDB
from core.job_queue.job_model import Job
from ui.views.downloader_view import DownloaderView


class DownloaderModule(BaseModule):
    @property
    def module_id(self) -> str:
        return "downloader"

    @property
    def display_name(self) -> str:
        return "Tải video"

    @property
    def icon(self) -> str:
        return ""

    @property
    def description(self) -> str:
        return "Tải video 4K/1080p, tách nhạc MP3, tải batch, playlist, phụ đề từ YouTube/TikTok/Facebook."

    def create_widget(self, parent: Optional[QWidget], bridge: Any) -> QWidget:
        return DownloaderView(bridge, parent)

    @staticmethod
    def _installed_browsers() -> list:
        """Trình duyệt có hồ sơ trên máy. Firefox đọc được cả khi đang mở nên xếp đầu."""
        la = os.environ.get("LOCALAPPDATA", "")
        ap = os.environ.get("APPDATA", "")
        probes = [
            ("firefox", os.path.join(ap, "Mozilla", "Firefox", "Profiles")),
            ("edge", os.path.join(la, "Microsoft", "Edge", "User Data")),
            ("chrome", os.path.join(la, "Google", "Chrome", "User Data")),
            ("brave", os.path.join(la, "BraveSoftware", "Brave-Browser", "User Data")),
        ]
        return [name for name, path in probes if path and os.path.isdir(path)]

    @staticmethod
    def _cookie_attempts(selected: str, has_cookie_file: bool) -> list:
        """
        Thứ tự ưu tiên ("" = không cookie):
          - Có cookies.txt  -> chỉ dùng nó (ổn định nhất).
          - Đã chọn trình duyệt -> trình duyệt đó, rồi không cookie, rồi các trình duyệt còn lại.
          - Mặc định -> không cookie (nhanh, không đụng trình duyệt), lỗi đăng nhập/bot mới thử cookie.
        """
        if has_cookie_file:
            return [""]
        installed = DownloaderModule._installed_browsers()
        selected = (selected or "").strip().lower()
        order = []
        if selected:
            order.append(selected)
        order.append("")
        order += [b for b in installed if b != selected]
        return order

    @staticmethod
    def _is_cookie_or_auth_error(message: str) -> bool:
        m = (message or "").lower()
        keys = ("cookie", "dpapi", "sign in", "log in", "login", "not a bot", "confirm your age",
                "age-restricted", "age restricted", "private video", "members-only", "members only",
                "authentication", "http error 403", "403: forbidden", "http error 429")
        return any(k in m for k in keys)

    def validate_params(self,params: Dict[str, Any]) -> Tuple[bool, str]:
        url = params.get("url")
        if not url or not url.strip():
            return False, "Thiếu đường dẫn URL video."

        output_dir = params.get("output_dir")
        if not output_dir or not os.path.exists(output_dir):
            return False, f"Thư mục lưu không tồn tại: {output_dir}"

        # Tiền kiểm tra dung lượng ổ đĩa tối thiểu 2GB
        has_space, free_bytes, _ = check_disk_space(output_dir, min_free_gb=2.0)
        if not has_space:
            avail_mb = free_bytes // (1024 * 1024)
            return False, f"Ổ đĩa lưu không đủ dung lượng trống ({avail_mb} MB khả dụng, yêu cầu tối thiểu 2 GB để tải video)."

        return True, ""

    def execute_job(
        self,
        job: Job,
        progress_callback: Any,
        log_callback: Any,
        cancel_event: Any,
        pause_event: Any
    ) -> Tuple[bool, str, str]:
        """
        Thực thi tải video bằng YtDlpRunner (CLI subprocess mode).
        Hàm này chạy hoàn toàn trên worker thread của Job Queue.
        """
        p = job.params
        url = p.get("url", "").strip()
        output_dir = p.get("output_dir", "")
        quality = p.get("quality", "1080p")
        audio_only = p.get("audio_only", False)
        audio_format = p.get("audio_format", "mp3")
        download_subs = p.get("download_subs", False)
        is_playlist = p.get("is_playlist", False)
        limit_rate = p.get("limit_rate", "")
        proxy = p.get("proxy", "")
        cookies_browser = p.get("cookies_browser", "")
        cookies_file = p.get("cookies_file", "")
        title = p.get("title", "Video")

        log_callback(f"Bắt đầu tải link: {url}")

        # Tiền kiểm tra dung lượng ổ đĩa trước khi khởi động tải
        has_space, free_bytes, _ = check_disk_space(output_dir, min_free_gb=2.0)
        if not has_space:
            avail_mb = free_bytes // (1024 * 1024)
            err_msg = f"Ổ đĩa lưu không đủ dung lượng trống ({avail_mb} MB khả dụng, yêu cầu tối thiểu 2 GB)."
            log_callback(f"[ERROR] {err_msg}")
            return False, "", err_msg

        # Xây dựng tham số CLI cho yt-dlp.exe
        def _run(browser: str):
            cli_args = YtDlpEngine.build_cli_arguments(
                url=url,
                output_dir=output_dir,
                quality=quality,
                audio_only=audio_only,
                audio_format=audio_format,
                download_subs=download_subs,
                is_playlist=is_playlist,
                limit_rate=limit_rate,
                proxy=proxy,
                cookies_browser=browser,
                cookies_file=cookies_file
            )
            r = YtDlpRunner(cmd_args=cli_args, output_dir=output_dir)
            job._runner_handle = r
            ok, msg = r.run(on_progress=progress_callback, on_log=log_callback)
            return r, ok, msg

        # Tự động chọn nguồn cookie: lần lượt thử cho tới khi tải được.
        # Người dùng không cần đóng trình duyệt hay cấu hình gì.
        attempts = self._cookie_attempts(cookies_browser, bool(cookies_file))
        runner, success, message = None, False, ""
        for i, browser in enumerate(attempts):
            runner, success, message = _run(browser)
            if success or cancel_event.is_set() or i == len(attempts) - 1:
                break
            if not self._is_cookie_or_auth_error(message):
                break  # lỗi khác (mạng, link hỏng...) -> đổi cookie cũng vô ích
            nxt = attempts[i + 1]
            log_callback(
                f"[WARN] {('Cookie ' + browser) if browser else 'Tải không cookie'} không dùng được "
                f"-> tự thử {('cookie ' + nxt) if nxt else 'không cookie'}..."
            )

        if success:
            log_callback(f"[SUCCESS] Tải hoàn tất và lưu vào thư mục: {output_dir}")
            # Ghi nhận vào SQLite để chống tải trùng lặp
            try:
                HistoryDB.get_instance().record_downloaded_url(url=url, title=title)
            except Exception:
                pass
            # Trả về file thật để nút "Mở thư mục" trong hàng đợi hoạt động đúng
            return True, runner.final_file or output_dir, ""
        else:
            return False, "", message
