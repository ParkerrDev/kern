/* Both arenas live for the lifetime of this single-window host. No system
   text or geometry calls are needed between the two stream invocations. */
#include "pixel_storage.h"
static Clock raster[(PIXEL_STORAGE+7)/8];
static unsigned char bgra[WIDTH*HEIGHT*4];
extern int kern_pixels(Clock *);

static void render(Todo *s, Canvas *list)
{
    draw_scene(list, s);
    if (list->count > 93)
        failed();
    Clock n = 4 + sizeof(Draw)*list->count;
    raster[4] = (Clock)list;
    raster[5] = n;
    raster[6] = 0;
    raster[7] = (Clock)bgra;
    raster[8] = sizeof bgra;
    raster[9] = 0;
    int status = kern_pixels(raster);
    raster[4] = raster[7] = 0;
    if (status || raster[6] != n || raster[9] != sizeof bgra)
        failed();
}

/* Quick display-free check for installed kits. Full frame tests use BLAKE3. */
static int pixel_test(Todo *s, Canvas *list)
{
    int status = selftest(s, list);
    if (status)
        return status;
    for (int timed = 0; timed < 2; ++timed) {
        initialize(s, timed);
        render(s, list);
        unsigned hash = 2166136261u;
        for (unsigned i = 0; i < sizeof bgra; ++i)
            hash = (hash ^ bgra[i])*16777619u;
        if (hash != (timed ? 0x1e1706f3u : 0xce07703fu))
            return 66;
    }
    return 0;
}
