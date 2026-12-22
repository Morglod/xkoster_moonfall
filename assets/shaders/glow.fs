#version 330

// One direction of a wide blur. The first pass also keeps only the white game pixels.

in vec2 fragTexCoord;
out vec4 finalColor;

uniform sampler2D texture0;
uniform vec2 direction;
uniform float pickWhite;

const float SIZE = 4.486;

void main() {
    ivec2 at = ivec2(gl_FragCoord.xy);
    float sum = 0.0;
    float total = 0.0;
    for (int i = -14; i <= 14; i++) {
        float weight = exp(-0.5 * float(i * i) / (SIZE * SIZE));
        ivec2 from = at + ivec2(direction) * i;
        total += weight;
        if (from.x < 0 || from.y < 0 || from.x > 127 || from.y > 127) continue;
        float value = texelFetch(texture0, from, 0).r;
        sum += weight * (pickWhite > 0.5 ? step(0.7, value) : value);
    }
    finalColor = vec4(vec3(sum / total), 1.0);
}
