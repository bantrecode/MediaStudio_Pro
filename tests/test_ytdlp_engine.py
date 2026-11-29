"""
Unit tests cho core/ytdlp_engine.py
Kiểm tra: clean_filename, build_cli_arguments cho video, audio-only, phụ đề, giới hạn tốc độ.
TUYỆT ĐỐI KHÔNG DÙNG PYSIDE6.
"""

from core.ytdlp_engine import YtDlpEngine, clean_filename
from core.ytdlp_runner import YtDlpRunner
import tempfile
import os


def test_clean_filename_vietnamese():
    name = "Bài Ca Hy Vọng - Ca sĩ Ánh Tuyết [Full HD] : 2026?.mp4"
    cleaned = clean_filename(name)
    assert "Hy Vong" in cleaned or "Hy_Vong" in cleaned
    assert "Ánh" not in cleaned
    for invalid in [":", "?", "[", "]", "*", "<", ">", "|", "/", "\\"]:
        assert invalid not in cleaned


def test_build_cli_arguments_video():
    args = YtDlpEngine.build_cli_arguments(
        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        output_dir="/downloads",
        quality="1080p",
        download_subs=True
    )
    assert "--no-playlist" in args
    assert "--write-subs" in args
    assert "--merge-output-format" in args
    assert "mp4" in args
    assert "--concurrent-fragments" in args
    assert "5" in args
    assert "--buffer-size" in args
    assert "16M" in args
    assert "--http-chunk-size" in args
    assert "10M" in args
    # Hồi quy: ép player_client ios/android làm mọi chất lượng tụt về 360p
    assert "--extractor-args" not in args
    assert not any("player_client" in a for a in args)
    # Format không được lọc [ext=mp4] (sẽ kẹt ở 1080p, mất 1440p/4K VP9/AV1)
    f_val = args[args.index("-f") + 1]
    assert f_val == "bv*+ba/b"
    assert "[ext=mp4]" not in f_val
    assert args[args.index("-S") + 1].startswith("res:1080")
    assert args[-1] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def test_build_cli_arguments_tiktok():
    args = YtDlpEngine.build_cli_arguments(
        url="https://www.tiktok.com/@user/video/1234567890",
        output_dir="/downloads",
        quality="1080p"
    )
    assert "-f" in args
    f_idx = args.index("-f")
    assert "best[ext=mp4]/bestvideo+bestaudio/best" in args[f_idx + 1]
    assert "--concurrent-fragments" in args
    assert "5" in args


def test_build_cli_arguments_generic_platform():
    args = YtDlpEngine.build_cli_arguments(
        url="https://vkvideo.ru/video875902011_456239030",
        output_dir="/downloads",
        quality="720p"
    )
    # Nền tảng khác dùng cùng bộ chọn format cao nhất có thể (không còn ép luồng đơn chất lượng thấp)
    assert args[args.index("-f") + 1] == "bv*+ba/b"
    assert args[args.index("-S") + 1].startswith("res:720")
    assert "--http-chunk-size" not in args


def test_quality_best_and_4k():
    best = YtDlpEngine.build_cli_arguments("https://youtu.be/x", "/d", quality="best")
    assert best[best.index("-S") + 1].startswith("res,")
    k4 = YtDlpEngine.build_cli_arguments("https://youtu.be/x", "/d", quality="4K")
    assert k4[k4.index("-S") + 1].startswith("res:2160")


def test_cookies_and_proxy_args():
    args = YtDlpEngine.build_cli_arguments("https://youtu.be/x", "/d", cookies_browser="firefox", proxy="http://p:1")
    assert args[args.index("--cookies-from-browser") + 1] == "firefox"
    assert args[args.index("--proxy") + 1] == "http://p:1"
    # trình duyệt lạ bị bỏ qua (chống chèn tham số)
    bad = YtDlpEngine.build_cli_arguments("https://youtu.be/x", "/d", cookies_browser="--exec rm")
    assert "--cookies-from-browser" not in bad


def test_parse_info_single_and_playlist():
    single = YtDlpEngine.parse_info({
        "id": "a", "title": "T", "duration": 3725, "uploader": "U",
        "formats": [{"height": 360, "vcodec": "avc1"}, {"height": 2160, "vcodec": "av01"},
                    {"height": None, "vcodec": "none"}],
    })
    assert single["duration_str"] == "01:02:05"
    assert single["max_height"] == 2160
    pl = YtDlpEngine.parse_info({"_type": "playlist", "title": "P", "entries": [{"id": "x", "title": "A"}, None]})
    assert pl["is_playlist"] and pl["count"] == 1
    assert pl["entries"][0]["url"].endswith("watch?v=x")


def test_build_cli_arguments_audio_only():
    args = YtDlpEngine.build_cli_arguments(
        url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        output_dir="/downloads",
        audio_only=True,
        audio_format="mp3",
        limit_rate="2M"
    )
    assert "-x" in args
    assert "--audio-format" in args
    assert "mp3" in args
    assert "--limit-rate" in args
    assert "2M" in args


def test_build_cli_arguments_playlist():
    args = YtDlpEngine.build_cli_arguments(
        url="https://www.youtube.com/playlist?list=PL123",
        output_dir="/downloads",
        is_playlist=True
    )
    assert "--yes-playlist" in args


def test_cleanup_partial_files_only_touches_own_files():
    """Hủy job A không được xóa file .part của job B đang chạy song song."""
    with tempfile.TemporaryDirectory() as tmpdir:
        mine = os.path.join(tmpdir, "mine.f137.mp4")
        other_part = os.path.join(tmpdir, "other.mp4.part")
        my_part = mine + ".part"
        complete_file = os.path.join(tmpdir, "done.mp4")
        for f in (my_part, other_part, complete_file):
            with open(f, "w") as fh:
                fh.write("x")

        runner = YtDlpRunner(cmd_args=[], output_dir=tmpdir)
        runner._track_output_line(f"[download] Destination: {mine}")
        runner.cleanup_partial_files()

        assert not os.path.exists(my_part)
        assert os.path.exists(other_part)
        assert os.path.exists(complete_file)


def test_track_final_file():
    r = YtDlpRunner(cmd_args=[])
    r._track_output_line("[download] Destination: C:\v\a.f401.mp4")
    r._track_output_line("[download] Destination: C:\v\a.f140.m4a")
    r._track_output_line('[Merger] Merging formats into "C:\v\a.mp4"')
    assert r.final_file == "C:\v\a.mp4"


def test_friendly_error_hints():
    msg = YtDlpRunner.friendly_error("ERROR: [youtube] x: Sign in to confirm you’re not a bot")
    assert "Cookie" in msg
    assert "429" in YtDlpRunner.friendly_error("ERROR: HTTP Error 429: Too Many Requests")


def test_resolve_final_file_falls_back_to_newest_media(tmp_path):
    """Đường dẫn bắt từ log sai (tên có dấu hỏng mã hóa) -> vẫn tìm đúng file vừa tải để nút 'Mở thư mục' trỏ đúng."""
    import time
    old = tmp_path / "cu.mp4"
    old.write_text("x")
    os.utime(old, (time.time() - 3600, time.time() - 3600))
    r = YtDlpRunner(cmd_args=[], output_dir=str(tmp_path))
    r._start_ts = time.time()
    new = tmp_path / "Bài hát Đặng ♥.mp4"
    new.write_text("x")
    (tmp_path / "x.mp4.part").write_text("x")
    r.final_file = str(tmp_path / "B�i h�t.mp4")
    r._resolve_final_file()
    assert r.final_file == str(new)


def test_cookies_file_takes_priority_and_must_exist(tmp_path):
    f = tmp_path / "cookies.txt"
    f.write_text("# Netscape HTTP Cookie File\n")
    args = YtDlpEngine.build_cli_arguments("https://youtu.be/x", "/d", cookies_browser="firefox", cookies_file=str(f))
    assert args[args.index("--cookies") + 1] == str(f)
    assert "--cookies-from-browser" not in args
    # tệp không tồn tại -> bỏ qua, quay về cookie trình duyệt
    args2 = YtDlpEngine.build_cli_arguments("https://youtu.be/x", "/d", cookies_browser="firefox", cookies_file=str(tmp_path / "none.txt"))
    assert "--cookies" not in args2 and "--cookies-from-browser" in args2
