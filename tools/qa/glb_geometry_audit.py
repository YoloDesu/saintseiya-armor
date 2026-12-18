"""Read-only stage 3 audit of an exported cloth GLB (nothing is modified or re-exported).

    blender -b --factory-startup --python-exit-code 1 -P tools/qa/glb_geometry_audit.py -- \\
        public/models/sagittarius-classic.glb tmp/glb-audit.json --profile lod0 --strict

The measures and the approval rules are in tools/blender/armorkit/glb_audit.py and policy.py
(docs/pipeline-das-armaduras.md, 8.3). Per mesh node: open edges after welding coincident
vertices and pairing only proven Draco seams, non-manifold and flipped edges, inverted closed
components, loose vertices, degenerate triangles (quantization collapse kept apart only with
proof), zero normals read from the file, normals against the winding. The node graph is compared
with the armor's contract (pivots, parents, children, materials).

  --profile lod0|lod1|lod2   which registered exceptions apply (inferred from -medium/-lite in the
                             file name when omitted)
  --strict                   exit 1 when the documented policy says FAIL (what the build runs)
  --absolute                 ignore every registered exception (all known defects fail)
  --exceptions PATH          exception table (default: the Sagittarius one)
  --contract PATH            node contract (default: the Sagittarius one); --no-contract skips it
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS_BLENDER = os.path.abspath(os.path.join(HERE, '..', 'blender'))
if TOOLS_BLENDER not in sys.path:
    sys.path.insert(0, TOOLS_BLENDER)

from armorkit import glb_audit, policy  # noqa: E402

SAGITTARIUS = os.path.join(TOOLS_BLENDER, 'sagittarius')


def infer_profile(path):
    name = os.path.basename(path).lower()
    if '-lite' in name:
        return 'lod2'
    if '-medium' in name:
        return 'lod1'
    return 'lod0'


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('src', help='input .glb')
    ap.add_argument('out', help='output .json report')
    ap.add_argument('--profile', choices=policy.PROFILES)
    ap.add_argument('--strict', action='store_true', help='exit 1 when the policy result is FAIL')
    ap.add_argument('--absolute', action='store_true', help='ignore registered exceptions')
    ap.add_argument('--exceptions', default=os.path.join(SAGITTARIUS, 'audit_exceptions.json'))
    ap.add_argument('--contract', default=os.path.join(SAGITTARIUS, 'glb_contract.json'))
    ap.add_argument('--no-contract', action='store_true')
    ap.add_argument('--allow-open', default='', help='comma-separated nodes that are intentional open shells')
    args = ap.parse_args(argv)

    profile = args.profile or infer_profile(args.src)
    exceptions = policy.ExceptionTable.load(args.exceptions if os.path.exists(args.exceptions) else None)
    if args.no_contract:
        contract = False
    elif os.path.exists(args.contract):
        with open(args.contract, encoding='utf-8') as fh:
            contract = json.load(fh)
    else:
        contract = None  # reported as a blocking contract error, never skipped silently
    rep = glb_audit.audit_glb(args.src, contract=contract, exceptions=exceptions, profile=profile,
                              absolute=args.absolute,
                              allowed_open_nodes={n for n in args.allow_open.split(',') if n})
    status = glb_audit.print_glb_report(rep)
    rep.pop('graph', None)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or '.', exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as fh:
        json.dump(rep, fh, indent=1)
    if args.strict and status == policy.FAIL:
        sys.exit(1)


if __name__ == '__main__':
    main()
