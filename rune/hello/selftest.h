#ifndef RUNE_HELLO_SELFTEST_H
#define RUNE_HELLO_SELFTEST_H
#include "scene.h"

/* Exercise the embedded module and the same transition path as the window. */
static inline int scene_selftest(void)
{
    Scene s = {0, 0, 0};
    if (scene_get(&s, SC_LEFT, 0, 0) != 1410000 ||
        scene_get(&s, SC_TOP, 0, 0) != 1051250 ||
        scene_get(&s, SC_HIT, 145, 106) != 0 ||
        scene_get(&s, SC_HIT, 146, 106) != 1)
        return 1;
    if (scene_update(&s, SC_CLICK, 145, 106, 1) || s.on != 0 ||
        scene_update(&s, SC_CLICK, 146, 106, 1) || s.on != 1 ||
        scene_get(&s, SC_CHECKED, 0, 0) != 1 || scene_moving(&s) != 1)
        return 2;
    for (int i = 1; i <= 66; ++i) {
        if (scene_update(&s, SC_TICK, 0, 0, 1))
            return 3;
        if (i == 6 && (s.position != 114468 || s.speed != 818637))
            return 4;
    }
    if (s.position != 160000 || s.speed || scene_moving(&s) != 0 ||
        scene_get(&s, SC_KNOB_X, 0, 0) != 180000)
        return 5;
    if (scene_update(&s, SC_SPACE, 0, 0, 0) || s.on || s.position || s.speed ||
        scene_update(&s, SC_ENTER, 0, 0, 0) || s.on != 1 || s.position != 160000 ||
        scene_update(&s, SC_ACTIVATE, 0, 0, 0) || s.on || s.position || s.speed)
        return 6;
    s.on = 2;
    if (scene_update(&s, SC_TICK, 0, 0, 1) == 0 || s.on != 2 ||
        s.position || s.speed || scene_moving(&s) != -1)
        return 7;
    return 0;
}
#endif
