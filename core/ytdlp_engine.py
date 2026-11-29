"""
yt-dlp Engine Core Module
Quản lý logic tải video từ YouTube, TikTok, Facebook, Douyin, Bilibili...:
- Chuẩn hóa tên tiếng Việt (clean_filename)
- Trích xuất metadata (tiêu đề, thời lượng, kênh) qua yt-dlp.exe -J (KHÔNG cần pip yt_dlp)
- Xây dựng danh sách tham số CLI cho yt-dlp.exe
TUYỆT ĐỐI KHÔNG IMPORT PYSIDE6.

Lưu ý chất lượng (đã kiểm chứng thực tế):
- KHÔNG ép `--extractor-args youtube:player_client=ios,android,web`: client ios/android
  hiện chỉ trả về format 360p -> mọi lựa chọn 720p/1080p/4K đều tụt về 360p.
- Chọn format bằng `-f bv*+ba/b` + `-S res:<H>,...` thay vì lọc `[ext=mp4]`,
  vì 1440p/4K của YouTube nằm ở VP9/AV1 (không phải avc1 mp4) nên lọc ext sẽ kẹt ở 1080p.
"""

import json
import os
import subprocess
from typing import Dict, Any, List

from core.system import get_binary_path, clean_unicode_filename, get_subprocess_kwargs
from core.logger import get_logger

# Trần độ phân giải theo lựa chọn của người dùng (None = cao nhất có thể)
QUALITY_HEIGHT = {"best": None, "4K": 2160, "1080p": 1080, "720p": 720, "480p": 480}

# Trình duyệt hợp lệ cho --cookies-from-browser
COOKIE_BROWSERS = ("chrome", "edge", "firefox", "brave", "opera", "chromium", "vivaldi")


def clean_filename(filename: str) -> str:
    """Tương thích ngược với hàm clean_filename từ Download_video_tu_Youtube/Desktop."""
    return clean_unicode_filename(filename)


def _ytdlp_base_cmd() -> List[str]:
    """Lệnh gốc chạy yt-dlp (exe độc lập, fallback python -m yt_dlp)."""
    import sys
    exe = get_binary_path("yt-dlp")
    if os.path.exists(exe):
        return [exe]
    return [sys.executable, "-m", "yt_dlp"]


def _is_youtube(url: str) -> bool:
    u = url.lower()
    return "youtube.com" in u or "youtu.be" in u


def _is_tiktok(url: str) -> bool:
    u = url.lower()
    return "tiktok.com" in u or "douyin.com" in u


class YtDlpEngine:

    @staticmethod
    def _network_args(proxy: str = "", cookies_browser: str = "", cookies_file: str = "") -> List[str]:
        args = ["--no-warnings", "--socket-timeout", "30", "--retries", "10"]
        if proxy and proxy.strip():
            args += ["--proxy", proxy.strip()]
        # Tệp cookies.txt (xuất từ trình duyệt) được ưu tiên hơn đọc trực tiếp từ trình duyệt
        if cookies_file and os.path.isfile(cookies_file.strip()):
            args += ["--cookies", cookies_file.strip()]
        elif cookies_browser and cookies_browser.strip().lower() in COOKIE_BROWSERS:
            args += ["--cookies-from-browser", cookies_browser.strip().lower()]
        return args

    @staticmethod
    def extract_info(url: str, is_playlist: bool = False, proxy: str = "",
                     cookies_browser: str = "", cookies_file: str = "") -> Dict[str, Any]:
        """
        Lấy nhanh metadata của video / playlist (không tải file) bằng `yt-dlp -J`.
        Ném RuntimeError kèm thông báo lỗi gốc của yt-dlp nếu thất bại.
        """
        cmd = _ytdlp_base_cmd() + YtDlpEngine._network_args(proxy, cookies_browser, cookies_file) + ["-J"]
        cmd += ["--flat-playlist", "--yes-playlist"] if is_playlist else ["--no-playlist"]
        cmd.append(url)

        try:
            proc = subprocess.run(
                cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=60, **get_subprocess_kwargs()
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("Hết thời gian chờ khi đọc thông tin video (60s). Kiểm tra mạng/proxy.")

        if proc.returncode != 0 or not proc.stdout.strip():
            err_lines = [l for l in proc.stderr.strip().splitlines() if l.strip()]
            raise RuntimeError(err_lines[-1] if err_lines else "Không thể lấy dữ liệu từ đường link này.")

        try:
            info = json.loads(proc.stdout)
        except json.JSONDecodeError:
            raise RuntimeError("yt-dlp trả về dữ liệu không hợp lệ.")
        return YtDlpEngine.parse_info(info, url)

    @staticmethod
    def parse_info(info: Dict[str, Any], url: str = "") -> Dict[str, Any]:
        """Chuẩn hóa JSON của yt-dlp thành dict gọn cho UI."""
        if info.get("_type") == "playlist" or "entries" in info:
            entries = [e for e in (info.get("entries") or []) if e]
            return {
                "is_playlist": True,
                "title": info.get("title") or "Danh sách phát",
                "count": len(entries),
                "entries": [
                    {
                        "title": e.get("title") or "Unknown",
                        "url": e.get("url") or e.get("webpage_url") or
                               (f"https://www.youtube.com/watch?v={e.get('id')}" if e.get("id") else ""),
                        "duration": e.get("duration") or 0,
                    } for e in entries
                ],
            }

        duration = info.get("duration") or 0
        duration_str = (
            f"{int(duration // 3600):02d}:{int(duration % 3600 // 60):02d}:{int(duration % 60):02d}"
            if duration >= 3600 else f"{int(duration // 60):02d}:{int(duration % 60):02d}"
        ) if duration else "Trực tiếp / Không rõ"

        heights = sorted({f.get("height") for f in info.get("formats", [])
                          if f.get("height") and f.get("vcodec") != "none"})
        return {
            "is_playlist": False,
            "id": info.get("id", ""),
            "title": info.get("title") or "Không có tiêu đề",
            "uploader": info.get("uploader") or info.get("channel") or "Không rõ",
            "duration": duration,
            "duration_str": duration_str,
            "thumbnail": info.get("thumbnail", ""),
            "webpage_url": info.get("webpage_url", url),
            "max_height": heights[-1] if heights else 0,
            "heights": heights,
        }

    @staticmethod
    def build_format_args(url: str, quality: str = "1080p") -> List[str]:
        """Tham số chọn format video. Xem ghi chú đầu file về lý do thiết kế."""
        if _is_tiktok(url):
            # TikTok/Douyin: luồng progressive mp4 (không cần ghép), tránh bản có logo
            return ["-f", "best[ext=mp4]/bestvideo+bestaudio/best", "--merge-output-format", "mp4"]

        height = QUALITY_HEIGHT.get(quality, 1080)
        res = f"res:{height}" if height else "res"
        # Cùng độ phân giải: ưu tiên fps cao, rồi h264/aac (phát được trên mọi máy), rồi codec khác.
        sort = f"{res},fps,vcodec:h264,acodec:m4a"
        return ["-f", "bv*+ba/b", "-S", sort, "--merge-output-format", "mp4"]

    @staticmethod
    def build_cli_arguments(
        url: str,
        output_dir: str,
        quality: str = "1080p",
        audio_only: bool = False,
        audio_format: str = "mp3",
        download_subs: bool = False,
        is_playlist: bool = False,
        limit_rate: str = "",
        proxy: str = "",
        cookies_browser: str = "",
        cookies_file: str = "",
    ) -> List[str]:
        """Xây dựng danh sách cờ dòng lệnh cho yt-dlp.exe chạy độc lập."""
        args = YtDlpEngine._network_args(proxy, cookies_browser, cookies_file) + [
            "--fragment-retries", "10",
            "--file-access-retries", "3",
            "--concurrent-fragments", "5",
            "--buffer-size", "16M",
            "--windows-filenames",
            "--trim-filenames", "150",
        ]

        if _is_youtube(url):
            args.extend(["--http-chunk-size", "10M"])

        # aria2c (đa kết nối) nếu có. Chỉ áp dụng cho HTTP(S) thường; HLS/DASH fragment vẫn do yt-dlp xử lý.
        aria2c_bin = get_binary_path("aria2c")
        if os.path.exists(aria2c_bin):
            args.extend([
                "--downloader", f"http,https:{aria2c_bin}",
                "--downloader-args", "aria2c:-s 8 -x 8 -k 1M -j 8",
            ])

        args.append("--yes-playlist" if is_playlist else "--no-playlist")

        if limit_rate and limit_rate.strip():
            args.extend(["--limit-rate", limit_rate.strip()])

        # Playlist: gom vào thư mục con theo tên playlist, đánh số thứ tự
        if is_playlist:
            tmpl = "%(playlist_title|Playlist)s/%(playlist_index)03d - %(title)s.%(ext)s"
        else:
            tmpl = "%(title)s.%(ext)s"
        args.extend(["-o", os.path.join(output_dir, tmpl)])

        if audio_only:
            args.extend(["-f", "ba/b", "-x", "--audio-format", audio_format, "--audio-quality", "0"])
        else:
            args.extend(YtDlpEngine.build_format_args(url, quality))

        if download_subs and not audio_only:
            args.extend(["--write-subs", "--write-auto-subs", "--sub-langs", "vi,en", "--convert-subs", "srt"])

        args.append(url)
        return args
