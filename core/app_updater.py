"""
Tự cập nhật ứng dụng từ GitHub Releases.
- Kiểm tra bản mới qua redirect của /releases/latest (không dùng api.github.com nên không bị giới hạn 60 lần/giờ)
- Tải MediaStudio_Setup.exe, đối chiếu SHA-256 nếu bản phát hành có SHA256SUMS.txt
- Chạy bộ cài ở chế độ im lặng, cài đè và mở lại ứng dụng
TUYỆT ĐỐI KHÔNG IMPORT PYSIDE6.
"""

import hashlib
import os
import re
import subprocess
import urllib.error
import urllib.request
from typing import Callable, Optional, Tuple

from core.system import get_temp_dir, get_subprocess_kwargs
from core.version import APP_VERSION, GITHUB_REPO, SETUP_ASSET, SUMS_ASSET

_UA = {"User-Agent": "MediaStudio-Updater"}
LATEST_PAGE = f"https://github.com/{GITHUB_REPO}/releases/latest"
DOWNLOAD_BASE = f"https://github.com/{GITHUB_REPO}/releases/latest/download"
MIN_SETUP_BYTES = 10 * 1024 * 1024   # bộ cài thật luôn > 10 MB; nhỏ hơn là tải hỏng / trang lỗi


def parse_version(v: str) -> Tuple[int, ...]:
    """'v1.2.10' -> (1, 2, 10). Chuỗi không có số -> ()."""
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4])


def is_newer(latest: str, current: str = APP_VERSION) -> bool:
    a, b = parse_version(latest), parse_version(current)
    return bool(a) and a > b


def check_latest(timeout: int = 10) -> Tuple[bool, str]:
    """(thành công, tag mới nhất, vd 'v1.2.0'). Không có bản phát hành / lỗi mạng -> (False, '')."""
    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(_NoRedirect)
    try:
        try:
            resp = opener.open(urllib.request.Request(LATEST_PAGE, headers=_UA), timeout=timeout)
            location = resp.headers.get("Location", "")
        except urllib.error.HTTPError as e:      # 302 bị chặn redirect
            location = e.headers.get("Location", "")
        if "/tag/" not in location:
            return False, ""
        return True, location.rstrip("/").rsplit("/", 1)[-1]
    except Exception:
        return False, ""


def _fetch_expected_sha(timeout: int = 15) -> Optional[str]:
    try:
        req = urllib.request.Request(f"{DOWNLOAD_BASE}/{SUMS_ASSET}", headers=_UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            text = r.read().decode("utf-8", "replace")
    except Exception:
        return None
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[-1].lstrip("*").endswith(SETUP_ASSET):
            return parts[0].lower()
    return None


def download_setup(progress: Optional[Callable[[int, int], None]] = None,
                   cancelled: Optional[Callable[[], bool]] = None) -> str:
    """Tải bộ cài về thư mục tạm, trả về đường dẫn. Ném RuntimeError nếu lỗi / bị hủy / sai mã kiểm tra."""
    dest = str(get_temp_dir() / SETUP_ASSET)
    tmp = dest + ".part"
    req = urllib.request.Request(f"{DOWNLOAD_BASE}/{SETUP_ASSET}", headers=_UA)
    h = hashlib.sha256()
    try:
        with urllib.request.urlopen(req, timeout=30) as r, open(tmp, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            while True:
                if cancelled and cancelled():
                    raise RuntimeError("Đã hủy tải bản cập nhật.")
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    except RuntimeError:
        _silent_remove(tmp)
        raise
    except Exception as e:
        _silent_remove(tmp)
        raise RuntimeError(f"Không tải được bản cập nhật: {e}")

    if os.path.getsize(tmp) < MIN_SETUP_BYTES:
        _silent_remove(tmp)
        raise RuntimeError("File tải về quá nhỏ, có thể bản phát hành chưa có bộ cài.")
    expected = _fetch_expected_sha(timeout=15)
    if expected and expected != h.hexdigest().lower():
        _silent_remove(tmp)
        raise RuntimeError("Mã kiểm tra SHA-256 không khớp, file tải về có thể bị hỏng.")
    os.replace(tmp, dest)
    return dest


def launch_installer(path: str) -> None:
    """Chạy bộ cài im lặng (tự đóng app này, cài đè, mở lại). Gọi xong thì ứng dụng nên thoát."""
    subprocess.Popen(
        [path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/RELAUNCH=1"],
        close_fds=True, **get_subprocess_kwargs()
    )


def _silent_remove(p: str) -> None:
    try:
        os.remove(p)
    except OSError:
        pass
