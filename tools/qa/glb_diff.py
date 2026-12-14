"""Triangles per mesh node of two GLBs, and the nodes that differ. Reads only the GLB's JSON chunk
(no dependencies). Used to prove that a change touched only the pieces it meant to.

    git show HEAD:public/models/sagittarius-classic.glb > tmp/antes.glb
    python tools/qa/glb_diff.py tmp/antes.glb public/models/sagittarius-classic.glb --expect peitoral

--expect lists the nodes allowed to change (comma-separated); any other difference exits with 1.
"""
import argparse
import json
import os
import struct
import sys


def nodes(path):
    with open(path, 'rb') as fh:
        data = fh.read()
    magic, _, _ = struct.unpack_from('<III', data, 0)
    if magic != 0x46546C67:
        sys.exit(f'{path}: not a GLB file')
    length, _ = struct.unpack_from('<II', data, 12)
    doc = json.loads(data[20:20 + length])
    out = {}
    for n in doc.get('nodes', []):
        if 'mesh' in n:
            prims = doc['meshes'][n['mesh']]['primitives']
            out[n.get('name', '?')] = sum(doc['accessors'][p['indices']]['count'] // 3 for p in prims)
    return out, os.path.getsize(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('before')
    ap.add_argument('after')
    ap.add_argument('--expect', default='', help='nodes allowed to change, comma-separated')
    args = ap.parse_args()
    a, size_a = nodes(args.before)
    b, size_b = nodes(args.after)
    changed = [n for n in sorted(set(a) | set(b)) if a.get(n) != b.get(n)]
    for n in changed:
        print(f'  {n:24s} {a.get(n, 0):>11,} -> {b.get(n, 0):>11,}')
    print(f'changed nodes: {", ".join(changed) or "none"}')
    print(f'total triangles {sum(a.values()):,} -> {sum(b.values()):,} | size {size_a / 1e6:.2f} MB -> {size_b / 1e6:.2f} MB')
    if args.expect:
        allowed = {n.strip() for n in args.expect.split(',') if n.strip()}
        stray = [n for n in changed if n not in allowed]
        if stray:
            print(f'unexpected changes: {", ".join(stray)}')
            sys.exit(1)


if __name__ == '__main__':
    main()
