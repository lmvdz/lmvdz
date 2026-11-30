"""Turn each reference image into a coloured point cloud (binary PLY) for pointcloud-kernel.

Plane layout: x in [-1.6, 1.6], y in [-0.9, 0.9] for a 16:9 frame (square images use the
centre 1.8 x 1.8), z toward the camera from monocular depth. Colours are screen-blended onto
GitHub's dark background so black ink vanishes into #0d1117; light-paper references are
inverted (neutral tones only) so the ink becomes light and the paper becomes empty space.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
REFS = ROOT.parent / "refs"
OUT = ROOT / "clouds"
N_POINTS = 600_000
HALF_W, HALF_H = 1.6, 0.9
DEPTH_SCALE = 0.55
WORK_W = 1280
BG = np.array([13, 17, 23], np.float32) / 255.0
# Per reference: depth relief scale multiplier (the logo is a flat print).
RELIEF = {1: 0.25, 2: 1.0, 3: 0.8, 4: 1.0, 5: 1.0, 6: 1.0, 7: 0.9, 8: 0.9, 9: 0.9}
SQUARE_ZOOM = 1.1


def depth_maps(images: list[Image.Image]) -> list[np.ndarray]:
    import torch
    from transformers import pipeline

    pipe = pipeline(
        "depth-estimation",
        model="depth-anything/Depth-Anything-V2-Large-hf",
        device=0 if torch.cuda.is_available() else -1,
    )
    out = []
    for im in images:
        d = pipe(im)["predicted_depth"].squeeze().float().cpu().numpy()
        d = np.array(Image.fromarray(d).resize(im.size, Image.BICUBIC))
        lo, hi = np.percentile(d, [2, 98])
        out.append(np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1))
    return out


def cached_depths(images: list[Image.Image]) -> list[np.ndarray]:
    cache = OUT / "depth.npz"
    if cache.exists():
        z = np.load(cache)
        return [z[f"d{i}"] for i in range(len(images))]
    ds = depth_maps(images)
    np.savez_compressed(cache, **{f"d{i}": d for i, d in enumerate(ds)})
    return ds


def luma(c: np.ndarray) -> np.ndarray:
    return c @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def prepare(idx: int, im: Image.Image, depth: np.ndarray, rng: np.random.Generator) -> None:
    rgb = np.asarray(im, np.float32) / 255.0
    h, w, _ = rgb.shape
    # Sample the paper colour inside any thin printed frame line.
    m = max(h, w) // 40
    ring = np.concatenate([rgb[m:m + 8].reshape(-1, 3), rgb[-m - 8:-m].reshape(-1, 3),
                           rgb[:, m:m + 8].reshape(-1, 3), rgb[:, -m - 8:-m].reshape(-1, 3)])
    paper = np.median(ring, axis=0)
    light_paper = luma(paper) > 0.5
    lum = luma(rgb)
    if light_paper:
        # The printed frame line and anything outside it are paper too.
        frame = np.zeros((h, w), bool)
        frame[:m] = frame[-m:] = True
        frame[:, :m] = frame[:, -m:] = True
        # Ink is darker than the paper; the paper's own glow gradient stays out.
        dark = np.clip((luma(paper) - 0.18 - lum) / 0.25, 0, 1)
        sat = rgb.max(-1) - rgb.min(-1)
        accent = np.clip((sat - 0.3) / 0.2, 0, 1) * (np.linalg.norm(rgb - paper, axis=-1) > 0.3)
        mask = np.maximum(dark, accent) * ~frame
        s = np.clip((sat - 0.15) / 0.35, 0, 1)[..., None]
        inv = ((1.0 - lum) ** 1.4)[..., None] * np.array([0.86, 0.84, 0.79], np.float32)
        col = inv * (1 - s) + rgb * s
    else:
        mask = np.clip((lum - 0.035) / 0.22, 0, 1)
        col = rgb
    # Rounded-rectangle vignette: the picture dissolves into the page instead of ending at an edge.
    u = (np.arange(w, dtype=np.float32) + 0.5) / w * 2 - 1
    v = (np.arange(h, dtype=np.float32) + 0.5) / h * 2 - 1
    r = (np.abs(u)[None, :] ** 4 + np.abs(v)[:, None] ** 4) ** 0.25
    vig = np.clip((0.97 - r) / 0.3, 0, 1)
    vig = vig * vig * (3 - 2 * vig)
    mask = mask * vig
    col = col * np.sqrt(vig)[..., None]
    # Screen onto the page background: black -> #0d1117, so dark ink sinks into the page.
    col = 1.0 - (1.0 - BG) * (1.0 - np.clip(col, 0, 1))
    gy, gx = np.gradient(lum)
    edge = np.clip(np.hypot(gx, gy) * 12, 0, 1)
    weight = mask * (0.15 + luma(col) ** 0.9 + 0.6 * edge)
    p = weight.ravel().astype(np.float64)
    p /= p.sum()
    pick = rng.choice(p.size, size=N_POINTS, p=p)
    py, px = np.divmod(pick, w)
    jx = rng.random(N_POINTS, np.float32)
    jy = rng.random(N_POINTS, np.float32)
    half_x, half_y = (HALF_H * SQUARE_ZOOM, HALF_H * SQUARE_ZOOM) if w == h else (HALF_W, HALF_H)
    x = ((px + jx) / w * 2 - 1) * half_x
    y = (1 - (py + jy) / h * 2) * half_y
    z = (depth[py, px] - 0.5) * DEPTH_SCALE * RELIEF[idx]
    c = np.clip(col[py, px] * 255 + 0.5, 0, 255).astype(np.uint8)
    rec = np.empty(N_POINTS, dtype=[("x", "<f4"), ("y", "<f4"), ("z", "<f4"),
                                     ("red", "u1"), ("green", "u1"), ("blue", "u1"),
                                     ("alpha", "u1")])
    rec["x"], rec["y"], rec["z"] = x, y, z
    rec["red"], rec["green"], rec["blue"] = c[:, 0], c[:, 1], c[:, 2]
    # Scene id for the point script: alpha = id * 16 / 255.
    rec["alpha"] = idx * 16
    header = (
        "ply\nformat binary_little_endian 1.0\n"
        f"element vertex {N_POINTS}\n"
        "property float x\nproperty float y\nproperty float z\n"
        "property uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\n"
        "end_header\n"
    )
    path = OUT / f"ref{idx:02d}.ply"
    with open(path, "wb") as f:
        f.write(header.encode("ascii"))
        f.write(rec.tobytes())
    print(f"{path.name}: paper={'light' if light_paper else 'dark'} "
          f"coverage={float((mask > 0.5).mean()):.2f}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(REFS.glob("*.png"))
    images = []
    for f in files:
        im = Image.open(f).convert("RGB")
        im = im.resize((WORK_W, round(im.height * WORK_W / im.width)), Image.LANCZOS)
        images.append(im)
    depths = cached_depths(images)
    rng = np.random.default_rng(1337)
    for i, (im, d) in enumerate(zip(images, depths), start=1):
        prepare(i, im, d, rng)
        Image.fromarray((d * 255).astype(np.uint8)).save(OUT / f"depth{i:02d}.png")


if __name__ == "__main__":
    sys.exit(main())
