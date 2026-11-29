# MediaStudio

Ứng dụng Windows để tải video, cắt, ghép và chuyển đổi/nén media trong một cửa sổ duy nhất. Chạy độc lập, không cần quyền Administrator, không cần cài Python hay FFmpeg, tăng tốc bằng GPU khi máy có.

[![Tải bộ cài](https://img.shields.io/badge/Download-MediaStudio__Setup.exe-brightgreen?style=for-the-badge&logo=windows)](https://github.com/bantrecode/MediaStudio_Pro/releases/latest/download/MediaStudio_Setup.exe)
[![Tải bản Portable](https://img.shields.io/badge/Download-MediaStudio__Portable.zip-blue?style=for-the-badge&logo=zip)](https://github.com/bantrecode/MediaStudio_Pro/releases/latest/download/MediaStudio_Portable.zip)
[![Phiên bản](https://img.shields.io/badge/Version-v1.1.1-orange?style=for-the-badge)](https://github.com/bantrecode/MediaStudio_Pro/releases/latest)

## Cài đặt

| Bản | File | Cách dùng |
| :-- | :-- | :-- |
| Bộ cài (khuyên dùng) | `MediaStudio_Setup.exe` (~134 MB) | Bấm đúp để cài. Cài vào `%LOCALAPPDATA%\Programs\MediaStudio`, không cần Admin, có tùy chọn menu chuột phải "Mở bằng MediaStudio Pro". |
| Portable | `MediaStudio_Portable.zip` (~182 MB) | Giải nén rồi chạy `MediaStudio.exe`. Tiện cho USB. |

Yêu cầu: Windows 10/11 64-bit. Windows SmartScreen có thể cảnh báo vì file chưa ký số: chọn **More info → Run anyway**.

**Tự cập nhật:** khi có bản mới trên GitHub, ứng dụng hiện một thanh thông báo ở đầu cửa sổ. Bấm **Cập nhật ngay** để tải, cài đè và tự mở lại. Có thể kiểm tra thủ công trong **Cài đặt → Kiểm tra cập nhật ứng dụng**. Bản tải về được đối chiếu SHA-256 với `SHA256SUMS.txt` của bản phát hành.

## Tính năng

Thứ tự công cụ ở thanh bên theo quy trình: Tải → Cắt → Ghép → Chuyển đổi. Mọi tác vụ đi vào một **hàng đợi** chung (tạm dừng, hủy, thử lại, đổi thứ tự).

### Tải video
- Dùng `yt-dlp` (tự cập nhật khi mở app), hỗ trợ YouTube, TikTok, Facebook, Instagram, Bilibili, X...
- Chọn chất lượng tối đa: cao nhất, 4K, 1080p, 720p, 480p. Mức chọn là trần; sau khi bấm **Đọc thông tin** app cho biết độ phân giải tối đa mà video gốc có.
- Tải một liên kết, nhiều liên kết, hoặc cả playlist (lưu vào thư mục riêng, đánh số thứ tự). Chỉ tách âm thanh (MP3, M4A, WAV). Phụ đề tiếng Việt/Anh. Giới hạn tốc độ.
- **Đăng nhập bằng cookie** cho video cần tài khoản (YouTube giới hạn tuổi, Facebook bạn bè, Instagram...): chọn trình duyệt đã đăng nhập (Firefox ổn định nhất) hoặc một tệp `cookies.txt`. Cookie chỉ cho tải những gì tài khoản của bạn vốn xem được.
- Tự nhận liên kết khi sao chép, cảnh báo video đã tải, tải đa phân đoạn và `aria2c` để tăng tốc.

### Cắt video
- Trình phát xem trước, đặt điểm đầu/cuối một chạm hoặc nhập thời gian.
- **Cắt nhanh** (không mã hóa lại, lệch tối đa ~1 giây theo khung khóa) hoặc **cắt chính xác** (đúng từng khung hình, có GPU).
- Tự động chia nhỏ: 60 giây (Shorts/TikTok), 90 giây (Reels), 3 phút, 5 phút hoặc tùy chỉnh.

### Ghép video
- Sắp xếp thứ tự, tự kiểm tra tương thích: cùng định dạng thì ghép nhanh không mất chất lượng, khác nhau thì tự mã hóa lại (letterbox / crop / stretch), clip không có tiếng được thêm âm thanh im lặng.
- Nhạc nền: chỉnh âm lượng, lặp khi ngắn hơn video, hoặc tắt tiếng gốc.

### Chuyển đổi & nén
- MP4, MOV, MKV, AVI, WebM; âm thanh MP3, M4A, WAV, FLAC, AAC, OGG, OPUS.
- Nén thông minh (CRF 18-30, H.264/H.265), đổi container không mã hóa lại, quét cả thư mục.
- Cấu hình sẵn: TikTok, YouTube, Zalo/Messenger (dưới 25 MB), Discord (dưới 10 MB).

### Chung
- Mã hóa GPU (NVIDIA NVENC, Intel QSV, AMD AMF) và tự chuyển sang CPU nếu GPU lỗi. Máy yếu tự giảm preset và số luồng để không đơ máy.
- Giao diện sáng/tối/theo hệ thống, 6 màu nhấn, kéo thả file hoặc liên kết vào cửa sổ.
- Dữ liệu (cấu hình, lịch sử, log) ở `%APPDATA%\MediaStudio\`.

## Phát triển

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
python assets\bin\download_binaries.py   # tải yt-dlp.exe; tự đặt ffmpeg.exe, ffprobe.exe, aria2c.exe vào assets\bin
.venv\Scripts\python -m pytest -q        # ~117 test, gồm test chạy FFmpeg thật
.venv\Scripts\python main.py
```

Python 3.14 cần PySide6 từ 6.10 trở lên. Test chạy trong thư mục tạm, không đụng cấu hình thật của bạn.

### Đóng gói và phát hành
```powershell
.venv\Scripts\python build\build.py            # PyInstaller --onedir + MediaStudio_Portable.zip (đóng MediaStudio trước khi build)
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" installer\MediaStudio.iss   # tạo dist\MediaStudio_Setup.exe
```
Phát hành bản mới:
1. Đổi `APP_VERSION` trong `core/version.py` và `MyAppVersion` trong `installer/MediaStudio.iss` cho khớp.
2. Build, tạo `dist/SHA256SUMS.txt` (`sha256sum MediaStudio_Setup.exe MediaStudio_Portable.zip`).
3. Tạo GitHub Release với tag `vX.Y.Z` và đính kèm `MediaStudio_Setup.exe`, `MediaStudio_Portable.zip`, `SHA256SUMS.txt`. Tên file phải đúng như trên vì bộ tự cập nhật tải theo tên này.

### Cấu trúc
```
core/       Thuần Python (không import PySide6): engine xử lý, hàng đợi, cập nhật, cấu hình, SQLite
modules/    Plugin theo BaseModule: downloader, cutter, merger, converter
ui/         PySide6: main_window, components (sidebar, hàng đợi, banner cập nhật), views, dialogs, theme + qss_template
tests/      pytest, gồm test_e2e_media.py chạy FFmpeg thật và test_app_updater.py dùng máy chủ HTTP giả lập
build/      app.spec, build.py (PyInstaller)      installer/   Inno Setup
```

## Lưu ý bản quyền
Ứng dụng chỉ cung cấp công cụ kỹ thuật. Bạn tự chịu trách nhiệm về bản quyền và điều khoản sử dụng của nội dung tải về.
