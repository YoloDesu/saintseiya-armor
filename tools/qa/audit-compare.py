"""Before/after pairs of the same render-audit shot from two runs (same camera and settings).

    python tools/qa/audit-compare.py <beforeDir> <afterDir> <out.png> <shot:variant[:x,y,w,h]> [...]
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

before, after, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
W = 760
rows = []
for spec in sys.argv[4:]:
    parts = spec.split(':')
    shot, variant = parts[0], parts[1]
    crop = tuple(int(v) for v in parts[2].split(',')) if len(parts) > 2 else None
    tiles = []
    for label, src in (('antes', before), ('depois', after)):
        im = Image.open(src / f'{shot}--{variant}.png').convert('RGB')
        if crop:
            x, y, w, h = crop
            im = im.crop((x, y, x + w, y + h))
        nearest = crop is not None and crop[2] < 400
        im = im.resize((W, round(im.height * W / im.width)), Image.NEAREST if nearest else Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, W, 18), fill=(0, 0, 0))
        d.text((6, 3), f'{shot} · {variant} · {label}', fill=(255, 220, 120))
        tiles.append(im)
    row = Image.new('RGB', (W * 2 + 6, tiles[0].height), (8, 10, 16))
    row.paste(tiles[0], (0, 0))
    row.paste(tiles[1], (W + 6, 0))
    rows.append(row)
sheet = Image.new('RGB', (rows[0].width, sum(r.height for r in rows) + 6 * (len(rows) - 1)), (8, 10, 16))
y = 0
for r in rows:
    sheet.paste(r, (0, y))
    y += r.height + 6
sheet.save(out)
print(out, sheet.size)
