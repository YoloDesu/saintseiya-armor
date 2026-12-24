"""A contact sheet: several captures, cropped alike and scaled to one height, in rows, so a change is
judged side by side at the same angle (docs/pipeline-das-armaduras.md, 8 and 8.4). It runs in Blender
so it needs nothing beyond the tools the pipeline already uses.

    blender -b --factory-startup -P tools/blender/qa_sheet.py -- --out tmp/sheet.png \\
        [--height 640] [--cols 3] [--crop 0.12,0,0.88,1] tmp/qa/classica-arco.png tmp/qa/objeto-perto.png ...

--crop keeps that part of every image (fractions of width and height: left, top, right, bottom).
The tiles go left to right, top to bottom, in the order given; the legend printed at the end names
each tile with its position.
"""
import argparse
import os
import sys

import bpy
import numpy as np


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--height', type=int, default=640)
    ap.add_argument('--cols', type=int, default=3)
    ap.add_argument('--crop', default='0,0,1,1')
    ap.add_argument('images', nargs='+')
    args = ap.parse_args(argv)
    x0, y0, x1, y1 = map(float, args.crop.split(','))
    tiles = []
    for path in args.images:
        img = bpy.data.images.load(os.path.abspath(path))
        w, h = img.size
        px = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)[::-1]  # Blender stores rows bottom up
        px = px[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
        bpy.data.images.remove(img)
        ch, cw = px.shape[:2]
        tw = max(1, round(cw * args.height / ch))
        rows = np.minimum((np.arange(args.height) + 0.5) * ch / args.height, ch - 1).astype(int)
        cols = np.minimum((np.arange(tw) + 0.5) * cw / tw, cw - 1).astype(int)
        # box filter on the way down, so a shrunken capture does not shimmer
        k = max(1, int(ch / args.height))
        if k > 1:
            c = np.cumsum(np.cumsum(np.pad(px, ((1, 0), (1, 0), (0, 0))), 0), 1)
            r0, r1 = np.clip(rows - k // 2, 0, ch), np.clip(rows - k // 2 + k, 0, ch)
            c0, c1 = np.clip(cols - k // 2, 0, cw), np.clip(cols - k // 2 + k, 0, cw)
            area = ((r1 - r0)[:, None] * (c1 - c0)[None, :])[..., None]
            px = (c[r1][:, c1] - c[r0][:, c1] - c[r1][:, c0] + c[r0][:, c0]) / area
        else:
            px = px[rows][:, cols]
        tiles.append((path, px))
    grid = [tiles[i:i + args.cols] for i in range(0, len(tiles), args.cols)]
    width = max(sum(t.shape[1] for _, t in row) for row in grid)
    sheet = np.zeros((args.height * len(grid), width, 4), np.float32)
    sheet[..., 3] = 1
    legend = []
    for r, row in enumerate(grid):
        x = 0
        for c, (path, t) in enumerate(row):
            sheet[r * args.height:(r + 1) * args.height, x:x + t.shape[1]] = t
            legend.append(f'row {r + 1} col {c + 1}: {os.path.basename(path)}')
            x += t.shape[1]
    out = bpy.data.images.new('sheet', width, sheet.shape[0], alpha=False)
    out.pixels.foreach_set(sheet[::-1].ravel())
    out.filepath_raw, out.file_format = os.path.abspath(args.out), 'PNG'
    out.save()
    print(f'[sheet] {args.out}: {width} x {sheet.shape[0]}')
    for line in legend:
        print('[sheet]  ' + line)


main()
