"""Contact sheet of captured frames: sheet.py DIR OUT.png [FIRST LAST STEP] (needs Pillow)."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
d, out = Path(sys.argv[1]), sys.argv[2]
lo, hi, step = (list(map(int, sys.argv[3:6])) or [0, 10**9, 1])
fs = [f for f in sorted(d.glob("frame_*.ppm")) if lo <= int(f.stem.split("_")[1]) <= hi][::step]
w, h, n = 240, 180, 6
im = Image.new("RGB", (w * n, h * -(-len(fs) // n)))
for i, f in enumerate(fs):
    t = Image.open(f).convert("RGB").resize((w, h)); ImageDraw.Draw(t).text((3, 3), f.stem[6:], fill="yellow")
    im.paste(t, (i % n * w, i // n * h))
im.save(out)
