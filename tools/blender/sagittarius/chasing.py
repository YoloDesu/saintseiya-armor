"""Die-struck leaves for the classic statue. Dimensions in mm on the supporting sheet."""
import numpy as np

from armorkit import kit


def leaf(surface, height, controls, side=1, slot='trim'):
    """Cubic Bézier runs. Each control gives x, y, half-width and crown height.

    Sweep a folded section with a narrow polished crest, two hollow-ground
    faces and rounded shoulders. The buried sole closes independently of the
    plate. Separate mirror transforms keep the bevels and winding symmetric.
    """
    points = np.asarray(controls, float)
    if (len(points) - 1) % 3:
        raise ValueError("A cubic run needs three more controls after its start")
    rows = []
    for i in range(0, len(points) - 1, 3):
        p = points[i:i + 4]
        length = np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1).sum()
        n = kit.dense(int(np.clip(length / 1.15, 14, 88)), max(7, int(length / 4)))
        t = np.arange(n + (i + 4 == len(points)))[:, None] / n
        u = 1 - t
        path = u**3 * p[0] + 3 * u**2 * t * p[1] + 3 * u * t**2 * p[2] + t**3 * p[3]
        tangent = u**2 * (p[1] - p[0]) + 2*u*t * (p[2] - p[1]) + t**2 * (p[3] - p[2])
        normal = tangent[:, [1, 0]] * [-1, 1]
        normal /= np.linalg.norm(normal, axis=1, keepdims=True)
        rows.append((path, normal))
    path, normal = (np.vstack(col) for col in zip(*rows))
    # Never take the outer shoulder through the centre of curvature.
    ds = np.linalg.norm(np.diff(path[:, :2], axis=0), axis=1)
    turn = np.linalg.norm(np.diff(normal, axis=0), axis=1)
    radius = ds / np.maximum(1e-8, turn)
    width = np.minimum(path[:, 2], .77 * np.minimum(np.r_[radius[0], radius], np.r_[radius, radius[-1]]))
    half = [(0, 1), (.07, .995), (.15, .974), (.33, .885), (.58, .78),
            (.83, .71), (.938, .66), (.989, .56), (1, .42), (.985, .13), (.91, 0)]
    if kit.DETAIL > 1:
        half = [half[i] for i in (0, 2, 4, 6, 8, 10)]
    section = np.array([(-x, z) for x, z in half[:0:-1]] + half)
    m = len(section)
    xy = path[:, None, :2] + normal[:, None, :] * width[:, None, None] * section[None, :, :1]
    z = (path[:, 3:4] + .72) * section[:, 1] - .72
    vertices = np.dstack([xy, z]).reshape(-1, 3).tolist()
    faces = []
    for i in range(len(path) - 1):
        a = i * m
        for j in range(m):
            k = (j + 1) % m
            faces.append((a+j, a+m+j, a+m+k, a+k))
    # A fan per end, avoiding n-gon tessellation at the thin tips.
    for row, reverse in [(0, False), (len(path)-1, True)]:
        start = row * m
        pole = len(vertices)
        vertices.append([*path[row, :2], .32 * path[row, 3]])
        for j in range(m):
            f = (pole, start+j, start+(j+1) % m)
            faces.append(f[::-1] if reverse else f)
    g = kit.Geo(np.array(vertices) * .001 + [0, 0, height], faces, slot)
    return surface.wrap(g if side > 0 else g.mirror_x())
