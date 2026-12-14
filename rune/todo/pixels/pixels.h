/* Each single-window application retains two independent stream arenas. */
#include "pixel_storage.h"
static Clock raster[(PIXEL_STORAGE+7)/8];
static unsigned char bgra[WIDTH*HEIGHT*4*4];
static struct {
    unsigned tag, progress;
    Canvas list;
} request;
_Static_assert(sizeof(request) == sizeof(Canvas)+8, "window packet layout");
extern int kern_pixels(Clock *);

static unsigned render(Todo *s, int scale)
{
    if (scale != 1 && scale != 2)
        failed();
    draw_scene(&request.list, s);
    if (request.list.count > 93)
        failed();
    /* RT1X or RT2X in little-endian order, then thousandths of a point. */
    request.tag = scale == 2 ? 0x58325452u : 0x58315452u;
    request.progress = s->pos < 0 ? 0 : s->pos > 312000 ? 312000 : s->pos;
    Clock n = 12 + sizeof(Draw)*request.list.count;
    unsigned bytes = WIDTH*HEIGHT*4*scale*scale;
    raster[4] = (Clock)&request;
    raster[5] = n;
    raster[6] = 0;
    raster[7] = (Clock)bgra;
    raster[8] = bytes;
    raster[9] = 0;
    int status = kern_pixels(raster);
    raster[4] = raster[7] = 0;
    if (status || raster[6] != n || raster[9] != bytes)
        failed();
    return bytes;
}

/* Display-free replay also switches back to 1x on the same arena. */
static int pixel_test(Todo *s, Canvas *list)
{
    int status = selftest(s, list);
    if (status)
        return status;
    for (int timed = 0; timed < 2; ++timed) {
        initialize(s, timed);
        for (int scale = 1; scale <= 2; ++scale) {
            unsigned n = render(s, scale);
            unsigned hash = 2166136261u;
            for (unsigned i = 0; i < n; ++i)
                hash = (hash ^ bgra[i])*16777619u;
            unsigned expected = scale == 1 ? (timed ? 0xa7965dcbu : 0x18180c9bu)
                                            : (timed ? 0x4826a451u : 0x26392e8bu);
            if (hash != expected)
                return 66;
        }
    }
    return 0;
}
