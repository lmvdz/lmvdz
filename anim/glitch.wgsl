// Screen-space glitch on the final linear colour, keyed to the morph schedule of piece.pcks:
// every 6.5 s segment holds 5 s, then morphs for 1.5 s. Quiet during holds, so empty pixels stay
// exactly the page background; during a morph, row blocks tear sideways and channels split.

fn glitch_hash(p: vec2<f32>) -> vec2<f32> {
    let q = vec2<f32>(dot(p, vec2<f32>(127.1, 311.7)), dot(p, vec2<f32>(269.5, 183.3)));
    return fract(sin(q) * 43758.5453);
}

fn glitch_envelope(time: f32) -> f32 {
    let u = (time - 6.5 * floor(time / 6.5) - 5.0) / 1.5;
    if (u <= 0.0 || u >= 1.0) {
        return 0.0;
    }
    let s = sin(3.14159265 * u);
    return s * s;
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
    let row = glitch_hash(vec2<f32>(floor(f32(coord.y) / 7.0), tick));
    let block = glitch_hash(vec2<f32>(floor(f32(coord.y) / 41.0), tick + 17.0));
    var shift = 0.0;
    if (row.y > 1.0 - 0.3 * env) {
        shift = (row.x - 0.5) * 90.0 * env;
    }
    if (block.y > 1.0 - 0.18 * env) {
        shift = shift + (block.x - 0.5) * 240.0 * env;
    }
    let split = i32(round(7.0 * env));
    let p = coord + vec2<i32>(i32(round(shift)), 0);
    let r = glitch_load(p + vec2<i32>(split, 0));
    let g = glitch_load(p);
    let b = glitch_load(p - vec2<i32>(split, 0));
    return vec4<f32>(r.r, g.g, b.b, max(max(r.a, g.a), b.a));
}
