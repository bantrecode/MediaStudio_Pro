"""
yt-dlp Runner Core Module (CLI Subprocess Mode)
Chạy yt-dlp dưới dạng tiến trình độc lập (yt-dlp.exe) qua subprocess:
- Ưu tiên: %APPDATA%\\MediaStudio\\bin\\yt-dlp.exe (bản cập nhật mới nhất)
  -> assets/bin/yt-dlp.exe (bản đóng gói offline)
  -> PATH hệ thống
- Tự động liên kết --ffmpeg-location tới ffmpeg của app
- Hỗ trợ hủy sạch cây tiến trình bằng psutil (kill_process_tree)
- Parse tiến độ chuẩn xác qua stdout UTF-8 (encoding="utf-8", errors="replace")
- Hỗ trợ tải và tự động cập nhật bản yt-dlp mới nhất từ GitHub
TUYỆT ĐỐI KHÔNG IMPORT PYSIDE6.
"""

import os
import sys
import json
import re
import threading
import time
import urllib.request
import urllib.error
import subprocess
from typing import Dict, Any, List, Optional, Callable, Tuple
from core.system import (
    get_binary_path, get_custom_bin_dir, get_subprocess_kwargs,
    clean_unicode_filename, kill_process_tree,
    suspend_process_tree, resume_process_tree
)
from core.logger import get_logger


YTDLP_LATEST_PAGE = "https://github.com/yt-dlp/yt-dlp/releases/latest"
YTDLP_DOWNLOAD_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"


class YtDlpRunner:
    """Quản lý việc chạy yt-dlp.exe độc lập và cập nhật nhị phân."""

    def __init__(self, cmd_args: List[str], output_dir: Optional[str] = None):
        self.cmd_args = cmd_args
        self.output_dir = output_dir
        self.process: Optional[subprocess.Popen] = None
        self.is_cancelled = False
        # File do CHÍNH job này tạo ra (để hủy không xóa nhầm file của job chạy song song)
        self.own_files: List[str] = []
        self.final_file: str = ""

    _DEST_RE = re.compile(r'^\[(?:download|ExtractAudio|SubtitlesConvertor|Merger|VideoRemuxer)\]\s+Destination:\s+(?P<p>.+)$')
    _MERGE_RE = re.compile(r'^\[Merger\]\s+Merging formats into\s+"(?P<p>.+)"$')
    _DONE_RE = re.compile(r'^\[download\]\s+(?P<p>.+?)\s+has already been downloaded$')

    def _track_output_line(self, line: str):
        """Ghi nhận đường dẫn file từ log yt-dlp."""
        for rx in (self._MERGE_RE, self._DEST_RE, self._DONE_RE):
            m = rx.match(line)
            if m:
                path = m.group("p").strip()
                if path not in self.own_files:
                    self.own_files.append(path)
                if not path.lower().endswith((".srt", ".vtt", ".part", ".ytdl")):
                    self.final_file = path
                return

    def cleanup_partial_files(self):
        """Dọn các file dở dang (.part/.ytdl/.temp) CHỈ của job này (không đụng job khác)."""
        logger = get_logger()
        for path in list(self.own_files):
            # Gồm cả file rời trước khi ghép: "<tên>.f137.mp4" -> "<tên>.f137.mp4.part"
            for fpath in (path + ".part", path + ".ytdl", path + ".temp"):
                try:
                    if os.path.isfile(fpath):
                        os.remove(fpath)
                        logger.info(f"Đã dọn dẹp file tạm: {os.path.basename(fpath)}")
                except Exception as ex:
                    logger.warning(f"Không thể xóa file tạm {fpath}: {ex}")

    def _resolve_final_file(self):
        """Nếu đường dẫn bắt từ log không tồn tại, lấy file media mới nhất do lần chạy này tạo ra."""
        if self.final_file and os.path.exists(self.final_file):
            return
        self.final_file = ""
        if not self.output_dir or not os.path.isdir(self.output_dir):
            return
        start = getattr(self, "_start_ts", 0) - 2
        best, best_t = "", 0.0
        for root, _, files in os.walk(self.output_dir):
            for f in files:
                if f.lower().endswith((".part", ".ytdl", ".temp", ".srt", ".vtt", ".json", ".jpg", ".webp")):
                    continue
                fp = os.path.join(root, f)
                try:
                    t = os.path.getmtime(fp)
                except OSError:
                    continue
                if t >= start and t > best_t:
                    best, best_t = fp, t
        self.final_file = best

    def pause(self):
        """Đóng băng cả cây tiến trình yt-dlp (+ ffmpeg/aria2c con)."""
        if self.process and self.process.poll() is None:
            suspend_process_tree(self.process.pid)

    def resume(self):
        if self.process and self.process.poll() is None:
            resume_process_tree(self.process.pid)

    def cancel(self):
        """Hủy toàn bộ cây tiến trình yt-dlp ngay lập tức và dọn dẹp file dở dang."""
        self.is_cancelled = True
        logger = get_logger()
        logger.info("Đang hủy tiến trình yt-dlp...")
        if self.process and self.process.poll() is None:
            kill_process_tree(self.process.pid)
        self.cleanup_partial_files()

    def run(
        self,
        on_progress: Optional[Callable[[int, str, str], None]] = None,
        on_log: Optional[Callable[[str], None]] = None
    ) -> Tuple[bool, str]:
        """
        Thực thi yt-dlp qua subprocess với cờ CREATE_NO_WINDOW và encoding UTF-8 an toàn.
        """
        logger = get_logger()
        ytdlp_bin = get_binary_path("yt-dlp")
        ffmpeg_bin = get_binary_path("ffmpeg")

        # Kiểm tra nhị phân yt-dlp.exe, nếu chưa có thì fallback sang sys.executable -m yt_dlp
        if os.path.exists(ytdlp_bin):
            base_cmd = [ytdlp_bin]
        else:
            base_cmd = [sys.executable, "-m", "yt_dlp"]

        # Cấu hình lệnh đầy đủ
        full_cmd = base_cmd + [
            "--ffmpeg-location", ffmpeg_bin,
            "--newline",
            "--progress-template", "download:[PROGRESS]:%(progress._percent_str)s|%(progress._speed_str)s|%(progress._eta_str)s",
        ] + self.cmd_args

        if on_log:
            on_log(f"Khởi chạy yt-dlp: {ytdlp_bin} (với ffmpeg: {ffmpeg_bin})")

        try:
            self.process = subprocess.Popen(
                full_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                # Ép yt-dlp.exe xuất UTF-8, nếu không tên file có dấu bị hỏng khi đọc qua pipe
                env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
                **get_subprocess_kwargs()
            )
            self._start_ts = time.time()
        except Exception as e:
            err = f"Không thể khởi động yt-dlp: {e}"
            logger.error(err)
            if on_log:
                on_log(f"[ERROR] {err}")
            return False, err

        stderr_lines: List[str] = []

        def _drain_stderr():
            try:
                for s_line in iter(self.process.stderr.readline, ""):
                    if not s_line:
                        break
                    clean_s = s_line.strip()
                    if clean_s:
                        stderr_lines.append(clean_s)
                        if len(stderr_lines) > 200:
                            stderr_lines.pop(0)
            except Exception:
                pass

        stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
        stderr_thread.start()

        # Đọc stdout thời gian thực
        try:
            for line in iter(self.process.stdout.readline, ""):
                if self.is_cancelled:
                    break

                line_str = line.strip()
                self._track_output_line(line_str)

                # Bắt mẫu progress template
                if "[PROGRESS]:" in line_str:
                    try:
                        payload = line_str.split("[PROGRESS]:", 1)[1]
                        parts = payload.split("|")
                        if len(parts) >= 3:
                            pct_raw, speed_raw, eta_raw = parts[0].strip(), parts[1].strip(), parts[2].strip()
                            # Xóa ký tự % và khoảng trắng
                            pct_num = re.sub(r'[^0-9.]', '', pct_raw)
                            pct_int = int(float(pct_num)) if pct_num else 0
                            if on_progress:
                                on_progress(pct_int, speed_raw or "--", eta_raw or "--:--")
                    except Exception:
                        pass
                # Bắt mẫu tiến độ của bộ tải đa kết nối aria2c: [#66be53 1.2MiB/10MiB(12%) CN:8 DL:1.3MiB ETA:6s]
                elif "[#" in line_str and "CN:" in line_str and "DL:" in line_str:
                    try:
                        aria2_m = re.search(r'\((?P<pct>\d+)%\).*?DL:(?P<speed>[^\s\]]+)(?:.*?ETA:(?P<eta>[^\s\]]+))?', line_str)
                        if aria2_m and on_progress:
                            pct_int = int(aria2_m.group("pct"))
                            speed_val = aria2_m.group("speed") or "--"
                            eta_val = aria2_m.group("eta") or "--:--"
                            on_progress(pct_int, speed_val, eta_val)
                    except Exception:
                        pass
                elif on_log and line_str:
                    # Ghi log các dòng thông báo của yt-dlp
                    if not line_str.startswith("[download]"):
                        on_log(line_str)
        finally:
            self.process.wait()
            stderr_thread.join(timeout=2.0)

        if self.is_cancelled:
            self.cleanup_partial_files()
            return False, "Tác vụ tải đã bị hủy bởi người dùng."

        if self.process.returncode != 0:
            stderr_out = "\n".join(stderr_lines).strip()
            logger.error(f"yt-dlp lỗi ({self.process.returncode}): {stderr_out}")
            if on_log:
                on_log(f"[ERROR] yt-dlp: {stderr_out[-300:]}")
            # Giữ lại file .part để "Thử lại" có thể tải tiếp (resume) thay vì tải lại từ đầu.
            return False, YtDlpRunner.friendly_error(stderr_out)

        self._resolve_final_file()
        if on_progress:
            on_progress(100, "Hoàn tất", "00:00")
        if on_log:
            on_log("[SUCCESS] Tải video thành công!")
        return True, "Thành công"

    @staticmethod
    def friendly_error(stderr_text: str) -> str:
        """Rút gọn stderr của yt-dlp thành thông báo + gợi ý cách xử lý cho người dùng."""
        lines = [l.strip() for l in stderr_text.splitlines() if l.strip()]
        err = next((l for l in reversed(lines) if l.startswith("ERROR")), lines[-1] if lines else "")
        low = err.lower()
        hints = [
            ("not a bot", "YouTube yêu cầu xác minh. Hãy chọn 'Cookie trình duyệt' (Chrome/Edge/Firefox) đã đăng nhập YouTube rồi thử lại."),
            ("sign in", "Video cần đăng nhập (giới hạn tuổi/riêng tư). Chọn 'Cookie trình duyệt' đã đăng nhập rồi thử lại."),
            ("private video", "Video ở chế độ riêng tư."),
            ("unavailable", "Video không khả dụng (bị xóa hoặc chặn ở khu vực của bạn)."),
            ("429", "Bị giới hạn tần suất (HTTP 429). Hãy đợi vài phút hoặc dùng Cookie trình duyệt/Proxy."),
            ("403", "Máy chủ từ chối (HTTP 403). Thử cập nhật yt-dlp (Cài đặt) hoặc dùng Cookie trình duyệt."),
            ("unable to extract", "yt-dlp đã cũ so với website. Vào Cài đặt > Cập nhật yt-dlp rồi thử lại."),
            ("ffmpeg", "Thiếu hoặc lỗi FFmpeg khi ghép video/audio."),
            ("no space", "Ổ đĩa đã đầy."),
            ("timed out", "Hết thời gian chờ mạng. Kiểm tra kết nối/proxy."),
        ]
        for key, hint in hints:
            if key in low:
                return f"{hint} ({err[:160]})"
        return err[:300] or "Lỗi tải video."

    @staticmethod
    def get_local_version() -> str:
        """Phiên bản yt-dlp đang dùng (vd '2026.10.26'), rỗng nếu không chạy được."""
        exe = get_binary_path("yt-dlp")
        if not os.path.exists(exe):
            return ""
        try:
            out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20,
                                 **get_subprocess_kwargs())
            return out.stdout.strip()
        except Exception:
            return ""

    @staticmethod
    def check_latest_version() -> Tuple[bool, str, str]:
        """
        Lấy tag phiên bản mới nhất: (success, tag_name, download_url).
        Dùng redirect của github.com/.../releases/latest thay cho api.github.com
        (API ẩn danh bị giới hạn 60 req/giờ và trả 403 'rate limit exceeded').
        """
        class _NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None

        opener = urllib.request.build_opener(_NoRedirect)
        req = urllib.request.Request(YTDLP_LATEST_PAGE, headers={"User-Agent": "MediaStudio-Updater"})
        try:
            try:
                resp = opener.open(req, timeout=10)
                location = resp.headers.get("Location", "")
            except urllib.error.HTTPError as e:   # 302 bị chặn redirect -> HTTPError
                location = e.headers.get("Location", "")
            tag = location.rstrip("/").rsplit("/", 1)[-1] if "/tag/" in location else ""
            if not tag:
                return False, "", ""
            return True, tag, YTDLP_DOWNLOAD_URL
        except Exception:
            return False, "", ""

    @staticmethod
    def is_update_available() -> Tuple[bool, str, str]:
        """(có_bản_mới, local, latest). Phiên bản yt-dlp dạng YYYY.MM.DD nên so sánh chuỗi/số được."""
        ok, latest, _ = YtDlpRunner.check_latest_version()
        local = YtDlpRunner.get_local_version()
        if not ok or not latest:
            return False, local, ""

        def _key(v: str):
            return tuple(int(x) for x in re.findall(r"\d+", v)[:4])
        try:
            return (not local) or _key(latest) > _key(local), local, latest
        except Exception:
            return False, local, latest

    @staticmethod
    def update_ytdlp_binary(log_callback: Optional[Callable[[str], None]] = None) -> Tuple[bool, str]:
        """
        Tải yt-dlp.exe mới nhất về thư mục bin trong APPDATA của app (ưu tiên hơn bản đóng gói).
        Tải qua link releases/latest/download (không qua API nên không bị 403 rate limit),
        kiểm tra file tải về chạy được rồi mới thay thế bản cũ.
        """
        logger = get_logger()

        def _log(msg: str, level: str = ""):
            logger.info(msg)
            if log_callback:
                log_callback(f"[{level}] {msg}" if level else msg)

        target_name = "yt-dlp.exe" if sys.platform == "win32" else "yt-dlp"
        bin_dir = get_custom_bin_dir()
        dest_file = bin_dir / target_name
        temp_dest = bin_dir / f"{target_name}.tmp"

        try:
            _log("Đang tải yt-dlp bản mới nhất từ GitHub...")
            temp_dest.unlink(missing_ok=True)
            req = urllib.request.Request(YTDLP_DOWNLOAD_URL, headers={"User-Agent": "MediaStudio-Updater"})
            with urllib.request.urlopen(req, timeout=60) as resp, open(temp_dest, "wb") as out_f:
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    out_f.write(chunk)

            # Xác minh file tải về hợp lệ trước khi thay thế (tránh ghi đè bằng file hỏng/cụt)
            if temp_dest.stat().st_size < 1_000_000:
                raise RuntimeError("File tải về quá nhỏ, có thể bị lỗi mạng.")
            chk = subprocess.run([str(temp_dest), "--version"], capture_output=True, text=True,
                                 timeout=30, **get_subprocess_kwargs())
            new_ver = chk.stdout.strip()
            if chk.returncode != 0 or not new_ver:
                raise RuntimeError("File yt-dlp tải về không chạy được.")

            try:
                temp_dest.replace(dest_file)
            except OSError:
                # Bản cũ đang bị khóa (đang chạy/antivirus quét): đổi tên rồi thay
                old_file = bin_dir / f"{target_name}.old"
                old_file.unlink(missing_ok=True)
                dest_file.rename(old_file)
                temp_dest.replace(dest_file)
                old_file.unlink(missing_ok=True)

            msg = f"Đã cập nhật yt-dlp lên phiên bản {new_ver}!"
            _log(msg, "SUCCESS")
            return True, msg

        except Exception as e:
            temp_dest.unlink(missing_ok=True)
            err = f"Lỗi khi cập nhật yt-dlp: {e}"
            logger.error(err)
            if log_callback:
                log_callback(f"[ERROR] {err}")
            return False, err
