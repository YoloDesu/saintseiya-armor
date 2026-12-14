"""Pixel differences between render-audit variants of a shot (same camera), with a heat map.

    python tools/qa/audit-diff.py <auditDir> <shot> <base variant> <variant>[,<variant>...]

Prints the share of pixels that changed by more than 8 and 24 levels (of 255, max over RGB) and
the mean change, and writes <shot>--<variant>--diff.png (orange > 8, red > 24) next to the captures.
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops

src = Path(sys.argv[1])
shot, base = sys.argv[2], sys.argv[3]
a = Image.open(src / f'{shot}--{base}.png').convert('RGB')
for v in sys.argv[4].split(','):
    b = Image.open(src / f'{shot}--{v}.png').convert('RGB')
    r, g, bl = ImageChops.difference(a, b).split()
    d = ImageChops.lighter(ImageChops.lighter(r, g), bl)
    hist = d.histogram()
    n = sum(hist)
    over8 = sum(hist[9:]) / n
    over24 = sum(hist[25:]) / n
    mean = sum(i * c for i, c in enumerate(hist)) / n
    print(f'{shot:22s} {base:>12s} -> {v:18s} >8: {100 * over8:6.2f}%  >24: {100 * over24:6.2f}%  media {mean:5.2f}')
    dim = a.convert('L').point(lambda x: int(x * 0.35))
    heat = Image.merge('RGB', (dim, dim, dim))
    heat.paste((255, 160, 0), mask=d.point(lambda x: 255 if x > 8 else 0))
    heat.paste((255, 0, 0), mask=d.point(lambda x: 255 if x > 24 else 0))
    heat.save(src / f'{shot}--{v}--diff.png')
