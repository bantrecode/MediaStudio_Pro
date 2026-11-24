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
    assert "--extractor-args" in args
    assert "youtube:player_client=ios,android,web" in args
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


def test_cleanup_partial_files():
    with tempfile.TemporaryDirectory() as tmpdir:
        part_file = os.path.join(tmpdir, "test.mp4.part")
        ytdl_file = os.path.join(tmpdir, "test.mp4.ytdl")
        complete_file = os.path.join(tmpdir, "test.mp4")

        with open(part_file, "w") as f:
            f.write("partial data")
        with open(ytdl_file, "w") as f:
            f.write("ytdl data")
        with open(complete_file, "w") as f:
            f.write("complete video")

        runner = YtDlpRunner(cmd_args=[], output_dir=tmpdir)
        runner.cleanup_partial_files()

        assert not os.path.exists(part_file)
        assert not os.path.exists(ytdl_file)
        assert os.path.exists(complete_file)

