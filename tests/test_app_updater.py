"""Test bộ tự cập nhật bằng máy chủ HTTP cục bộ giả lập GitHub Releases (không gọi mạng thật)."""

import hashlib
import http.server
import os
import threading

import pytest

from core import app_updater
from core.version import SETUP_ASSET, SUMS_ASSET


def test_version_compare():
    assert app_updater.parse_version("v1.2.10") == (1, 2, 10)
    assert app_updater.is_newer("v1.10.0", "1.9.9")        # so sánh số, không so chuỗi
    assert app_updater.is_newer("v2.0.0", "1.99.99")
    assert not app_updater.is_newer("v1.1.0", "1.1.0")
    assert not app_updater.is_newer("v1.0.9", "1.1.0")
    assert not app_updater.is_newer("", "1.1.0")
    assert not app_updater.is_newer("latest", "1.1.0")


class _Handler(http.server.BaseHTTPRequestHandler):
    payload = b""
    sums = ""
    tag = "v9.9.9"

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/releases/latest":
            self.send_response(302)
            self.send_header("Location", f"/releases/tag/{self.tag}")
            self.end_headers()
        elif self.path == f"/dl/{SETUP_ASSET}":
            self.send_response(200)
            self.send_header("Content-Length", str(len(self.payload)))
            self.end_headers()
            self.wfile.write(self.payload)
        elif self.path == f"/dl/{SUMS_ASSET}" and self.sums:
            body = self.sums.encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()


@pytest.fixture
def server(monkeypatch):
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    monkeypatch.setattr(app_updater, "LATEST_PAGE", base + "/releases/latest")
    monkeypatch.setattr(app_updater, "DOWNLOAD_BASE", base + "/dl")
    _Handler.payload = os.urandom(11 * 1024 * 1024)
    _Handler.sums = ""
    _Handler.tag = "v9.9.9"
    yield srv
    srv.shutdown()


def test_check_latest_reads_tag_from_redirect(server):
    ok, tag = app_updater.check_latest()
    assert ok and tag == "v9.9.9"
    assert app_updater.is_newer(tag)


def test_check_latest_offline_returns_false(monkeypatch):
    monkeypatch.setattr(app_updater, "LATEST_PAGE", "http://127.0.0.1:1/releases/latest")
    assert app_updater.check_latest(timeout=2) == (False, "")


def test_download_ok_with_matching_checksum(server):
    _Handler.sums = f"{hashlib.sha256(_Handler.payload).hexdigest()} *{SETUP_ASSET}\n"
    seen = []
    path = app_updater.download_setup(progress=lambda d, t: seen.append((d, t)))
    assert os.path.getsize(path) == len(_Handler.payload)
    assert seen and seen[-1][0] == len(_Handler.payload) == seen[-1][1]
    assert not os.path.exists(path + ".part")


def test_download_rejects_wrong_checksum(server):
    _Handler.sums = f"{'0' * 64} *{SETUP_ASSET}\n"
    with pytest.raises(RuntimeError, match="SHA-256"):
        app_updater.download_setup()


def test_download_rejects_tiny_file(server):
    _Handler.payload = b"<html>404</html>"
    with pytest.raises(RuntimeError, match="quá nhỏ"):
        app_updater.download_setup()


def test_download_can_be_cancelled(server):
    with pytest.raises(RuntimeError, match="hủy"):
        app_updater.download_setup(cancelled=lambda: True)
