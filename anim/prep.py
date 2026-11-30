"""Turn the reference images into coloured point clouds (binary PLY) for pointcloud-kernel.

Frame layout: a 16:9 image spans x in [-1.6, 1.6], y in [-0.9, 0.9]; z comes from monocular
depth. The dragon fills the frame; the close-up and the mark are built inside the small window
of the dragon the camera zooms into (centre FOCUS, 1 / ZOOM of the frame), so morphs between
them happen while the object is scaled up by ZOOM.

Colours are measured against each image's own paper and blended onto GitHub's dark page, so
paper and black ink vanish into #0d1117. The mark is printed on light paper, so its neutral
tones are inverted (black scales become light) while its red stays red.
"""

from __future__ import annotations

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
# Zoom target on the dragon, in frame units (image uv (0.58, 0.40)), and the zoom factor.
FOCUS = np.array([(0.58 * 2 - 1) * HALF_W, (1 - 0.40 * 2) * HALF_H], np.float32)
ZOOM = 4.0
# name: (file, relief, placed inside the zoom window, size of a square image in frame heights)
ASSETS = {
    "dragon": ("dragon.png", 0.5, False, 1.0),
    "closeup": ("closeup.png", 0.35, True, 1.0),
    "logo": ("logo.png", 0.25, True, 1.3),
}


def depth_map(im: Image.Image) -> np.ndarray:
    import torch
    from transformers import pipeline

    pipe = pipeline(
        "depth-estimation",
        model="depth-anything/Depth-Anything-V2-Large-hf",
        device=0 if torch.cuda.is_available() else -1,
    )
    d = pipe(im)["predicted_depth"].squeeze().float().cpu().numpy()
    d = np.array(Image.fromarray(d).resize(im.size, Image.BICUBIC))
    lo, hi = np.percentile(d, [2, 98])
    return np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1)


def cached_depth(name: str, im: Image.Image) -> np.ndarray:
    cache = OUT / f"depth_{name}.npy"
    if cache.exists():
        return np.load(cache)
    d = depth_map(im)
    np.save(cache, d)
    return d


def luma(c: np.ndarray) -> np.ndarray:
    return c @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def prepare(name: str, rng: np.random.Generator) -> None:
    file, relief, zoomed, square = ASSETS[name]
    im = Image.open(REFS / file).convert("RGB")
    im = im.resize((WORK_W, round(im.height * WORK_W / im.width)), Image.LANCZOS)
    depth = cached_depth(name, im)
    rgb = np.asarray(im, np.float32) / 255.0
    h, w, _ = rgb.shape
    # The paper colour, sampled inside any thin printed frame line.
    m = max(h, w) // 40
    ring = np.concatenate([rgb[m:m + 8].reshape(-1, 3), rgb[-m - 8:-m].reshape(-1, 3),
                           rgb[:, m:m + 8].reshape(-1, 3), rgb[:, -m - 8:-m].reshape(-1, 3)])
    paper = np.median(ring, axis=0)
    lum = luma(rgb)
    if luma(paper) > 0.5:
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
        # Only what is brighter than the paper; the paper itself becomes the page.
        mask = np.clip((lum - luma(paper) - 0.04) / 0.2, 0, 1)
        col = np.clip((rgb - paper) / (1 - paper), 0, 1)
    # Rounded-rectangle vignette: the picture dissolves into the page instead of ending at an edge.
    u = (np.arange(w, dtype=np.float32) + 0.5) / w * 2 - 1
    v = (np.arange(h, dtype=np.float32) + 0.5) / h * 2 - 1
    r = (np.abs(u)[None, :] ** 4 + np.abs(v)[:, None] ** 4) ** 0.25
    vig = np.clip((0.97 - r) / 0.3, 0, 1)
    vig = vig * vig * (3 - 2 * vig)
    mask = mask * vig
    col = col * np.sqrt(vig)[..., None]
    # Screen onto the page background: black -> #0d1117.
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
    half_x, half_y = (HALF_H * square, HALF_H * square) if w == h else (HALF_W, HALF_H)
    x = ((px + jx) / w * 2 - 1) * half_x
    y = (1 - (py + jy) / h * 2) * half_y
    z = (depth[py, px] - 0.5) * DEPTH_SCALE * relief
    if zoomed:
        x, y, z = FOCUS[0] + x / ZOOM, FOCUS[1] + y / ZOOM, z / ZOOM
    c = np.clip(col[py, px] * 255 + 0.5, 0, 255).astype(np.uint8)
    rec = np.empty(N_POINTS, dtype=[("x", "<f4"), ("y", "<f4"), ("z", "<f4"),
                                     ("red", "u1"), ("green", "u1"), ("blue", "u1")])
    rec["x"], rec["y"], rec["z"] = x, y, z
    rec["red"], rec["green"], rec["blue"] = c[:, 0], c[:, 1], c[:, 2]
    header = (
        "ply\nformat binary_little_endian 1.0\n"
        f"element vertex {N_POINTS}\n"
        "property float x\nproperty float y\nproperty float z\n"
        "property uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n"
    )
    path = OUT / f"{name}.ply"
    with open(path, "wb") as f:
        f.write(header.encode("ascii"))
        f.write(rec.tobytes())
    print(f"{path.name}: paper={paper.round(2)} coverage={float((mask > 0.5).mean()):.2f}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1337)
    for name in ASSETS:
        prepare(name, rng)


if __name__ == "__main__":
    sys.exit(main())
