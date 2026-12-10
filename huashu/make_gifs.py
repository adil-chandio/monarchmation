#!/usr/bin/env python3
"""Art-motion render helper for sandboxes without a real `ffmpeg` on PATH.

Modes
  --selfcheck                 verify python deps, ffmpeg, Chromium — print what is missing
  --why                       same as --selfcheck but only prints the blocking reason
  --gif  <spec.json>          render a spec clip with the upstream engine, then build an
                              animated GIF with Pillow (fallback when ffmpeg is absent)
  --gif-frame <spec.json>     same but only grab 3 stills (fast smoke test)

Rendering itself always uses the upstream scripts/engine/render.py; this file only
wraps it and converts frames to GIF, so the output is identical in content.

Typical pipeline of the upstream engine:
  spec.json -> clip.html -> window.renderFrame(t) -> canvas.toDataURL('image/png')
            -> image2pipe -> ffmpeg -> mp4
"""
import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "scripts" / "engine"


def ffmpeg_exe():
    p = shutil.which("ffmpeg")
    if p:
        return p
    try:
        import imageio_ffmpeg  # noqa: WPS433

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def check():
    report = []
    try:
        import playwright  # noqa: F401

        report.append(("python playwright", True, "imported"))
    except Exception as e:  # noqa: BLE001
        report.append(("python playwright", False, str(e)))
    ff = ffmpeg_exe()
    report.append(("ffmpeg", bool(ff), ff or "not found (pip install imageio-ffmpeg)"))
    if "playwright" in sys.modules:
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as p:
                b = p.chromium.launch()
                v = b.version
                b.close()
            report.append(("chromium", True, v))
        except Exception as e:  # noqa: BLE001
            msg = str(e).strip().splitlines()[0][:160]
            report.append(("chromium", False, msg + "  →  run: playwright install chromium"))
    return report


def cmd_selfcheck(only_blocking=False):
    rows = check()
    if only_blocking:
        bad = [r for r in rows if not r[1]]
        if not bad:
            print("ready: all render deps present")
            return 0
        print("BLOCKED:", "; ".join(f"{n}: {d}" for n, ok, d in bad))
        return 1
    w = max(len(r[0]) for r in rows)
    for name, ok, detail in rows:
        print(f"{name.ljust(w)}  {'OK  ' if ok else 'MISS'}  {detail}")
    return 0 if all(r[1] for r in rows) else 1


def cmd_gif(spec_path, out_path, fps, max_seconds, stills_only):
    """Render with the upstream engine and convert PNG frames to a GIF."""
    ff = ffmpeg_exe()
    if not ff:
        print("no ffmpeg: pip install imageio-ffmpeg", file=sys.stderr)
        return 2
    from PIL import Image  # noqa: WPS433

    tmp = Path(out_path).with_suffix("")
    tmp.mkdir(parents=True, exist_ok=True)
    if stills_only:
        cmd = [sys.executable, str(ENGINE / "render.py"), "--spec", spec_path,
               "--stills", "0.4,1.5,3.0", "--out", str(tmp)]
        r = subprocess.run(cmd, cwd=str(ENGINE), check=False)
        if r.returncode:
            return r.returncode
        frames = sorted(tmp.glob("t*.png"))
    else:
        mp4 = tmp / "clip.mp4"
        cmd = [sys.executable, str(ENGINE / "render.py"), "--spec", spec_path, "--out", str(mp4)]
        r = subprocess.run(cmd, cwd=str(ENGINE), check=False)
        if r.returncode:
            return r.returncode
        # mp4 -> frames (downscaled to keep the gif small)
        frames_dir = tmp / "frames"
        frames_dir.mkdir(exist_ok=True)
        subprocess.run([ff, "-y", "-v", "error", "-i", str(mp4), "-vf", "fps=12,scale=960:-1",
                        str(frames_dir / "f%04d.png")], check=True)
        frames = sorted(frames_dir.glob("f*.png"))
    if not frames:
        print("no frames produced", file=sys.stderr)
        return 3
    imgs = [Image.open(f).convert("P", palette=Image.ADAPTIVE, colors=128) for f in frames[: max_seconds * 12 or None]]
    imgs[0].save(out_path, save_all=True, append_images=imgs[1:], duration=int(1000 / fps), loop=0)
    print("gif ->", out_path, f"({len(imgs)} frames)")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--why", action="store_true")
    ap.add_argument("--gif", metavar="SPEC.json")
    ap.add_argument("--gif-stills", metavar="SPEC.json")
    ap.add_argument("--out", default="out/preview.gif")
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--max-seconds", type=int, default=10)
    a = ap.parse_args()
    if a.selfcheck or a.why:
        return cmd_selfcheck(a.why)
    if a.gif:
        return cmd_gif(a.gif, a.out, a.fps, a.max_seconds, False)
    if a.gif_stills:
        return cmd_gif(a.gif_stills, a.out, a.fps, a.max_seconds, True)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
