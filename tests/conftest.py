"""
Pytest Fixtures for Core Testing
"""

import sys
import os
import pytest
from pathlib import Path

# --- CÔ LẬP DỮ LIỆU: test không được ghi vào %APPDATA% / QSettings thật của người dùng ---
# (trước đây job "Unit Test Job" và cấu hình theme của test lọt vào app thật)
import tempfile as _tempfile
_SANDBOX = _tempfile.mkdtemp(prefix="mediastudio_test_")
os.environ["APPDATA"] = _SANDBOX
try:
    # QSettings(org, app) trên Windows luôn ghi vào REGISTRY thật, bất kể setDefaultFormat.
    # Thay cả lớp bằng bản luôn ghi vào file .ini trong thư mục tạm (phải làm trước khi import mã ứng dụng).
    import PySide6.QtCore as _qtcore

    class _SandboxQSettings(_qtcore.QSettings):
        def __init__(self, *args, **kwargs):
            super().__init__(os.path.join(_SANDBOX, "settings.ini"), _qtcore.QSettings.IniFormat)

    _qtcore.QSettings = _SandboxQSettings
except Exception:
    pass

# Đảm bảo import được core/ từ thư mục gốc
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


@pytest.fixture
def temp_test_dir(tmp_path):
    """Fixture cung cấp thư mục tạm sạch cho mỗi test case."""
    test_dir = tmp_path / "mediastudio_test"
    test_dir.mkdir(parents=True, exist_ok=True)
    return test_dir

