#!/usr/bin/env python3
"""Render a contact sheet of stills for QA: python3 code/sheet.py out.png t1 t2 ..."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from PIL import Image
import render_bear as R

out = sys.argv[1]
times = [float(x) for x in sys.argv[2:]]
cols = 3
tw, th = 640, 360
rows = (len(times) + cols - 1) // cols
sheet = Image.new("RGB", (cols * tw, rows * th), (0, 0, 0))
for i, t in enumerate(times):
    im = R.frame(t).resize((tw, th), Image.LANCZOS)
    sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
sheet.save(out, quality=92)
print("sheet ->", out, f"{cols*rows//cols}x{rows}", times)
