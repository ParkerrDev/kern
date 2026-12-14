#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#if defined(__aarch64__)
#include <sys/auxv.h>
#include <asm/hwcap.h>
#endif

typedef int (*Query)(const long long *, long long *);
extern int scalar_run(const long long *, long long *);
extern int kern_run(const long long *, long long *);
static Query query;
static unsigned calls;

static int measured(const long long *args, long long *out)
{
    calls++;
    return query(args, out);
}

#define kern_run measured
#ifdef TODO
#include "draw.h"
static Todo state;
static Canvas canvas;
static void failed(void) { exit(65); }

static void update(void)
{
    Clock fraction = 0;
    initialize(&state, 0);
    down(&state, 44, 98, 1);
    up(&state, 44, 98, 1);
    advance(&state, 100000, &fraction);
    draw_scene(&canvas, &state);
    if (state.count != 3 || state.completed != 2 || state.rows[1].checked != 1 ||
        state.pos != 158676 || state.velocity != 626894 || canvas.items[2].w != 159)
        exit(1);
}
#else
#include "scene.h"

static void update(void)
{
    Scene state = {0, 0, 0};
    if (scene_update(&state, SC_CLICK, 160, 116, 1))
        exit(1);
    for (int i = 0; i < 6; ++i)
        if (scene_update(&state, SC_TICK, 0, 0, 1))
            exit(1);
    if (state.on != 1 || state.position != 114468 || state.speed != 818637)
        exit(1);
}
#endif
#undef kern_run

static long long now(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t))
        exit(1);
    return 1000000000LL * t.tv_sec + t.tv_nsec;
}

enum { REPS = 16, PAIRS = 32 };

static long long batch(Query implementation, unsigned count)
{
    calls = 0;
    query = implementation;
    long long start = now();
    for (int i = 0; i < REPS; ++i)
        update();
    long long elapsed = now() - start;
    if (calls != REPS * count || elapsed <= 0)
        exit(1);
    return elapsed;
}

int main(void)
{
#if defined(__aarch64__)
    int hardware = !!(getauxval(AT_HWCAP) & HWCAP_CRC32);
#else
    int hardware = !!__builtin_cpu_supports("sse4.2");
#endif
    query = scalar_run;
    update();
    unsigned count = calls;
    batch(scalar_run, count);
    batch(kern_run, count);
    printf("%u %d %d %d\n", count, REPS, PAIRS, hardware);
    for (int i = 0; i < PAIRS; ++i) {
        long long first = batch(i % 2 ? kern_run : scalar_run, count);
        long long second = batch(i % 2 ? scalar_run : kern_run, count);
        printf("%lld %lld\n", first, second);
    }
    return 0;
}
