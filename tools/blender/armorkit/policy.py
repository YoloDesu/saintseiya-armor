"""Approval policy shared by the three audit stages: base geometry, evaluated geometry (Depsgraph)
and the exported GLB. See docs/pipeline-das-armaduras.md, section 8.3.

Every measured check ends in one of five statuses:

    PASS             measured and clean
    WARNING          measured, not clean, but the check never blocks (risk to look at)
    FAIL             measured and broken: the build stops
    NOT_CHECKED      the check did not run (deep BVH checks off, data not available). Never zero.
    KNOWN_EXCEPTION  a blocking check on a legacy node that measured exactly its registered count

Known exceptions live in a per-armor JSON file (sagittarius/audit_exceptions.json). Each entry
names one legacy node, one blocking check, and the exact count per stage and LOD profile, with
the reason. Anything above the count fails; anything below is a WARNING asking to lower the
registered count, so the slack can never hide a new defect. Pieces outside the file's
`legacy_nodes` list cannot have exceptions at all. `absolute=True` ignores every exception.
"""
import json
import os

PASS = 'PASS'
WARNING = 'WARNING'
FAIL = 'FAIL'
NOT_CHECKED = 'NOT_CHECKED'
KNOWN_EXCEPTION = 'KNOWN_EXCEPTION'

STAGES = ('base', 'evaluated', 'glb')
PROFILES = ('lod0', 'lod1', 'lod2')

# check -> (severity when the measure is above zero, description)
CHECKS = {
    'empty_mesh': (FAIL, 'mesh object without triangles'),
    'open_edges': (FAIL, 'openings in a surface that must be closed (after welding coincident vertices; '
                         'in the GLB also after pairing proven Draco seams)'),
    'nonmanifold_edges': (FAIL, 'edges shared by three or more triangles'),
    'flipped_edges': (FAIL, 'edges whose two triangles disagree on winding'),
    'inverted_components': (FAIL, 'closed components turned inside out (cavities excluded)'),
    'loose_geometry': (FAIL, 'vertices or edges without a face'),
    'degenerate_tris': (FAIL, 'zero-area triangles (in the GLB: those not explained by quantization)'),
    'null_normals': (FAIL, 'corner normals of zero length (NaN in the shader)'),
    'duplicate_verts': (WARNING, 'coincident unwelded vertices in the source mesh'),
    'quantization_collapse': (WARNING, 'triangles smaller than the Draco grid that collapsed to zero area'),
    'unproven_compression': (WARNING, 'primitives declared Draco whose quantization lattice was not found '
                                      '(their seams count as openings)'),
    'normal_vs_winding': (WARNING, 'corner normals pointing against their triangle'),
    'self_intersections': (WARNING, 'intersecting non-adjacent triangles inside one component'),
    'suspicious_intersections': (WARNING, 'same-slot or unexpected intersections between components'),
    'coplanar_mm2': (WARNING, 'coplanar overlap between components (z-fighting), mm^2'),
}
DEEP_CHECKS = ('self_intersections', 'suspicious_intersections', 'coplanar_mm2')
COPLANAR_WARN_MM2 = 1.0
_RANK = {FAIL: 4, WARNING: 3, KNOWN_EXCEPTION: 2, PASS: 1, NOT_CHECKED: 0}


class ExceptionTable:
    """Registered exceptions of one armor (see the module docstring)."""

    def __init__(self, legacy_nodes=(), entries=(), source=None):
        self.legacy_nodes = set(legacy_nodes)
        self.source = source
        self.entries = {}
        for e in entries:
            node, check = e['node'], e['check']
            if node not in self.legacy_nodes:
                raise ValueError(f'{source}: exception for {node} but it is not a legacy node')
            if CHECKS.get(check, (None,))[0] != FAIL:
                raise ValueError(f'{source}: exception for non-blocking or unknown check {check}')
            if not e.get('reason'):
                raise ValueError(f'{source}: exception {node}/{check} has no reason')
            for stage, per_profile in e['limits'].items():
                if stage not in STAGES:
                    raise ValueError(f'{source}: unknown stage {stage} in {node}/{check}')
                for profile, n in per_profile.items():
                    if profile not in PROFILES or not isinstance(n, int) or n <= 0:
                        raise ValueError(f'{source}: bad limit {profile}={n} in {node}/{check}/{stage}')
            if (node, check) in self.entries:
                raise ValueError(f'{source}: duplicate exception {node}/{check}')
            self.entries[(node, check)] = e

    @classmethod
    def load(cls, path):
        if path is None:
            return cls()
        with open(path, encoding='utf-8') as fh:
            doc = json.load(fh)
        return cls(doc.get('legacy_nodes', ()), doc.get('exceptions', ()), source=os.path.basename(path))

    def limit(self, node, check, stage, profile):
        e = self.entries.get((node, check))
        if e is None:
            return None, None
        return e['limits'].get(stage, {}).get(profile), e


def _value(v):
    return None if v is None else (round(float(v), 3) if isinstance(v, float) else int(v))


def evaluate_node(node, stage, metrics, *, exceptions=None, profile=None, absolute=False, limit_stage=None):
    """Statuses of every check of one node in one stage.

    metrics: {check: measured value, or None when the check did not run}. Missing checks are
    not part of that stage. limit_stage: take the registered counts of another stage (an
    uncompressed GLB must match the evaluated geometry exactly); borrowed counts never raise the
    'lower the exception' warning. Returns a list of finding dicts."""
    exceptions = exceptions or ExceptionTable()
    lim_stage = limit_stage or stage
    borrowed = lim_stage != stage
    out = []
    for check, (severity, _desc) in CHECKS.items():
        if check not in metrics:
            continue
        v = _value(metrics[check])
        f = {'node': node, 'stage': stage, 'check': check, 'value': v, 'limit': 0, 'status': PASS, 'note': ''}
        if v is None:
            f['status'] = NOT_CHECKED
            f['limit'] = None
        else:
            bad = v >= COPLANAR_WARN_MM2 if check == 'coplanar_mm2' else v > 0
            if bad and severity == WARNING:
                f['status'] = WARNING
            elif bad:
                lim, entry = (None, None) if absolute else exceptions.limit(node, check, lim_stage, profile)
                if lim is not None and v <= lim:
                    f['status'] = KNOWN_EXCEPTION
                    f['limit'] = lim
                    f['note'] = entry['reason'] + (f' (limits of stage {lim_stage})' if borrowed else '')
                    if v < lim and not borrowed:
                        out.append(dict(f, status=WARNING, check=check + ':stale_limit', limit=lim,
                                        note=f'measured {v} below the registered {lim}: lower the exception'))
                else:
                    f['status'] = FAIL
                    f['limit'] = lim or 0
                    if lim is not None:
                        f['note'] = f'above the registered exception ({lim})'
            elif not absolute and not borrowed:
                lim, _ = exceptions.limit(node, check, stage, profile)
                if lim:
                    out.append(dict(f, status=WARNING, check=check + ':stale_limit', limit=lim,
                                    note=f'defect gone (registered {lim}): remove the exception'))
        out.append(f)
    return out


def summarize(findings):
    """Overall status (worst of FAIL > WARNING > KNOWN_EXCEPTION > PASS) and counts per status."""
    counts = {s: 0 for s in (PASS, WARNING, FAIL, NOT_CHECKED, KNOWN_EXCEPTION)}
    worst = PASS
    for f in findings:
        counts[f['status']] += 1
        if _RANK[f['status']] > _RANK[worst]:
            worst = f['status']
    return worst, counts


def format_finding(f):
    lim = '' if f['limit'] in (None, 0) else f' (limit {f["limit"]})'
    note = f' - {f["note"]}' if f['note'] else ''
    return f'{f["status"]:15s} {f["stage"]:9s} {f["node"]}: {f["check"]} = {f["value"]}{lim}{note}'


def print_findings(findings, prefix='[policy]', show=(FAIL, WARNING, KNOWN_EXCEPTION), max_lines=60):
    worst, counts = summarize(findings)
    print(f'{prefix} result {worst} | ' + ' '.join(f'{k}={v}' for k, v in counts.items()), flush=True)
    shown = [f for f in findings if f['status'] in show]
    shown.sort(key=lambda f: (-_RANK[f['status']], f['stage'], f['node'], f['check']))
    for f in shown[:max_lines]:
        print(f'{prefix} {format_finding(f)}', flush=True)
    if len(shown) > max_lines:
        print(f'{prefix} ... and {len(shown) - max_lines} more', flush=True)
    nc = sorted({(f['stage'], f['check']) for f in findings if f['status'] == NOT_CHECKED})
    if nc:
        print(f'{prefix} NOT_CHECKED: ' + ', '.join(f'{s}/{c}' for s, c in nc), flush=True)
    return worst
