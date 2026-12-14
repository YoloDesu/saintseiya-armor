"""Side-by-side sheets of render-audit captures: one row per shot, one column per variant.

    python tools/qa/audit-sheet.py <auditDir> <out.png> <shot>[,<shot>...] [variants] [crop x,y,w,h] [width]
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

src = Path(sys.argv[1])
out = sys.argv[2]
shots = sys.argv[3].split(',')
report = json.loads((src / 'report.json').read_text(encoding='utf-8'))
by_name = {s['name']: s for s in report['shots']}
variants = sys.argv[4].split(',') if len(sys.argv) > 4 and sys.argv[4] != '-' else list(by_name[shots[0]]['variants'])
crop = tuple(int(v) for v in sys.argv[5].split(',')) if len(sys.argv) > 5 and sys.argv[5] != '-' else None
width = int(sys.argv[6]) if len(sys.argv) > 6 else 1800
tile_w = width // len(variants)
rows = []
for name in shots:
    tiles = []
    for v in variants:
        im = Image.open(src / f'{name}--{v}.png').convert('RGB')
        if crop:
            x, y, w, h = crop
            im = im.crop((x, y, x + w, y + h))
        im = im.resize((tile_w, round(im.height * tile_w / im.width)), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, tile_w, 18), fill=(0, 0, 0))
        d.text((6, 3), f'{name} · {v}', fill=(255, 220, 120))
        tiles.append(im)
    row = Image.new('RGB', (tile_w * len(tiles), tiles[0].height))
    for i, t in enumerate(tiles):
        row.paste(t, (i * tile_w, 0))
    rows.append(row)
sheet = Image.new('RGB', (rows[0].width, sum(r.height for r in rows)))
y = 0
for r in rows:
    sheet.paste(r, (0, y))
    y += r.height
sheet.save(out)
print(out, sheet.size)
