// Pixel dither: the frame is read in 2x2-pixel cells and each cell is quantized to 5 levels per
// channel, measured from the page background up to white, with a fixed 4x4 Bayer threshold.
// A cell whose every channel quantizes to the background level is left empty, so the output
// composite shows the background colour exactly; the threshold grid is fixed in screen space,
// so still areas stay still from frame to frame.

const DITHER_CELL: i32 = 2;
const DITHER_LEVELS: f32 = 4.0;
// #0d1117: linear values (the scene's render.background) and their sRGB encoding.
const PAGE_LINEAR = vec3<f32>(0.00402472, 0.00560539, 0.00856813);
const PAGE_SRGB = vec3<f32>(13.0 / 255.0, 17.0 / 255.0, 23.0 / 255.0);

fn dither_to_srgb(c: vec3<f32>) -> vec3<f32> {
    return select(1.055 * pow(c, vec3<f32>(1.0 / 2.4)) - vec3<f32>(0.055), 12.92 * c, c <= vec3<f32>(0.0031308));
}

fn dither_to_linear(c: vec3<f32>) -> vec3<f32> {
    return select(pow((c + vec3<f32>(0.055)) / 1.055, vec3<f32>(2.4)), c / 12.92, c <= vec3<f32>(0.04045));
}

fn bayer4(p: vec2<i32>) -> f32 {
    let m = array<f32, 16>(0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
    let x = u32(p.x & 3);
    let y = u32(p.y & 3);
    return (m[y * 4u + x] + 0.5) / 16.0;
}

fn post_pixel(color: vec4<f32>, depth: f32, coord: vec2<i32>) -> vec4<f32> {
    let dims = vec2<i32>(textureDimensions(src_color));
    let cell = coord / DITHER_CELL;
    let o = cell * DITHER_CELL;
    var sum = vec4<f32>(0.0);
    for (var dy = 0; dy < DITHER_CELL; dy++) {
        for (var dx = 0; dx < DITHER_CELL; dx++) {
            sum += textureLoad(src_color, min(o + vec2<i32>(dx, dy), dims - vec2<i32>(1)), 0);
        }
    }
    // Rounded-rectangle fade at the frame edges: when the zoom fills the frame, the picture
    // still dissolves into the page instead of ending at the image border.
    let uv = (vec2<f32>(o) + vec2<f32>(f32(DITHER_CELL) * 0.5)) / vec2<f32>(dims) * 2.0 - vec2<f32>(1.0);
    let r = pow(pow(abs(uv.x), 6.0) + pow(abs(uv.y), 6.0), 1.0 / 6.0);
    let c = sum / f32(DITHER_CELL * DITHER_CELL) * (1.0 - smoothstep(0.8, 0.99, r));
    let page = dither_to_srgb(clamp(c.rgb + PAGE_LINEAR * (1.0 - c.a), vec3<f32>(0.0), vec3<f32>(1.0)));
    let n = clamp((page - PAGE_SRGB) / (vec3<f32>(1.0) - PAGE_SRGB), vec3<f32>(0.0), vec3<f32>(1.0));
    let q = min(floor(n * DITHER_LEVELS + vec3<f32>(bayer4(cell))), vec3<f32>(DITHER_LEVELS));
    if (all(q == vec3<f32>(0.0))) {
        return vec4<f32>(0.0);
    }
    let s = PAGE_SRGB + q / DITHER_LEVELS * (vec3<f32>(1.0) - PAGE_SRGB);
    return vec4<f32>(dither_to_linear(s), 1.0);
}
