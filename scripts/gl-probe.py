#!/usr/bin/env python3
"""Probe: can this machine create a real OpenGL 3.3 context?

The engine's `python -m engine doctor` uses moderngl's default
(X11) backend. On a headless host that also needs a display, while
the EGL backend can use Mesa's surfaceless platform (llvmpipe).
This probe tries both, so a Mesa install that `doctor` alone might
miss on a display-less box is still detected.

Run with the engine venv Python, from anywhere:
    animation-engine/.venv/bin/python scripts/gl-probe.py
    animation-engine/.venv/bin/python scripts/gl-probe.py --mesa-dir /usr/lib/x86_64-linux-gnu

--mesa-dir points at a directory containing libGL.so* / libEGL.so*
(e.g. an apt Mesa prefix, or an extracted Mesa build). It is passed
to glcontext via GLCONTEXT_LINUX_LIBGL / GLCONTEXT_LINUX_LIBEGL.

Exit 0 if either backend creates an OpenGL >= 3.3 context, else 1.
A failure here means: no usable system GL library — install Mesa
first (scripts/setup-gpu.sh on Debian/Ubuntu, GPU driver on Windows).
"""
import argparse
import os
import sys
from ctypes.util import find_library


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mesa-dir", default=None,
                    help="dir containing libGL.so* / libEGL.so*")
    args = ap.parse_args()

    print(f"DISPLAY={os.environ.get('DISPLAY', '<unset>')}")
    print(f"find_library('GL')={find_library('GL')}  find_library('EGL')={find_library('EGL')}")

    if args.mesa_dir:
        for env, names in (("GLCONTEXT_LINUX_LIBGL", ("libGL.so", "libGL.so.1")),
                           ("GLCONTEXT_LINUX_LIBEGL", ("libEGL.so", "libEGL.so.1"))):
            for name in names:
                path = os.path.join(args.mesa_dir, name)
                if os.path.exists(path):
                    os.environ[env] = path
                    print(f"{env}={path}")
                    break

    try:
        import moderngl
    except Exception as e:
        print(f"FAIL  moderngl import: {e}")
        return 1

    for label, kwargs in (("default (X11)", {}), ("egl", {"backend": "egl"})):
        try:
            ctx = moderngl.create_standalone_context(require=330, **kwargs)
            print(f"PASS  {label}: {ctx.info['GL_VERSION']} | {ctx.info['GL_RENDERER']}")
            ctx.release()
            return 0
        except Exception as e:
            print(f"FAIL  {label}: {e}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
