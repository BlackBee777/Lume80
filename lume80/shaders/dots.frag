#version 440
// Миниатюра эффекта: 18x6 цветов показаны круглыми точками.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float pitch;   // шаг точек в пикселях
};
layout(binding = 1) uniform sampler2D colors;

void main() {
    vec2 grid = qt_TexCoord0 * vec2(18.0, 6.0);
    vec2 spot = floor(grid) + 0.5;
    vec3 c = vec3(0.09, 0.095, 0.1) + 0.9 * texture(colors, spot / vec2(18.0, 6.0)).rgb;
    float a = 1.0 - smoothstep(0.4 * pitch - 0.6, 0.4 * pitch + 0.4, length(grid - spot) * pitch);
    fragColor = vec4(c, 1.0) * a * qt_Opacity;
}
