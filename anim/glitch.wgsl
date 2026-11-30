// Screen-space glitch on the final linear colour, keyed to the schedule of piece.pcks (T = 16 s):
// the flank -> close-up morph (4.5-6.5 s), the close-up -> mark morph (9-10.5 s) and the dive
// through the red pair (13.9-16 s). Quiet otherwise, so empty pixels stay the page background.

fn glitch_hash(p: vec2<f32>) -> vec2<f32> {
    let q = vec2<f32>(dot(p, vec2<f32>(127.1, 311.7)), dot(p, vec2<f32>(269.5, 183.3)));
    return fract(sin(q) * 43758.5453);
}

fn glitch_window(local: f32, start: f32, len: f32) -> f32 {
    let u = (local - start) / len;
    if (u <= 0.0 || u >= 1.0) {
        return 0.0;
    }
    let s = sin(3.14159265 * u);
    return s * s;
}

fn glitch_envelope(time: f32) -> f32 {
    let local = time - 16.0 * floor(time / 16.0);
    return max(max(0.8 * glitch_window(local, 4.5, 2.0), glitch_window(local, 9.0, 1.5)), glitch_window(local, 13.9, 2.1));
}

fn glitch_load(p: vec2<i32>) -> vec4<f32> {
    let dims = vec2<i32>(textureDimensions(src_color));
    return textureLoad(src_color, clamp(p, vec2<i32>(0), dims - vec2<i32>(1)), 0);
}

fn post_pixel(color: vec4<f32>, depth: f32, coord: vec2<i32>) -> vec4<f32> {
    let time = globals.cam_pos.w;
    let env = glitch_envelope(time);
    if (env <= 0.0) {
        return color;
    }
    let tick = floor(time * 24.0);
    let scale = f32(textureDimensions(src_color).x) / 1280.0;
    let row = glitch_hash(vec2<f32>(floor(f32(coord.y) / 6.0), tick));
    let block = glitch_hash(vec2<f32>(floor(f32(coord.y) / 40.0), tick + 17.0));
    var shift = 0.0;
    if (row.y > 1.0 - 0.3 * env) {
        shift = (row.x - 0.5) * 90.0 * env * scale;
    }
    if (block.y > 1.0 - 0.18 * env) {
        shift = shift + (block.x - 0.5) * 240.0 * env * scale;
    }
    let split = i32(round(7.0 * env * scale));
    let p = coord + vec2<i32>(i32(round(shift)), 0);
    let r = glitch_load(p + vec2<i32>(split, 0));
    let g = glitch_load(p);
    let b = glitch_load(p - vec2<i32>(split, 0));
    return vec4<f32>(r.r, g.g, b.b, max(max(r.a, g.a), b.a));
}
