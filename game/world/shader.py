"""Sun + sky lighting, procedural surface materials and distance fog."""
from ursina import Shader

city_shader = Shader(name="city_shader", language=Shader.GLSL, vertex='''#version 130
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
in vec2 p3d_MultiTexCoord0;
out vec3 wp; out vec3 wn; out vec4 vc; out float mat_id;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    wp = (p3d_ModelMatrix * p3d_Vertex).xyz;
    wn = normalize(mat3(p3d_ModelMatrix) * p3d_Normal);
    vc = p3d_Color;
    mat_id = p3d_MultiTexCoord0.x;
}
''', fragment='''#version 130
uniform vec4 eye;
uniform vec4 sun;
uniform vec4 fog;
in vec3 wp; in vec3 wn; in vec4 vc; in float mat_id;
out vec4 frag;
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
void main() {
    int m = int(mat_id + 0.5);
    vec3 base = vc.rgb;
    vec3 n = normalize(wn);
    float dist = length(wp - eye.xyz);
    float fine = clamp(1.0 - dist / 70.0, 0.0, 1.0);
    vec2 p = abs(n.y) > 0.5 ? wp.xz : vec2(abs(n.x) > abs(n.z) ? wp.z : wp.x, wp.y);
    float spec = 0.0;
    if (m == 1) { base *= 1.0 + (hash(floor(p * 8.0)) - 0.5) * 0.28 * fine; }
    else if (m == 2) {
        vec2 g = fract(p / 3.0);
        float seam = step(g.x, 0.015) + step(g.y, 0.015);
        base *= 1.0 - min(seam, 1.0) * 0.2 * fine + (hash(floor(p / 3.0)) - 0.5) * 0.09;
    } else if (m == 3 && abs(n.y) < 0.5) {
        vec2 cell = p / vec2(3.2, 3.6);
        vec2 g = fract(cell);
        if (g.x > 0.16 && g.x < 0.88 && g.y > 0.28 && g.y < 0.84) {
            float r = hash(floor(cell));
            base = mix(vec3(0.16, 0.25, 0.33), vec3(0.48, 0.63, 0.72), g.y * 0.65 + r * 0.35);
            spec = 0.5;
        }
    } else if (m == 4) {
        base *= 0.88 + hash(floor(p / 6.0)) * 0.14 + (hash(floor(p * 5.0)) - 0.5) * 0.25 * fine;
    } else if (m == 5) {
        vec2 b = p / vec2(0.6, 0.25);
        b.x += step(1.0, mod(b.y, 2.0)) * 0.5;
        vec2 g = fract(b);
        float mortar = min(step(g.x, 0.05) + step(g.y, 0.12), 1.0);
        base = mix(base * (0.82 + hash(floor(b)) * 0.3 * fine), vec3(0.62), mortar * fine);
    } else if (m == 6) {
        base *= 0.75 + 0.35 * clamp(wp.y / 25.0, 0.0, 1.0);
        spec = 0.9;
    } else if (m == 7) {
        float f = clamp(dist / fog.x, 0.0, 1.0);
        frag = vec4(mix(base, vec3(0.70, 0.79, 0.87), f * f), vc.a);
        return;
    } else if (m == 8) {
        base *= 0.88 + 0.16 * sin((p.x) * 9.0) * fine;
        spec = 0.3;
    } else if (m == 9) {
        vec2 g = fract(p / 0.8);
        base *= 1.0 - min(step(g.x, 0.04) + step(g.y, 0.04), 1.0) * 0.18 * fine;
    }
    vec3 v = normalize(eye.xyz - wp);
    if (dot(n, v) < 0.0) n = -n;
    float diff = max(dot(n, sun.xyz), 0.0);
    vec3 amb = mix(vec3(0.34, 0.32, 0.30), vec3(0.52, 0.58, 0.67), n.y * 0.5 + 0.5);
    float ao = abs(n.y) < 0.5 ? mix(0.68, 1.0, clamp(wp.y / 3.5, 0.0, 1.0)) : 1.0;
    vec3 c = base * (amb + vec3(1.0, 0.94, 0.82) * diff * 0.72) * ao;
    c += spec * pow(max(dot(reflect(-sun.xyz, n), v), 0.0), 32.0) * vec3(1.0, 0.95, 0.85);
    float f = clamp(dist / fog.x, 0.0, 1.0);
    frag = vec4(mix(c, vec3(0.70, 0.79, 0.87), f * f), vc.a);
}
''')
