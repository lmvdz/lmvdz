"""Build the two point clouds of the loop (binary PLY with a per-point code in alpha).

dragon.ply  the serpent, x in [-1.6, 1.6], y in [-0.9, 0.9], z from monocular depth. Inside the
            zoom window around FOCUS it is sampled as densely as the scale field below, so the
            two clouds carry the same mass there and the morph between them stays local.
field.ply   identical outside the window; inside it, a field of the mark's own scales laid on
            the mark's lattice, sized to the dragon's scales at ZOOM. The sites of the mark keep
            the mark's exact pixels; every other site gets a copy of one of the mark's full
            scales, so fading the outer sites leaves exactly the Dagon mark.

Alpha codes (read by piece.pcks): 255 dragon; 5 the field's net between scales; 200 mark scale; 201, 202 the two red scales;
10 + 4 * ring + jitter for scales outside the mark (ring 0 hugs the mark, higher rings sit
further out and fade first).

Colours are measured against each image's paper and blended onto GitHub's dark page (#0d1117);
the mark is ink on light paper, so its neutral tones are inverted and its red is kept.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import scipy.ndimage as ndi
from PIL import Image

ROOT = Path(__file__).resolve().parent
REFS = ROOT.parent / "refs"
OUT = ROOT / "clouds"
HALF_W, HALF_H = 1.6, 0.9
BG = np.array([13, 17, 23], np.float32) / 255.0
CREAM = np.array([0.86, 0.84, 0.79], np.float32)
# The dragon's light net, for the field's net lines.
NET = np.array([0.9, 0.88, 0.82], np.float32)
# Share of the field window's points on scales; the rest draw the net between them.
SCALE_SHARE = 0.6
# Zoom target on the dragon (image uv (0.73, 0.60), the lower right loop, where the body fills
# the whole zoomed frame and its scales run in rows like the mark's) and the zoom at which the
# dragon's scale pitch matches the mark's.
FOCUS = np.array([(0.73 * 2 - 1) * HALF_W, (1 - 0.60 * 2) * HALF_H], np.float32)
ZOOM = 6.0
# Window around FOCUS, in object units: the frame at ZOOM plus room for the creep and the dive.
WIN = np.array([HALF_W / ZOOM * 1.3, HALF_H / ZOOM * 1.3], np.float32)
N_OUT = 400_000
N_IN = 400_000
DEPTH_SCALE = 0.55 * 0.5
# The mark: lattice of scale centres in logo pixels, x = X0 + DX * i, y = Y0 + DY * j, i + j odd.
X0, Y0, DX, DY = 513.0, 504.5, 115.5, 63.3
MARK_RADIUS, MARK_HALF_COLS = 5, 3      # sites with |i| + |j| <= 5 and |i| <= 3
CUT_X = (169.0, 854.0)                  # vertical sides of the hexagon
RED_SITES = {(-1, 0): 201, (0, 1): 202}
MARK_PX = 1.5 / 751.0                   # logo pixel -> frame units (hexagon 1.5 units tall)


def luma(c: np.ndarray) -> np.ndarray:
    return c @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def screen_on_page(col: np.ndarray) -> np.ndarray:
    """Black -> #0d1117, white stays white."""
    return 1.0 - (1.0 - BG) * (1.0 - np.clip(col, 0, 1))


def dragon_depth(im: Image.Image) -> np.ndarray:
    cache = OUT / "depth_dragon.npy"
    if cache.exists():
        return np.load(cache)
    import torch
    from transformers import pipeline

    pipe = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Large-hf",
                    device=0 if torch.cuda.is_available() else -1)
    small = im.resize((1280, round(im.height * 1280 / im.width)), Image.LANCZOS)
    d = pipe(small)["predicted_depth"].squeeze().float().cpu().numpy()
    d = np.array(Image.fromarray(d).resize(im.size, Image.BICUBIC))
    lo, hi = np.percentile(d, [2, 98])
    d = np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1)
    np.save(cache, d)
    return d


def sample(weight: np.ndarray, n: int, rng: np.random.Generator):
    p = weight.ravel().astype(np.float64)
    p /= p.sum()
    pick = rng.choice(p.size, size=n, p=p)
    py, px = np.divmod(pick, weight.shape[1])
    return py, px, rng.random(n, np.float32), rng.random(n, np.float32)


def dragon_points(rng: np.random.Generator):
    im = Image.open(REFS / "dragon.png").convert("RGB")
    depth = dragon_depth(im)
    rgb = np.asarray(im, np.float32) / 255.0
    h, w, _ = rgb.shape
    m = max(h, w) // 40
    ring = np.concatenate([rgb[m:m + 8].reshape(-1, 3), rgb[-m - 8:-m].reshape(-1, 3),
                           rgb[:, m:m + 8].reshape(-1, 3), rgb[:, -m - 8:-m].reshape(-1, 3)])
    paper = np.median(ring, axis=0)
    lum = luma(rgb)
    # Only what is brighter than the paper; the paper itself becomes the page.
    mask = np.clip((lum - luma(paper) - 0.04) / 0.2, 0, 1)
    col = np.clip((rgb - paper) / (1 - paper), 0, 1)
    u = (np.arange(w, dtype=np.float32) + 0.5) / w * 2 - 1
    v = (np.arange(h, dtype=np.float32) + 0.5) / h * 2 - 1
    r = (np.abs(u)[None, :] ** 4 + np.abs(v)[:, None] ** 4) ** 0.25
    vig = np.clip((0.97 - r) / 0.3, 0, 1)
    vig = vig * vig * (3 - 2 * vig)
    col = screen_on_page(col * np.sqrt(vig)[..., None])
    gy, gx = np.gradient(lum)
    weight = mask * vig * (0.15 + luma(col) ** 0.9 + 0.6 * np.clip(np.hypot(gx, gy) * 12, 0, 1))
    fx = u[None, :] * HALF_W
    fy = -v[:, None] * HALF_H
    inside = (np.abs(fx - FOCUS[0]) < WIN[0]) & (np.abs(fy - FOCUS[1]) < WIN[1])
    clouds = []
    for sel, n in ((~inside, N_OUT), (inside, N_IN)):
        py, px, jx, jy = sample(weight * sel, n, rng)
        x = ((px + jx) / w * 2 - 1) * HALF_W
        y = (1 - (py + jy) / h * 2) * HALF_H
        z = (depth[py, px] - 0.5) * DEPTH_SCALE
        clouds.append((x, y, z, col[py, px], np.full(n, 255, np.uint8)))
    return clouds


def field_points(rng: np.random.Generator):
    logo = np.asarray(Image.open(REFS / "logo.png").convert("RGB"), np.float32) / 255.0
    lum = luma(logo)
    sat = logo.max(-1) - logo.min(-1)
    lab, _ = ndi.label((lum < 0.55) | (sat > 0.35))
    # Scale blobs of the mark, keyed by lattice site.
    blobs = {}
    for k in range(1, lab.max() + 1):
        ys, xs = np.nonzero(lab == k)
        if len(xs) < 2000:
            continue
        i = round((xs.mean() - X0) / DX)
        j = round((ys.mean() - Y0) / DY)
        if abs(i) == MARK_HALF_COLS:  # a cut scale's centroid sits inside its true centre
            i = int(np.sign(xs.mean() - X0)) * MARK_HALF_COLS
        blobs[(i, j)] = (xs - (X0 + DX * i), ys - (Y0 + DY * j), logo[ys, xs])
    # Copies for the outer sites: full, uncut, neutral scales only.
    full = [b for site, b in blobs.items() if abs(site[0]) < MARK_HALF_COLS and site not in RED_SITES]
    # Inverted neutral ink, red kept.
    def ink(c):
        s = np.clip((c.max(-1) - c.min(-1) - 0.15) / 0.35, 0, 1)[:, None]
        inv = ((1.0 - luma(c)) ** 1.4)[:, None] * CREAM
        return screen_on_page(inv * (1 - s) + c * s)

    # Field window in logo pixels around the mark's centre.
    hx = WIN[0] * ZOOM / MARK_PX
    hy = WIN[1] * ZOOM / MARK_PX
    xs_all, ys_all, cs_all, codes_all, dome_all = [], [], [], [], []
    # Which logo pixels of the window are covered by a scale; the rest is the net between them.
    cw, ch = int(2 * hx) + 1, int(2 * hy) + 1
    covered = np.zeros((ch, cw), bool)
    for j in range(-int(hy / DY) - 2, int(hy / DY) + 3):
        for i in range(-int(hx / DX) - 2, int(hx / DX) + 3):
            if (i + j) % 2 == 0:
                continue
            cx, cy = X0 + DX * i, Y0 + DY * j
            mark = abs(i) + abs(j) <= MARK_RADIUS and abs(i) <= MARK_HALF_COLS
            if mark and abs(i) < MARK_HALF_COLS:
                ox, oy, c = blobs[(i, j)]
                if (i, j) in RED_SITES:
                    # Black ink like its neighbours until the red flickers in (piece.pcks).
                    c = np.full_like(c, 0.07) + (rng.random((len(c), 1), np.float32) - 0.5) * 0.06
            else:
                ox, oy, c = full[rng.integers(len(full))]
            x, y = cx + ox, cy + oy
            keep = (np.abs(x - X0) < hx) & (np.abs(y - Y0) < hy)
            if not keep.any():
                continue
            ring = max(abs(i) + abs(j) - MARK_RADIUS, abs(i) - MARK_HALF_COLS, 0)
            jitter = (i * 7 + j * 13) % 4
            outer = 10 + 4 * min(ring, 20) + jitter
            if mark:
                inside_cut = (x >= CUT_X[0]) & (x <= CUT_X[1])
                code = np.where(inside_cut, RED_SITES.get((i, j), 200), outer)
            else:
                code = np.full(len(x), outer)
            # Each scale is a shallow dome.
            dome = np.clip(1 - (ox / 92.0) ** 2 - (oy / 60.0) ** 2, 0, 1)
            xs_all.append(x[keep]); ys_all.append(y[keep]); cs_all.append(ink(c[keep]))
            codes_all.append(code[keep]); dome_all.append(dome[keep])
            covered[(y[keep] - (Y0 - hy)).astype(int), (x[keep] - (X0 - hx)).astype(int)] = True
    x = np.concatenate(xs_all); y = np.concatenate(ys_all); c = np.concatenate(cs_all)
    code = np.concatenate(codes_all).astype(np.uint8); dome = np.concatenate(dome_all)
    weight = 0.15 + luma(c) ** 0.9
    n_scales = int(N_IN * SCALE_SHARE)
    pick = rng.choice(len(x), size=n_scales, p=weight / weight.sum())
    # The net: light lines like the dragon's, code 5. The dragon's net morphs onto it, then it
    # fades while the scales fill in (piece.pcks).
    # Grey scales are stippled; their speckles are not net.
    covered = ndi.binary_fill_holes(covered)
    gy, gx = np.nonzero(~covered)
    gpick = rng.integers(len(gx), size=N_IN - n_scales)
    px = np.concatenate([x[pick], gx[gpick] + (X0 - hx)])
    py = np.concatenate([y[pick], gy[gpick] + (Y0 - hy)])
    pc = np.concatenate([c[pick], np.tile(screen_on_page(NET), (N_IN - n_scales, 1))])
    pcode = np.concatenate([code[pick], np.full(N_IN - n_scales, 5, np.uint8)])
    pz = np.concatenate([dome[pick] * 0.06, np.zeros(N_IN - n_scales, np.float32)])
    jx = rng.random(N_IN, np.float32) - 0.5
    jy = rng.random(N_IN, np.float32) - 0.5
    fx = (px + jx - X0) * MARK_PX
    fy = -(py + jy - Y0) * MARK_PX
    return (FOCUS[0] + fx / ZOOM, FOCUS[1] + fy / ZOOM, pz / ZOOM, pc, pcode)


def write_ply(path: Path, parts) -> None:
    n = sum(len(p[0]) for p in parts)
    rec = np.empty(n, dtype=[("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("red", "u1"),
                             ("green", "u1"), ("blue", "u1"), ("alpha", "u1")])
    rec["x"] = np.concatenate([p[0] for p in parts])
    rec["y"] = np.concatenate([p[1] for p in parts])
    rec["z"] = np.concatenate([p[2] for p in parts])
    c = np.clip(np.concatenate([p[3] for p in parts]) * 255 + 0.5, 0, 255).astype(np.uint8)
    rec["red"], rec["green"], rec["blue"] = c[:, 0], c[:, 1], c[:, 2]
    rec["alpha"] = np.concatenate([p[4] for p in parts])
    header = (
        "ply\nformat binary_little_endian 1.0\n"
        f"element vertex {n}\n"
        "property float x\nproperty float y\nproperty float z\n"
        "property uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\n"
        "end_header\n"
    )
    with open(path, "wb") as f:
        f.write(header.encode("ascii"))
        f.write(rec.tobytes())
    print(f"{path.name}: {n} points")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1337)
    outside, inside = dragon_points(rng)
    write_ply(OUT / "dragon.ply", [outside, inside])
    write_ply(OUT / "field.ply", [outside, field_points(rng)])
    print(f"focus {FOCUS.round(4).tolist()} zoom {ZOOM}")
    for (i, j), code in RED_SITES.items():
        fx, fy = (DX * i) * MARK_PX, -(DY * j) * MARK_PX
        print(f"red {code}: object ({FOCUS[0] + fx / ZOOM:.4f}, {FOCUS[1] + fy / ZOOM:.4f})")


if __name__ == "__main__":
    sys.exit(main())
