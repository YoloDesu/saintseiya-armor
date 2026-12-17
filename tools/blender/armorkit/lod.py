"""Canonical 3-tier procedural LOD profiles shared by all twelve Gold Cloth builds.

All LOD levels are rebuilt parametrically in sheet space (`kit.DETAIL`), NEVER produced by
global mesh decimation (which tilts metallic normals by 30-45 deg and folds bevels).

Standard profiles established from the Sagittarius Classic baseline (commit c0f3131):
  - LOD0 (Full,   DETAIL=0.50): Hero desktop & macro close-up inspection (zero perceptible loss)
  - LOD1 (Medium, DETAIL=1.35): Balanced desktop / iGPU / progressive first-paint before LOD0
  - LOD2 (Lite,   DETAIL=2.80): Mobile & low-VRAM devices (< 220 MB VRAM @ 1080p, 180 fps cap)
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class LodProfile:
    id: str
    name: str
    detail: float
    suffix: str
    draco_pos_bits: int
    draco_normal_bits: int
    draco_color_bits: int
    draco_level: int
    budget_tris_max: int
    budget_glb_mib_max: float
    budget_vram_1080p_mb_max: float
    intended_use: str


LOD0 = LodProfile(
    id='lod0',
    name='Full (Hero Close-up)',
    detail=0.5,
    suffix='',
    draco_pos_bits=16,
    draco_normal_bits=12,
    draco_color_bits=8,
    draco_level=10,
    budget_tris_max=4_200_000,
    budget_glb_mib_max=11.0,
    budget_vram_1080p_mb_max=420.0,
    intended_use='Desktop with dedicated GPU and macro close-up inspection (zero perceptible visual loss)',
)

LOD1 = LodProfile(
    id='lod1',
    name='Medium (Balanced / Progressive)',
    detail=1.35,
    suffix='-medium',
    draco_pos_bits=16,
    draco_normal_bits=12,
    draco_color_bits=8,
    draco_level=10,
    budget_tris_max=1_650_000,
    budget_glb_mib_max=5.5,
    budget_vram_1080p_mb_max=350.0,
    intended_use='Laptops, integrated GPUs, or instant progressive first-paint before promoting to LOD0',
)

LOD2 = LodProfile(
    id='lod2',
    name='Lite (Mobile / Low-VRAM)',
    detail=2.8,
    suffix='-lite',
    draco_pos_bits=16,
    draco_normal_bits=12,
    draco_color_bits=8,
    draco_level=10,
    budget_tris_max=1_200_000,
    budget_glb_mib_max=4.5,
    budget_vram_1080p_mb_max=220.0,
    intended_use='Mobile devices and low-VRAM GPUs (< 220 MB VRAM @ 1080p, no GTAO, 2048px shadows)',
)

LOD_PROFILES = (LOD0, LOD1, LOD2)
LOD_BY_ID = {p.id: p for p in LOD_PROFILES}


def add_lod_arguments(ap):
    """Registers the canonical 3-tier LOD and Draco export CLI arguments on an ArgumentParser."""
    ap.add_argument('--out', help=f'LOD0 Full GLB output path (default DETAIL={LOD0.detail})')
    ap.add_argument('--detail', type=float, default=None,
                    help=f'Override kit DETAIL for --out (default: ARMOR_DETAIL or {LOD0.detail})')
    ap.add_argument('--medium', help=f'LOD1 Medium GLB output path (default DETAIL={LOD1.detail})')
    ap.add_argument('--medium-detail', type=float, default=LOD1.detail,
                    help=f'kit DETAIL of the LOD1 Medium copy (default {LOD1.detail})')
    ap.add_argument('--lite', help=f'LOD2 Lite GLB output path (default DETAIL={LOD2.detail})')
    ap.add_argument('--lite-detail', type=float, default=LOD2.detail,
                    help=f'kit DETAIL of the LOD2 Lite copy (default {LOD2.detail})')
    ap.add_argument('--no-draco', action='store_true', help='export uncompressed GLB (for comparison/debug)')
    ap.add_argument('--draco-pos', type=int, default=LOD0.draco_pos_bits,
                    help=f'Draco position quantization bits (default {LOD0.draco_pos_bits})')
    ap.add_argument('--draco-normal', type=int, default=LOD0.draco_normal_bits,
                    help=f'Draco normal quantization bits (default {LOD0.draco_normal_bits})')
    ap.add_argument('--draco-color', type=int, default=LOD0.draco_color_bits,
                    help=f'Draco color quantization bits (default {LOD0.draco_color_bits})')
    ap.add_argument('--enforce-budget', action='store_true',
                    help='fail build if exported tris or GLB size exceeds the LOD profile budget')
    return ap


def check_lod_budget(lod_id, tris, size_bytes, *, enforce=False):
    """Compares exported triangle count and GLB size against the canonical LOD budget."""
    prof = LOD_BY_ID[lod_id]
    mib = size_bytes / (1024 * 1024)
    warnings = []
    if tris > prof.budget_tris_max:
        warnings.append(f'{prof.id} tris {tris:,} > budget {prof.budget_tris_max:,}')
    if mib > prof.budget_glb_mib_max:
        warnings.append(f'{prof.id} size {mib:.2f} MiB > budget {prof.budget_glb_mib_max:.2f} MiB')
    status = 'OVER-BUDGET' if warnings else 'OK'
    print(f'[budget:{prof.id}] {tris:,} / {prof.budget_tris_max:,} tris | '
          f'{mib:.2f} / {prof.budget_glb_mib_max:.2f} MiB -> {status}', flush=True)
    if warnings and enforce:
        raise AssertionError('LOD budget exceeded: ' + '; '.join(warnings))
    return warnings
