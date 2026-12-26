void deform(inout vec3 P, inout vec3 N) {
}

void paint(inout vec3 col, int k, vec3 P, vec3 n, float nl, float a, float grit) {
    if (k == 20) {
        // Basalt terrain: dark rock with gritty variation.
        float n1 = noise(P.xz * .055);
        float n2 = noise(P.xz * .31);
        vec3 basalt = mix(vec3(.17, .14, .15), vec3(.37, .30, .27), n2);
        basalt = mix(basalt, vec3(.42, .34, .30), smoothstep(.6, .85, n1) * .5);
        col = basalt * (.72 + .5 * nl);
        // Glowing cracks near the crater, pulsing with the shader clock.
        float dcrater = length(P.xz - vec2(0., -42.));
        float near = smoothstep(36., 12., dcrater);
        float vein = 1. - smoothstep(.015, .075, abs(noise(P.xz * .16) - .5));
        float vein2 = 1. - smoothstep(.02, .09, abs(noise(P.xz * .045 + 7.) - .5));
        float pulse = .8 + .35 * sin(tm * 2.4 + noise(P.xz * .3) * 9.);
        col += vec3(1.15, .34, .045) * (vein * .95 + vein2 * .6) * near * pulse;
        // Hot lava channel running down the front face.
        float chan = 2. + 7. * smoothstep(-31., -3., P.z);
        float dl = abs(P.x - chan);
        float flow = (1. - smoothstep(0.8, 2.4, dl)) * smoothstep(-34., -28., P.z) * (1. - smoothstep(-4., 2., P.z));
        col += vec3(.95, .26, .04) * flow * (.8 + .35 * sin(tm * 3.1 + P.z * .8));
    }
    if (k == 46) {
        // Lava ribbon, crater pool: bright molten surface.
        float nn = noise(P.xz * .5);
        col = vec3(1.05, .30, .04) * (.75 + .5 * nn + .3 * sin(tm * 2.6 + P.x * .7 + P.z * .5));
    }
    if (k == 25) {
        // Boulders: dark basalt with hot cracks.
        float vein = 1. - smoothstep(.05, .14, abs(noise(P.xz * .6) - .5));
        col = mix(vec3(.20, .17, .18), vec3(.38, .31, .28), noise(P.xz * .4)) * (.7 + .5 * nl);
        col += vec3(1.0, .3, .04) * vein * .5 * (.7 + .3 * sin(tm * 3. + P.x));
    }
}
