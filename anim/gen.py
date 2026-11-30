"""Writes piece.pcks and dust.pcks from one per-reference spec, so both objects share the exact
same schedule: hold 5 s (camera move + motion fields + particles), then a 1.5 s glitch morph
during which every parameter and the camera move ease to the next reference's values.

Loop period T = 9 * 6.5 = 58.5 s. Every time term in the point programs has a period dividing T,
and the last transition returns every parameter and transform to its starting value.
"""

from pathlib import Path

HOLD, MORPH = 5.0, 1.5
ROOT = Path(__file__).resolve().parent

# Per reference. Vectors are (x, y, z, w) params; cam is (scale, position, rotation degrees)
# reached at the end of the hold, eased back to (1, 0, 0) during the following morph.
SPECS = [
    dict(  # 01 scale mark: scales lift in a travelling band and shed sparks; slow tilt
        sweep=(-1, 1, 0, 3), fx=(0.08, 1.2, 0.2, 0),
        wave=(0, 4, -2, 0.1), swirl=(0, 0, 0, 1), fall=(0, 0.2, -0.9, 0.9),
        breathe=(0, 0, 0, 0.3), glow=(0, 0, 0.3, 0), misc=(1, 0, 0, 0),
        dust=(0.12, 0.22, 0.1, 0.08), dust2=(0, 0.15, 0.22, 0.35), radial=(0, 0, 0.12, 0),
        cam=(1.06, (0, 0, 0), (10, -14, 0)),
    ),
    dict(  # 02 beast in the jar: heavy swell, spray erupts off the crest, push in
        sweep=(1, 0.2, 0, 2.7), fx=(0.06, 1.0, 0.2, 0),
        wave=(0.06, 4.5, -0.15, 0.2), swirl=(0, 0, 0, 1), fall=(0, 0.2, -0.9, 0.9),
        breathe=(0, 0, 0, 0.3), glow=(0, 0.35, 0.6, 0.45), misc=(0, 0, 0, 0),
        dust=(0.08, 0.7, 0.15, 0.22), dust2=(0.65, 0.2, 0.35, 0.22), radial=(0, 0, 0, 0),
        cam=(1.16, (0, -0.04, 0), (0, 8, 0)),
    ),
    dict(  # 03 black sun: tentacles writhe, the disc rolls, embers stream outward
        sweep=(0, -1, 0, 2.1), fx=(0.1, 0.8, 0.2, 0),
        wave=(0, 4, -2, 0.1), swirl=(0, 0.02, 0.38, 1.6), fall=(0, 0.2, -0.9, 0.9),
        breathe=(0, 0, 0, 0.3), glow=(0, 0, 0.16, 1.2), misc=(0, 0, 0, 0),
        dust=(0, 0, 0.05, 0.08), dust2=(0, 0.3, 0.3, 0.12), radial=(0, 0.02, 0.6, 0),
        cam=(1.1, (0, 0, 0), (0, 0, 24)),
    ),
    dict(  # 04 torii in the beam: motes fall and rise through the light, slow push in
        sweep=(-1, 0, 0.4, 3), fx=(0.05, 1.2, 0.2, 0),
        wave=(0.055, 3.5, -0.1, 0.15), swirl=(0, 0, 0, 1), fall=(0, 0.18, -0.15, 0.9),
        breathe=(0, 0, 0, 0.3), glow=(0, 0.4, 0.5, 0.5), misc=(0, 0, 0, 1),
        dust=(0, 0.45, 0, 0.05), dust2=(0, 0.06, 0.45, 0.32), radial=(0, 0, 0, 0),
        cam=(1.28, (0, 0.04, 0), (-4, 0, 0)),
    ),
    dict(  # 05 drowned head: code rain at the edges, water sprays, tilt up to the face
        sweep=(0, 1, 0, 2.4), fx=(0.08, 0.9, 0.2, 0),
        wave=(0.045, 5, -0.45, 0.12), swirl=(0, 0, 0, 1), fall=(0, -1.33, -0.9, 0.9),
        breathe=(0, 0, 0, 0.3), glow=(0, 0.6, 0.4, 0.35), misc=(0, 0, 0, 1),
        dust=(0, 0.35, 0.25, 0.18), dust2=(0.5, 0.2, 0.22, 0.3), radial=(0, 0, 0, 0),
        cam=(1.14, (0, -0.06, 0), (-9, 0, 0)),
    ),
    dict(  # 06 ship in the jar: the jar rocks, the sea heaves, mist drifts off
        sweep=(1, -1, 0, 1.8), fx=(0.12, 1.0, 0.2, 0),
        wave=(0.07, 3, -0.05, 0.25), swirl=(-0.2, -0.1, 0.12, 1.2), fall=(0, 0.2, -0.9, 0.9),
        breathe=(0, 0, 0, 0.3), glow=(-0.38, 0.3, 0.35, 0.6), misc=(0, 0, 0, 0),
        dust=(-0.35, 0.18, 0, 0.12), dust2=(0.1, 0.3, 0.3, 0.2), radial=(0, 0, 0, 0),
        cam=(1.12, (0.03, 0, 0), (0, -6, -7)),
    ),
    dict(  # 07 split orb: the orb spins inside the frame, tendrils shed outward
        sweep=(0, 0, 1, 1.5), fx=(0.14, 1.1, 0.2, 0),
        wave=(0, 4, -2, 0.1), swirl=(-0.03, 0.02, 0.1, 0.6), fall=(0, 0.2, -0.9, 0.9),
        breathe=(0, 0, 0, 0.3), glow=(-0.03, 0.02, 0.15, 0.8), misc=(0, 0, 1, 0),
        dust=(0, 0, 0, 0.06), dust2=(0, 0.35, 0.35, 0.18), radial=(-0.03, 0.02, 0.5, 0),
        cam=(1.15, (0, 0, 0), (0, 0, -30)),
    ),
    dict(  # 08 eye: it blinks, sparks drift off the iris, push into the pupil
        sweep=(-1, -0.3, 0, 2.7), fx=(0.07, 1.3, 0.2, 1),
        wave=(0, 4, -2, 0.1), swirl=(0, 0, 0, 1), fall=(0, 0.2, -0.9, 0.9),
        breathe=(-0.03, -0.08, -0.95, 0.75), glow=(-0.03, -0.1, 0.3, 0.5), misc=(0, 0, 0, 0),
        dust=(0.15, 0.05, 0.1, 0.06), dust2=(0, 0.2, 0.15, 0.45), radial=(-0.03, -0.1, 0.3, 0),
        cam=(1.22, (0.02, 0.06, 0), (0, 6, 0)),
    ),
    dict(  # 09 octopus: tentacles curl, ink drifts off, slow turn
        sweep=(0.3, 1, 0, 2.1), fx=(0.09, 0.9, 0.2, 0),
        wave=(0, 4, -2, 0.1), swirl=(0.1, 0.15, 0.12, 2.0), fall=(0, 0.2, -0.9, 0.9),
        breathe=(0, 0, 0, 0.3), glow=(0.12, 0.2, 0.3, 0.6), misc=(0, 0.05, 0, 0),
        dust=(0, -0.15, 0.1, 0.15), dust2=(0.1, 0.3, 0.25, 0.3), radial=(0.1, 0.15, 0.3, 0),
        cam=(1.08, (0, 0, 0), (0, -10, 0)),
    ),
]

PIECE_PARAMS = ["wave", "swirl", "fall", "breathe", "glow", "misc"]
DUST_PARAMS = ["dust", "dust2", "radial"]


def v(t):
    return "vec4(" + ", ".join(f"{x:g}" for x in t) + ")"


def v3(t):
    return "vec3(" + ", ".join(f"{x:g}" for x in t) + ")"


def timeline(params: list[str], with_style: bool) -> str:
    out = ["timeline {", "  loop {"]
    n = len(SPECS)
    for k in range(n):
        cur, nxt = SPECS[k], SPECS[(k + 1) % n]
        s, pos, rot = cur["cam"]
        out += [
            "    par {",
            f"      {{ wait {HOLD:g}; }}",
            f"      {{ tween scale to {s:g} over {HOLD:g} ease cubic; }}",
            f"      {{ tween position to {v3(pos)} over {HOLD:g} ease cubic; }}",
            f"      {{ tween rotation to {v3(rot)} over {HOLD:g} ease cubic; }}",
            "    }",
        ]
        if with_style:
            out.append(f"    set sweep = {v(nxt['sweep'])}; set fx = {v(nxt['fx'])};")
        out += [
            "    par {",
            f"      {{ morph \"ref{(k + 1) % n + 1:02d}\" over {MORPH:g}; }}",
            f"      {{ tween scale to 1 over {MORPH:g} ease cubic; }}",
            f"      {{ tween position to vec3(0, 0, 0) over {MORPH:g} ease cubic; }}",
            f"      {{ tween rotation to vec3(0, 0, 0) over {MORPH:g} ease cubic; }}",
        ]
        for p in params:
            if nxt[p] != cur[p]:
                out.append(f"      {{ tween {p} to {v(nxt[p])} over {MORPH:g} ease cubic; }}")
        out += ["    }"]
    out += ["  }", "}"]
    return "\n".join(out)


PIECE_HEAD = """// Generated by gen.py. One persistent object that holds each reference for 5 s and
// glitch-morphs to the next in 1.5 s; motion fields are shared, their parameters tween with
// every morph. Loop period T = 58.5 s; every time term has a period dividing T.

param sweep = {sweep};  // xyz: stagger direction, w: stagger spread
param fx = {fx};        // x: depth scatter, y: glitch, z: seed share of the stagger, w: blink
param wave = {wave};    // amplitude, frequency, waterline y, softness
param swirl = {swirl};  // centre xy, twist amplitude, radius
param fall = {fall};    // column centre x, half width (<0: outside), y range
param breathe = {breathe};  // centre xy, amplitude, radius
param glow = {glow};    // centre xy, radius, amplitude
param misc = {misc};    // x: diagonal band, y: tentacle sway, z: spin, w: fall

fn below(y, edge, soft) = 1 - smoothstep(edge - soft, edge + soft, y);
fn flat(v) = v * vec3(1, 1, 0);
"""

PIECE_POINT = """
point {
  // Register discipline: expressions of only params/time are hoisted and held from the program
  // start, so every such term mixes in z0 (0 for every real point) at its innermost operation;
  // plain param swizzles are fine (they reload on demand).
  let z0 = step(9999, abs(a.pos.x));
  let ph = time * 0.107406187 + z0;
  // Parametric stagger: a point starts when the sweep front or its own seed reaches it.
  let front = dot(normalize(sweep.xyz + z0), a.pos) * 0.3 + 0.5;
  let e = quintic(clamp(t * (sweep.w + z0 + 1) - clamp(mix(front, seed.w, fx.z), 0, 1) * sweep.w, 0, 1));
  let bump = sin(e * PI);
  let p = mix(a.pos, b.pos, e);
  let g = hash(vec4(floor(p.y * 36), floor(ph * 223.4), 1, 0));
  // Diagonal light band (the scale mark).
  let band = misc.x * (1 - smoothstep(0, 0.35, abs(p.x * 0.7 + p.y * 0.7 + 2.2 - fract(ph * 1.591549431) * 4.4)));

  let lit = 1 + band * 1.3 + glow.w * (0.5 + 0.5 * sin(ph * 20 + p.y * 9)) * (1 - smoothstep(0, glow.z, length(flat(p - glow.xyz))));
  let base = mix(a.color, b.color, e) * lit;
  color = mix(base, vec3(0.92, 0.12, 0.16) * (0.6 + luma(base) * 3), clamp(step(0.86, g.z) * bump * fx.y, 0, 1));

  // Slice tearing (bands jump sideways at 24 Hz mid-morph), depth scatter, band lift.
  let m0 = p + vec3((g.x - 0.5) * 0.9 * step(0.72, g.y) * bump * fx.y, 0, band * 0.16) + (seed.xyz * 2 - 1) * (bump * fx.x);
  // Swell below the waterline.
  let m1 = m0 + vec3(0, sin(p.x * wave.y - ph * 20), 0.8 * cos(p.x * (wave.y + z0) * 0.7 + p.y * 3 - ph * 20)) * (wave.x * below(p.y, wave.z + z0, wave.w));
  // Twist and spin around the swirl centre.
  let rel = flat(p - swirl.xyz);
  let r = length(rel);
  let ang = swirl.z * sin(ph * 10 - r * 3.5) * (1 - smoothstep(0.1, swirl.w, r)) + misc.z * ph * 2 * (1 - smoothstep(swirl.w * (z0 + 0.8), swirl.w, r));
  let m2 = m1 + rotate_z(rel, ang) - rel;
  // Falling stream inside (or outside, half width < 0) a column; 8 wraps per loop.
  let inside = 1 - smoothstep(abs(fall.y + z0) * 0.75, abs(fall.y + z0), abs(p.x - fall.x));
  let span = (fall.w + z0) - fall.z;
  let drop = fall.w - mod(fall.w - p.y + span * ph * 1.273239545, span) - p.y;
  let m3 = m2 + vec3(0, drop * mix(inside, 1 - inside, step(fall.y, z0)) * smoothstep((fall.z + z0) - 0.05, (fall.z + z0) + 0.05, p.y) * misc.w, 0);
  // Breathing around a centre; with fx.w = 1 it is a vertical blink once per 5.85 s.
  let rb = flat(p - breathe.xyz);
  let beat = mix(sin(ph * 10), pow(max(sin(ph * 10), 0), 24), fx.w);
  let m4 = m3 + rb * vec3(1 - fx.w, 1, 0) * (breathe.z * beat * (1 - smoothstep(breathe.w * (z0 + 0.6), breathe.w, length(rb))));
  // Tentacle sway, stronger away from the body.
  pos = m4 + vec3(sin(ph * 10 + p.y * 4) * smoothstep(0.25, 1.1, abs(p.x)), 0.4 * cos(ph * 10 + p.x * 3), 0) * misc.y;
}
"""

DUST_HEAD = """// Generated by gen.py. Particles shed by the current reference: the same morph chain and
// camera moves as piece.pcks, each point living 1.95 s (30 lives per loop) along its own
// velocity, the reference's drift, a radial push, curl turbulence and gravity.

param dust = {dust};      // drift velocity xyz, per-point velocity spread
param dust2 = {dust2};    // gravity, turbulence, emitting share, luma threshold
param radial = {radial};  // centre xy, outward speed

fn flat(v) = v * vec3(1, 1, 0);
"""

DUST_POINT = """
point {
  let z0 = step(9999, abs(a.pos.x));
  let e = smooth(t);
  let p = mix(a.pos, b.pos, e);
  let c = mix(a.color, b.color, e);
  // Uniform per-point randoms (seed itself is not uniform on [0, 1)).
  let h = hash(vec4(seed.xyz, 7));
  let life = fract(h.w + time * 0.512820513 + z0);
  let on = step(h.x * 6, dust2.z) * smoothstep(dust2.w, dust2.w + 0.12, luma(c));
  let out = normalize(flat(p - radial.xyz) + vec3(0, 0, 0.001));
  let vel = dust.xyz + (hash(vec4(seed.zyx, 11)).xyz * 2 - 1) * dust.w + out * radial.z + curl(p * 2.5) * dust2.y;
  pos = p + vel * life + vec3(0, -dust2.x, 0) * (life * life);
  color = c * (on * sin(life * PI) * 1.6);
}
"""


def main() -> None:
    first = SPECS[0]
    piece = PIECE_HEAD.format(**{k: v(first[k]) for k in ["sweep", "fx", *PIECE_PARAMS]})
    piece += "\n" + timeline(PIECE_PARAMS, with_style=True) + "\n" + PIECE_POINT
    (ROOT / "piece.pcks").write_text(piece, encoding="utf-8")
    dust = DUST_HEAD.format(**{k: v(first[k]) for k in DUST_PARAMS})
    dust += "\n" + timeline(DUST_PARAMS, with_style=False) + "\n" + DUST_POINT
    (ROOT / "dust.pcks").write_text(dust, encoding="utf-8")


if __name__ == "__main__":
    main()
