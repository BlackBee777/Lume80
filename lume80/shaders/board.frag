#version 440
// Схема WH80 целиком. Числа в единицах клавиши, те же, что в art.py и Board.qml.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float bloom;     // сила света на корпусе
    float ambient;   // насколько светел сам пластик
    float spot;      // яркость пятна светодиода
    vec4 capBase;
};
layout(binding = 1) uniform sampler2D body;
layout(binding = 2) uniform sampler2D keys;
layout(binding = 3) uniform sampler2D relief;
layout(binding = 4) uniform sampler2D live;

const vec2 board = vec2(18.35, 8.01);
const vec2 field = vec2(17.25, 6.25);
const float pad = 0.55, reach = 1.2, deck = 7.35;
const vec2 cells = vec2(83.0, 39.0);
const vec3 luma = vec3(0.299, 0.587, 0.114);

vec3 cell(float x, float row) { return texture(live, vec2(x + 0.5, row + 0.5) / cells).rgb; }

void main() {
    vec2 at = qt_TexCoord0 * board;
    float px = fwidth(at.y);   // размер пикселя; внутри условий производные врут
    vec4 under = texture(body, qt_TexCoord0);
    vec3 color = under.rgb;

    // Свет, пролившийся на верхнюю плоскость корпуса.
    vec2 g = (at - pad + reach) / (field + 2.0 * reach);
    float row = 2.0 + clamp(g.y * 36.0, 0.5, 35.5);
    vec3 spill = texture(live, vec2(g.x, row / cells.y)).rgb;
    float top = under.a * (1.0 - smoothstep(deck - 0.05, deck - 0.02, at.y));
    color = color * (1.0 - max(spill.r, max(spill.g, spill.b)) * bloom * top) + spill * bloom * top;

    // Передняя полоса: 48 светодиодов под рассеивателем.
    vec2 s = vec2((at.x - 0.75) / (board.x - 1.5), at.y - 7.67);
    if (abs(s.y) < 0.27 && s.x > -0.02 && s.x < 1.02) {
        vec3 led = texture(live, vec2(0.5 + clamp(s.x, 0.0, 1.0) * 47.0, cells.y - 0.5) / cells).rgb;
        float m = max(led.r, max(led.g, led.b));
        vec3 tone = m > 0.004 ? led / m : vec3(0.27, 0.29, 0.31);
        vec2 q = vec2(max(abs(at.x - board.x * 0.5) - (board.x * 0.5 - 0.95), 0.0), s.y);
        float d = length(q);
        float halo = m * (0.62 * exp(-d * d / 0.016) + 0.22 * exp(-d * d / 0.05)) * (1.0 - smoothstep(0.2, 0.27, d));
        color = mix(color, tone, halo);
        color = mix(color, mix(tone, vec3(1.0), 0.12 * m), (1.0 - smoothstep(0.04 - px, 0.04 + px, d)) * clamp(1.5 * m, 0.27, 1.0));
    }

    // Колпачок. Нажатый опускается, поэтому форму берём чуть выше.
    float number = floor(texture(keys, qt_TexCoord0).r * 255.0 + 0.5);
    if (number > 0.5) {
        vec3 light = cell(number - 1.0, 0.0);
        vec2 uv = qt_TexCoord0 - vec2(0.0, cell(number - 1.0, 1.0).r * 0.05 / board.y);
        vec4 shape = texture(keys, uv);
        if (abs(shape.r * 255.0 - number) < 0.5) {
            vec3 form = texture(relief, uv).rgb;
            float level = max(light.r, max(light.g, light.b));
            vec3 tone = level > 0.004 ? light / level : vec3(0.0);
            float glow = pow(level, 0.6), cover = 0.96 * glow;
            vec3 cap = mix(capBase.rgb, tone, cover);
            cap = mix(cap, vec3(1.0), spot * level * shape.b);
            cap = cap * form.g + form.r;
            float bright = dot(capBase.rgb, luma) * (1.0 - cover) + dot(tone, luma) * cover + ambient + 0.12 * glow;
            cap = mix(cap, bright > 0.47 ? vec3(0.07, 0.075, 0.08) : vec3(1.0), form.b);
            color = mix(color, cap, shape.g);
        }
    }
    fragColor = vec4(color, under.a) * qt_Opacity;
}
