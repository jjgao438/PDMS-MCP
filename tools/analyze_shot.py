# -*- coding: utf-8 -*-
"""Count the dominant colours in the 3D view area of steve.png."""
import sys
from collections import Counter
from pathlib import Path
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
img = Image.open(str(Path(__file__).resolve().parents[1] / "steve.png")).convert("RGB")
w, h = img.size
print("size:", w, h)
# 3D view area (approx, from the screenshot layout)
box = (int(w * 0.47), int(h * 0.19), int(w * 0.98), int(h * 0.83))
crop = img.crop(box)
print("crop:", box)
cnt = Counter(crop.getdata())
for color, n in cnt.most_common(12):
    print(color, n)
