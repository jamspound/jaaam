from __future__ import annotations

"""Reproduce the 10-second no-popup regression render used by step1-arabic."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.pipeline.render import render_final


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    base = out_dir / "source_testsrc2.mkv"
    if not base.exists():
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", """testsrc2=size=1920x1080:rate=30:duration=10""",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=10",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(base),
        ], check=True)
    info = {"width": 1920, "height": 1080, "fps": 30.0, "has_audio": True, "rotate": 0}
    cfg = {
        "encoder": "x264", "captions": False, "color_grade": False,
        "progress_bar": False, "sfx": False, "music": False, "denoise": False,
        "youtube_format": "landscape", "logo_path": "",
        "punch_in": False, "flash_cuts": False, "film_glow": False, "rgb_glitch": False,
    }
    out = out_dir / "regression.mp4"
    render_final(
        out_dir, base, info, out, vertical=False, t0=0, t1=10,
        broll=[], ass_file=None, cfg=cfg,
        pieces=[{"s": 0, "e": 10, "z": 1, "cx": .5, "cy": .4}],
        face_track=[], layout="face", on_progress=lambda *_: None, log=lambda *_: None,
    )
    frame_paths = []
    for label, sec in (("t0_5", "0.5"), ("t5_0", "5.0"), ("t9_5", "9.5")):
        frame = out_dir / f"{label}.png"
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", sec,
            "-i", str(out), "-frames:v", "1", str(frame),
        ], check=True)
        frame_paths.append(frame)
    probe = out_dir / "ffprobe.json"
    with probe.open("w", encoding="utf-8") as fh:
        subprocess.run([
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration:stream=codec_type,width,height,avg_frame_rate,duration",
            "-of", "json", str(out),
        ], stdout=fh, check=True)
    return {
        "video_sha256": sha256(out),
        "frame_sha256": {p.stem: sha256(p) for p in frame_paths},
        "ffprobe": json.loads(probe.read_text(encoding="utf-8")),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", type=Path, default=Path("/tmp/jaaam_regression_recipe"))
    args = ap.parse_args()
    print(json.dumps(run(args.out_dir), ensure_ascii=False, indent=2))
