"""
Test tích hợp THẬT: sinh video mẫu bằng ffmpeg rồi chạy Cutter / Merger / Converter
qua FFmpegRunner (không mock) và kiểm tra file đầu ra bằng ffprobe.
Chạy: pytest tests/test_e2e_media.py   (cần assets/bin/ffmpeg.exe, ~30-60s)
"""

import os
import subprocess
import pytest

from core.system import get_binary_path, get_subprocess_kwargs
from core.ffmpeg_runner import FFmpegRunner
from core.cutter_engine import CutterEngine
from core.merger_engine import MergerEngine
from core.converter_engine import ConverterEngine

FFMPEG = get_binary_path("ffmpeg")
pytestmark = pytest.mark.skipif(not os.path.exists(FFMPEG), reason="Không có ffmpeg")


def make_clip(path, seconds=4, size="640x360", fps=30, audio=True, vcodec="libx264", rotate=False):
    cmd = [FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate={fps}:duration={seconds}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}:sample_rate=44100"]
    cmd += ["-c:v", vcodec, "-pix_fmt", "yuv420p"]
    if audio:
        cmd += ["-c:a", "aac", "-shortest"]
    cmd.append(str(path))
    subprocess.run(cmd, check=True, **get_subprocess_kwargs())
    return str(path)


def run(args, duration=0.0, out=None):
    ok, msg = FFmpegRunner(args, total_duration=duration, output_path=out).run()
    assert ok, msg
    assert out is None or os.path.getsize(out) > 0
    return out


@pytest.fixture(scope="module")
def clips(tmp_path_factory):
    d = tmp_path_factory.mktemp("clips")
    return {
        "a": make_clip(d / "a.mp4", 4),
        "b": make_clip(d / "b.mp4", 3),                                  # cùng thông số với a
        "small": make_clip(d / "small.mp4", 3, size="320x240", fps=25),  # khác size + fps
        "portrait": make_clip(d / "portrait.mp4", 3, size="360x640"),    # video dọc
        "mute": make_clip(d / "mute.mp4", 2, audio=False),               # không có audio
        "dir": d,
    }


# ---------------------------------------------------------------- CUTTER
def test_cut_copy(clips, tmp_path):
    out = str(tmp_path / "cut_copy.mp4")
    run(CutterEngine.build_cut_copy_args(clips["a"], out, 1.0, 3.0), 2.0, out)
    d = FFmpegRunner.probe(out)["duration"]
    assert 1.5 <= d <= 3.1  # keyframe có thể lệch


@pytest.mark.parametrize("use_gpu", [False, True])
def test_cut_reencode_exact(clips, tmp_path, use_gpu):
    out = str(tmp_path / f"cut_re_{use_gpu}.mp4")
    args = CutterEngine.build_cut_reencode_args(clips["a"], out, 1.0, 3.0, use_gpu=use_gpu)
    ok, msg = FFmpegRunner(args, 2.0, out).run()
    if not ok and use_gpu:
        pytest.skip(f"GPU encoder không chạy được trên máy này: {msg[:80]}")  # app có fallback CPU
    assert ok, msg
    info = FFmpegRunner.probe(out)
    assert abs(info["duration"] - 2.0) < 0.15
    assert info["has_audio"]


def test_auto_split_cuts_all_parts(clips, tmp_path):
    segs = CutterEngine.generate_split_segments(4.0, 1.5)
    assert [s["duration"] for s in segs] == [1.5, 1.5, 1.0]
    total = 0.0
    for s in segs:
        out = str(tmp_path / f"p{s['index']}.mp4")
        args = CutterEngine.build_cut_reencode_args(clips["a"], out, s["start"], s["end"], use_gpu=False)
        run(args, s["duration"], out)
        total += FFmpegRunner.probe(out)["duration"]
    assert abs(total - 4.0) < 0.5


# ---------------------------------------------------------------- MERGER
def test_merge_copy_compatible(clips, tmp_path):
    infos, total = MergerEngine.probe_videos([clips["a"], clips["b"]])
    ok, _ = MergerEngine.check_compatibility(infos)
    assert ok
    txt = MergerEngine.write_concat_file([clips["a"], clips["b"]], str(tmp_path / "list.txt"))
    out = str(tmp_path / "merged_copy.mp4")
    run(MergerEngine.build_copy_args(txt, out), total, out)
    assert abs(FFmpegRunner.probe(out)["duration"] - 7.0) < 0.4


def test_merge_incompatible_detected(clips):
    infos, _ = MergerEngine.probe_videos([clips["a"], clips["small"]])
    ok, reason = MergerEngine.check_compatibility(infos)
    assert not ok and "độ phân giải" in reason


@pytest.mark.parametrize("mode", ["letterbox", "crop", "stretch"])
def test_merge_reencode_mixed_inputs(clips, tmp_path, mode):
    """Khác size/fps + clip dọc + clip KHÔNG có tiếng -> vẫn ghép được, ra đúng kích thước/thời lượng."""
    paths = [clips["a"], clips["small"], clips["portrait"], clips["mute"]]
    infos, total = MergerEngine.probe_videos(paths)
    out = str(tmp_path / f"merged_{mode}.mp4")
    args = MergerEngine.build_reencode_args(infos, out, target_resolution=(1280, 720), target_fps=30,
                                            aspect_ratio_mode=mode, use_gpu=False)
    run(args, total, out)
    info = FFmpegRunner.probe(out)
    assert (info["width"], info["height"]) == (1280, 720)
    assert info["has_audio"]
    assert abs(info["duration"] - total) < 0.6


def test_merge_with_bgm_loop_and_mute_original(clips, tmp_path):
    bgm = str(tmp_path / "bgm.mp3")
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=220:duration=1",
                    "-c:a", "libmp3lame", bgm], check=True, **get_subprocess_kwargs())  # ngắn hơn video -> phải loop
    infos, total = MergerEngine.probe_videos([clips["a"], clips["b"]])
    for orig_vol in (1.0, 0.0):
        out = str(tmp_path / f"bgm_{orig_vol}.mp4")
        args = MergerEngine.build_reencode_args(infos, out, bgm_path=bgm, bgm_volume=0.5,
                                                orig_volume=orig_vol, loop_bgm=True, use_gpu=False)
        run(args, total, out)
        assert abs(FFmpegRunner.probe(out)["duration"] - total) < 0.6, "BGM loop làm video dài vô hạn/ngắn"


def test_merge_filename_with_quote_and_unicode(clips, tmp_path):
    import shutil
    odd = tmp_path / "Bài hát 'đặc biệt' (1).mp4"
    shutil.copy(clips["a"], odd)
    infos, total = MergerEngine.probe_videos([str(odd), clips["b"]])
    txt = MergerEngine.write_concat_file([str(odd), clips["b"]], str(tmp_path / "l.txt"))
    out = str(tmp_path / "odd_out.mp4")
    run(MergerEngine.build_copy_args(txt, out), total, out)


# ---------------------------------------------------------------- CONVERTER
@pytest.mark.parametrize("fmt", ["mp4", "mkv", "mov", "avi", "webm"])
def test_convert_video_formats_cpu(clips, tmp_path, fmt):
    out = str(tmp_path / f"conv.{fmt}")
    args = ConverterEngine.build_conversion_args(clips["a"], out, target_format=fmt, mode="reencode",
                                                 gpu_pref="cpu", crf=28, resolution="480p", duration=4)
    run(args, 4.0, out)
    assert FFmpegRunner.probe(out)["has_video"]


@pytest.mark.parametrize("fmt", ["mp3", "m4a", "wav", "flac", "ogg", "opus", "aac"])
def test_convert_audio_formats(clips, tmp_path, fmt):
    out = str(tmp_path / f"aud.{fmt}")
    run(ConverterEngine.build_conversion_args(clips["a"], out, target_format=fmt), 4.0, out)
    info = FFmpegRunner.probe(out)
    assert info["has_audio"] and not info["has_video"]


@pytest.mark.parametrize("target", ["mkv", "mov"])
def test_remux(clips, tmp_path, target):
    out = str(tmp_path / f"remux.{target}")
    run(ConverterEngine.build_conversion_args(clips["a"], out, target_format=target, mode="remux"), 4.0, out)


@pytest.mark.parametrize("preset", ["tiktok", "youtube", "zalo_25mb", "discord_10mb"])
def test_presets(clips, tmp_path, preset):
    out = str(tmp_path / f"{preset}.mp4")
    args = ConverterEngine.build_conversion_args(clips["a"], out, mode="preset", preset_name=preset,
                                                 gpu_pref="cpu", duration=4.0)
    run(args, 4.0, out)
    if preset == "discord_10mb":
        assert os.path.getsize(out) < 10 * 1024 * 1024
    if preset == "zalo_25mb":
        assert os.path.getsize(out) < 25 * 1024 * 1024


def test_hevc_custom(clips, tmp_path):
    out = str(tmp_path / "hevc.mp4")
    args = ConverterEngine.build_conversion_args(clips["a"], out, codec="hevc", gpu_pref="cpu", crf=30)
    run(args, 4.0, out)
    assert FFmpegRunner.probe(out)["video_codec"] == "hevc"


# ---------------------------------------------------------------- GPU (tự bỏ qua nếu máy không có)
def _gpu_encoder():
    from core.gpu import GPUDetector
    enc = GPUDetector.get_encoder("h264", "auto")
    return None if enc == "libx264" else enc


@pytest.mark.skipif(_gpu_encoder() is None, reason="Máy không có GPU encoder")
@pytest.mark.parametrize("preset", ["tiktok", "youtube", "zalo_25mb", "discord_10mb", "custom"])
def test_converter_gpu_encoders(clips, tmp_path, preset):
    out = str(tmp_path / f"gpu_{preset}.mp4")
    mode = "reencode" if preset == "custom" else "preset"
    args = ConverterEngine.build_conversion_args(clips["a"], out, mode=mode, preset_name=preset,
                                                 gpu_pref="auto", duration=4.0)
    run(args, 4.0, out)


@pytest.mark.skipif(_gpu_encoder() is None, reason="Máy không có GPU encoder")
def test_merge_gpu(clips, tmp_path):
    infos, total = MergerEngine.probe_videos([clips["a"], clips["small"]])
    out = str(tmp_path / "gpu_merge.mp4")
    run(MergerEngine.build_reencode_args(infos, out, use_gpu=True), total, out)
