#version 330

// Turns the flat 128x128 game picture into the TV from the reference.
// All numbers here are fitted against reference/reference.gif.
// "tv" coordinates are pixels of the 480x360 reference, "cell" coordinates are game pixels.

in vec2 fragTexCoord;
out vec4 finalColor;

uniform sampler2D texture0;     // game picture
uniform sampler2D glowTexture;  // blurred white parts of the game picture
uniform sampler2D glassTexture; // room reflection and dust on the glass
uniform sampler2D bezelTexture; // plastic frame around the tube

uniform float time;
uniform float power;  // 0 = tube is off, 1 = tube is warm
uniform float glitch; // 0 = clean signal, 1 = broken signal
uniform float useLens;
uniform float useBeam;
uniform float useGrain;
uniform float useGlass;
uniform float useBezel;

const vec2 TV = vec2(480.0, 360.0);
const float CELLS = 128.0;

const float BEND_U[21] = float[](64.39324, 65.39868, -0.40540, -0.09314, -0.52370, 0.03412, 1.96524, 1.15186, 4.24919, 0.87663, 0.03431, -0.38170, -0.29923, 1.20371, -0.05260, 0.14825, -0.34085, -1.01015, -2.05793, -1.09284, -0.14599);
const float BEND_V[21] = float[](63.81949, -0.05689, 70.47488, -0.05067, -0.05517, 0.12987, 0.17991, 2.98565, 0.02753, 1.74288, 0.04818, 0.18360, 0.33048, 0.07285, -0.35548, -0.18569, 0.16334, -0.26545, 0.53469, 0.32587, -0.23924);
const float LINE_SHIFT_U[24] = float[](0.17201, 0.22603, -0.02565, 0.18274, 0.20479, 0.08607, -0.09409, -0.36101, -0.24132, -0.23381, 0.08278, 0.19860, 0.13943, 0.02481, -0.12833, -0.13246, -0.13823, -0.06057, -0.00636, 0.04929, 0.09318, 0.09089, 0.08855, -0.02047);
const float LINE_SHIFT_V[24] = float[](-0.03040, -0.52997, -0.08650, -0.16199, -0.00575, -0.09130, 0.08782, -0.09981, 0.36303, 0.05448, 0.20285, 0.09713, 0.16167, 0.12170, 0.12552, 0.09254, 0.07328, 0.07089, -0.00740, 0.04620, 0.00311, 0.15713, 0.22263, 0.20640);
const float KNOT_FIRST = 10.00000;
const float KNOT_STEP = 14.78261;

const vec2 BEAM_SIZE = vec2(0.3700, 0.3700);
const vec3 COLOR_SHIFT = vec3(0.0120, -0.0080, -0.0714);
const vec3 GLOW = vec3(0.1666, 0.1658, 0.1655);
const float ENERGY = 1.5189;                     // bright pixels spread more than dark ones
const vec3 BRIGHTEST = vec3(0.7611, 0.7656, 0.7313); // the tube can't get brighter than this
// where the picture ends on this TV, each edge is a curve a * t * t + b * t + c
const vec3 EDGE_LEFT = vec3(0.7282, -0.0564, 0.5164);
const vec3 EDGE_RIGHT = vec3(-0.0373, -0.0768, 128.4299);
const vec3 EDGE_TOP = vec3(-0.0357, -0.0171, 0.1248);
const vec3 EDGE_BOTTOM = vec3(0.2417, 0.1527, 127.8733);

float raise(float x, int n) {
    float result = 1.0;
    for (int i = 0; i < n; i++) result *= x;
    return result;
}

// polynomial of degree 5: 1, x, y, x*x, x*y, y*y, ...
float bend(float c[21], vec2 p) {
    float sum = 0.0;
    int k = 0;
    for (int degree = 0; degree <= 5; degree++) {
        for (int i = degree; i >= 0; i--) sum += c[k++] * raise(p.x, i) * raise(p.y, degree - i);
    }
    return sum;
}

float splineWeight(float t) {
    t = abs(t);
    return t < 1.0 ? 2.0 / 3.0 - t * t + t * t * t * 0.5 : t < 2.0 ? pow(2.0 - t, 3.0) / 6.0 : 0.0;
}

float lineShift(float knots[24], float y) {
    float at = (y - KNOT_FIRST) / KNOT_STEP;
    int base = int(floor(at));
    float sum = 0.0;
    for (int i = max(base - 1, 0); i <= min(base + 2, 23); i++) sum += knots[i] * splineWeight(at - float(i));
    return sum;
}

vec2 tvToCell(vec2 tv) {
    vec2 p = (tv - vec2(240.0, 180.0)) / 180.0;
    if (useLens < 0.5) return vec2(64.0) + p * vec2(68.0, 72.0);
    return vec2(bend(BEND_U, p) + lineShift(LINE_SHIFT_U, tv.y), bend(BEND_V, p) + lineShift(LINE_SHIFT_V, tv.y));
}

float hash(vec3 p) {
    p = fract(p * vec3(0.1031, 0.1030, 0.0973));
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
}

float bell(vec3 p) {
    return (hash(p) + hash(p + 17.3) + hash(p + 41.7) + hash(p + 73.1) - 2.0) * 1.732;
}

vec3 pixel(ivec2 cell) {
    if (cell.x < 0 || cell.y < 0 || cell.x > 128 || cell.y > 127) return vec3(0.0);
    return texelFetch(texture0, ivec2(min(cell.x, 127), 127 - cell.y), 0).rgb;
}

vec3 normalCdf(vec3 x) {
    vec3 t = 1.0 / (1.0 + 0.2316419 * abs(x));
    vec3 tail = 0.3989423 * exp(-0.5 * x * x) * t * (0.3193815 + t * (-0.3565638 + t * (1.7814779 + t * (-1.8212560 + t * 1.3302744))));
    return mix(tail, 1.0 - tail, step(0.0, x));
}

vec3 cellCoverage(vec3 distance, float size) {
    return normalCdf((distance + 0.5) / size) - normalCdf((distance - 0.5) / size);
}

float curve(vec3 edge, float t) {
    return (edge.x * t + edge.y) * t + edge.z;
}

float insidePicture(vec2 cell) {
    vec2 t = clamp((cell.yx - 64.0) / 64.0, -1.1, 1.1);
    vec4 depth = vec4(cell.x - curve(EDGE_LEFT, t.x), curve(EDGE_RIGHT, t.x) - cell.x, cell.y - curve(EDGE_TOP, t.y), curve(EDGE_BOTTOM, t.y) - cell.y);
    vec4 inside = clamp(depth / 0.5 + 0.5, 0.0, 1.0);
    return inside.x * inside.y * inside.z * inside.w;
}

vec3 beam(vec2 cell) {
    if (useBeam < 0.5) return pixel(ivec2(floor(cell)));
    ivec2 base = ivec2(floor(cell));
    vec3 sum = vec3(0.0);
    for (int y = -1; y <= 1; y++) {
        vec3 wy = cellCoverage(vec3(cell.y - (float(base.y + y) + 0.5)), BEAM_SIZE.y);
        for (int x = -1; x <= 1; x++) {
            vec3 wx = cellCoverage(vec3(cell.x - (float(base.x + x) + 0.5)) + COLOR_SHIFT, BEAM_SIZE.x);
            sum += pow(pixel(base + ivec2(x, y)), vec3(ENERGY)) * wx * wy;
        }
    }
    vec3 glow = texture(glowTexture, vec2(cell.x, CELLS - cell.y) / CELLS).rgb * GLOW;
    vec3 light = min(pow(sum, vec3(1.0 / ENERGY)), BRIGHTEST);
    return light * insidePicture(cell) + glow;
}

void main() {
    vec2 screen = vec2(fragTexCoord.x, 1.0 - fragTexCoord.y);
    vec2 tv = screen * TV;
    vec2 cell = tvToCell(tv);

    float frame = floor(time * 15.0);
    if (glitch > 0.0) {
        float band = floor(cell.y / 5.0);
        cell.x += (hash(vec3(band, frame, 3.0)) - 0.5) * 22.0 * glitch * step(0.55, hash(vec3(band, frame, 9.0)));
        cell.y += 10.0 * glitch * glitch * sin(time * 31.0);
    }

    float warm = clamp(power * 1.6 - 0.6, 0.0, 1.0);
    if (power < 1.0) {
        float open = max(pow(clamp(power * 1.7, 0.0, 1.0), 3.0), 0.006);
        cell.y = 64.0 + (cell.y - 64.0) / open;
    }

    vec3 tube = beam(cell);
    if (power < 1.0) tube = tube * warm + vec3(0.75, 0.8, 0.7) * (1.0 - warm) * step(abs(cell.y - 64.0), 64.0) * step(abs(cell.x - 64.0), 64.0) * step(0.001, power);

    vec3 glass = texture(glassTexture, screen).rgb * useGlass;
    vec3 bezel = texture(bezelTexture, screen).rgb * useBezel;
    vec3 color = 1.0 - (1.0 - clamp(tube, 0.0, 1.0)) * (1.0 - glass) * (1.0 - bezel);

    vec2 grain = floor(tv);
    float fine = bell(vec3(grain, frame));
    float lucky = hash(vec3(grain, frame + 401.0));
    vec3 speck = lucky > 0.989 ? vec3(9.0, 6.5, 2.0) : lucky < 0.011 ? vec3(-9.0, -3.5, -1.0) : vec3(0.0);
    vec3 tint = vec3(bell(vec3(grain, frame + 101.0)), bell(vec3(grain, frame + 211.0)), bell(vec3(grain, frame + 307.0)));
    vec3 noise = vec3(fine * 2.2) + tint * vec3(0.75, 0.85, 2.4) + speck;
    float onBezel = clamp((bezel.r + bezel.g + bezel.b) * 12.0, 0.0, 1.0);
    float bright = smoothstep(0.25, 0.5, color.g);
    color += noise / 255.0 * useGrain * (1.0 + 14.0 * glitch) * mix(1.0, 0.85, bright) * mix(1.0, 0.35, onBezel);

    finalColor = vec4(color, 1.0);
}
