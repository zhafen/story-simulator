/* Water dropped through the whole repeating box: drops fall along gravity, stop dead against the ground and each other, and roll until they find a level.
 *
 *   flood IN OUT GRID COUNT SECONDS SIZE BOX [START]
 *
 * IN holds, for each cell of the box, four floats: the logarithm of density over that of the surface (above 0 is ground), then gravity.
 * Lengths are in Mpc/h, gravity in Mpc/h per second squared of sped-up time. OUT gets four floats a drop: its place, and its speed.
 * START, if given, holds four floats a drop: where it starts, and 1 if it is held there.
 * Each step moves every drop, then pushes apart whatever overlaps a few times over; a drop's speed is how far it really got, so nothing bounces. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DRAG 2.0f         /* per second, for drops touching something */
#define ROLL (5.0f / 7)   /* share of gravity that speeds up a rolling ball */
#define SLOT(cell) (((unsigned)(cell) * 2654435761u) & (slots - 1))
#define MOST 48           /* neighbours kept for a drop */

static int G; static float L, *field;

static void at(const float *p, float *out, int parts) {  /* the first PARTS numbers of the cells around p, blended */
    int lo[3], hi[3]; float t[3];
    for (int k = 0; k < 3; k++) { float f = p[k] / L * G - 0.5f; int b = (int)floorf(f); t[k] = f - b; lo[k] = ((b % G) + G) % G; hi[k] = (lo[k] + 1) % G; }
    for (int q = 0; q < parts; q++) out[q] = 0;
    for (int c = 0; c < 8; c++) {
        int x = c & 1 ? hi[0] : lo[0], y = c & 2 ? hi[1] : lo[1], z = c & 4 ? hi[2] : lo[2];
        float w = (c & 1 ? t[0] : 1 - t[0]) * (c & 2 ? t[1] : 1 - t[1]) * (c & 4 ? t[2] : 1 - t[2]);
        const float *v = field + 4 * ((size_t)G * ((size_t)G * x + y) + z);
        for (int q = 0; q < parts; q++) out[q] += w * v[q];
    }
}
static inline float near(float d) { return d > L / 2 ? d - L : d < -L / 2 ? d + L : d; }

int main(int argc, char **argv) {
    G = atoi(argv[3]); int n = atoi(argv[4]); float seconds = atof(argv[5]), size = atof(argv[6]); L = atof(argv[7]);
    /* Smaller drops lie more drops deep, and fall further in their own widths: without shorter steps and more passes they sink into each other. */
    float finer = sqrtf(fmaxf(1, 0.05f / size)); int rate = lroundf(30 * finer), passes = lroundf(5 * finer);
    size_t cells4 = 4 * (size_t)G * G * G; field = malloc(cells4 * sizeof(float));
    FILE *f = fopen(argv[1], "rb"); if (!f || fread(field, sizeof(float), cells4, f) != cells4) return 1; fclose(f);
    float *P = malloc(12L * n), *Q = malloc(12L * n), *B = malloc(12L * n), *V = calloc(3L * n, 4), *plane = malloc(16L * n); char *touch = calloc(n, 1), *held = calloc(n, 1);
    srand48(11);
    if (argc > 8) {
        f = fopen(argv[8], "rb"); float d[4]; if (!f) return 1;
        for (int i = 0; i < n; i++) { if (fread(d, 4, 4, f) != 4) return 1; memcpy(P + 3 * i, d, 12); held[i] = d[3] > 0; }
        fclose(f);
    } else for (int i = 0; i < n;) {  /* evenly through the open space, piece by piece, so that neighbours lie close in memory too */
        int c = (long)i * 4096 / n; float o, *p = P + 3 * i; int at3[3] = {c >> 8, c >> 4 & 15, c & 15};
        for (int k = 0; k < 3; k++) p[k] = (at3[k] + drand48()) / 16 * L;
        at(p, &o, 1); if (o < 0) i++;
    }
    int C = (int)(L / (size * 1.15f)); unsigned slots = 1; while (slots < 2u * n) slots *= 2;  /* cells no smaller than a drop, in a hash table, as most are empty */
    int *start = malloc((slots + 2) * 4), *order = malloc(4L * n), *home = malloc(4L * n); unsigned *slot = malloc(4L * n); int *beside = malloc(4L * MOST * n), *count = malloc(4L * n);
    float dt = 1.0f / rate, slow = expf(-DRAG * dt), e = 0.75f * L / G, r = size / 2, cap = 0.8f * size / dt;
    for (int step = 0; step < seconds * rate; step++) {
        #pragma omp parallel for schedule(static, 4096)
        for (int i = 0; i < n; i++) {
            float *p = P + 3 * i, *v = V + 3 * i, *o = plane + 4 * i, a[4], speed = 0;
            if (held[i]) { memcpy(B + 3 * i, p, 12); o[3] = INFINITY; continue; }
            at(p, a, 4);
            for (int k = 0; k < 3; k++) { v[k] += a[k + 1] * (touch[i] ? ROLL : 1) * dt; speed += v[k] * v[k]; }
            speed = sqrtf(speed); float most = speed > cap ? cap / speed : 1;  /* never so fast that it could pass through another */
            for (int k = 0; k < 3; k++) { B[3 * i + k] = p[k]; p[k] += v[k] * most * dt; }
            touch[i] = 0; o[3] = INFINITY; at(p, a, 1); if (a[0] < -0.35f) continue;  /* clear of the ground */
            float slope = 0;
            for (int k = 0; k < 3; k++) { float q[3] = {p[0], p[1], p[2]}, u, w; q[k] -= e; at(q, &u, 1); q[k] += 2 * e; at(q, &w, 1); o[k] = u - w; slope += o[k] * o[k]; }
            slope = sqrtf(slope) + 1e-9f; for (int k = 0; k < 3; k++) o[k] /= slope;
            o[3] = fmaxf(-size, -a[0] * 2 * e / slope);  /* the ground near here, taken as flat: a drop's middle q is dot(o, q) + o[3] above it */
            for (int k = 0; k < 3; k++) o[3] -= o[k] * p[k];
        }
        memset(start, 0, (slots + 2) * 4);
        #pragma omp parallel for
        for (int i = 0; i < n; i++) { int c[3]; for (int k = 0; k < 3; k++) { float x = P[3 * i + k]; x -= L * floorf(x / L); c[k] = (int)(x / L * C); if (c[k] >= C) c[k] = 0; } home[i] = C * (C * c[0] + c[1]) + c[2]; slot[i] = SLOT(home[i]); }
        for (int i = 0; i < n; i++) start[slot[i] + 1]++;
        for (unsigned c = 0; c < slots; c++) start[c + 1] += start[c];
        for (int i = n - 1; i >= 0; i--) order[--start[slot[i] + 1]] = i;  /* now start[c + 1] is the first in slot c */
        start[slots + 1] = n;
        #pragma omp parallel for schedule(dynamic, 2048)
        for (int i = 0; i < n; i++) {  /* the drops each one could touch during this step */
            int h = home[i], x = h / C / C, y = h / C % C, z = h % C, m = 0;
            for (int a = -1; a < 2; a++) for (int b = -1; b < 2; b++) for (int c = -1; c < 2; c++) {
                int cell = C * (C * ((x + a + C) % C) + (y + b + C) % C) + (z + c + C) % C; unsigned o = SLOT(cell);
                for (int s = start[o + 1]; s < start[o + 2] && m < MOST; s++) {
                    int j = order[s]; if (j == i || home[j] != cell) continue;
                    float len = 0; for (int k = 0; k < 3; k++) { float d = near(P[3 * i + k] - P[3 * j + k]); len += d * d; }
                    if (len < size * size * 1.32f) beside[(size_t)MOST * i + m++] = j;
                }
            }
            count[i] = m;
        }
        for (int pass = 0; pass < passes; pass++) {
            #pragma omp parallel for schedule(dynamic, 4096)
            for (int i = 0; i < n; i++) {
                const float *p = P + 3 * i, *o = plane + 4 * i; float *q = Q + 3 * i, push[3] = {0, 0, 0}; int met = 0;
                if (held[i]) { memcpy(q, p, 12); continue; }
                for (int s = 0; s < count[i]; s++) {
                    int j = beside[(size_t)MOST * i + s]; float d[3], len = 0;
                    for (int k = 0; k < 3; k++) { d[k] = near(p[k] - P[3 * j + k]); len += d[k] * d[k]; }
                    if (len >= size * size) continue;
                    len = sqrtf(len) + 1e-9f; met++; for (int k = 0; k < 3; k++) push[k] += d[k] * (size - len) / len / 2;
                }
                float ease = met > 3 ? 3.0f / met : 1; for (int k = 0; k < 3; k++) q[k] = p[k] + push[k] * ease;
                if (met) touch[i] = 1;
                if (o[3] == INFINITY) continue;
                float lift = r - o[3]; for (int k = 0; k < 3; k++) lift -= o[k] * q[k];
                if (lift > 0) { touch[i] = 1; for (int k = 0; k < 3; k++) q[k] += o[k] * lift; }
            }
            float *t = P; P = Q; Q = t;
        }
        #pragma omp parallel for
        for (int i = 0; i < n; i++) for (int k = 0; k < 3; k++) { float d = P[3 * i + k] - B[3 * i + k]; V[3 * i + k] = d / dt * (touch[i] ? slow : 1); P[3 * i + k] -= L * floorf(P[3 * i + k] / L); }
    }
    f = fopen(argv[2], "wb");
    for (int i = 0; i < n; i++) { float *v = V + 3 * i, s = sqrtf(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]); fwrite(P + 3 * i, 4, 3, f); fwrite(&s, 4, 1, f); }
    return fclose(f);
}
