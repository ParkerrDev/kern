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
    Clock length = send_event(s, 10, scale, 0, 0, &request.list, sizeof request.list);
    if (length < 4 || request.list.count < 2 || request.list.count > 93 ||
        length != 4 + sizeof(Draw)*request.list.count)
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

static unsigned frame_hash(Todo *s, int scale)
{
    unsigned n = render(s, scale);
    unsigned hash = 2166136261u;
    for (unsigned i = 0; i < n; ++i)
        hash = (hash ^ bgra[i])*16777619u;
    return hash;
}

/* Display-free replay switches back to 1x on the same two arenas.
   The initial and interrupted checkbox hashes use the original Rune BGRA. */
static int pixel_test(Todo *s, Canvas *list)
{
    int status = selftest(s, list);
    if (status)
        return status;
    for (int timed = 0; timed < 2; ++timed) {
        initialize(s, timed);
        if (frame_hash(s, 1) != (timed ? 0xa7965dcbu : 0x18180c9bu) ||
            frame_hash(s, 2) != (timed ? 0x4826a451u : 0x26392e8bu))
            return 66;
        /* Frame 10 of clear-2. Release interrupts the press after two
           ticks. Sample three ticks into the bar and color transitions. */
        Clock remainder = 0;
        down(s, 44, 58, 1);
        advance(s, 33334, &remainder);
        up(s, 44, 58, 1);
        advance(s, 50000, &remainder);
        if (frame_hash(s, 1) != (timed ? 0x582aea99u : 0xf49b3025u) ||
            frame_hash(s, 2) != (timed ? 0xe51b81ccu : 0xd5a279a6u))
            return 67;

        /* These two hashes pin the Kern output at frame 20. The full
           comparison with Rune allows one byte level per channel. */
        initialize(s, timed);
        int x = timed ? 36 : 300;
        int y = timed ? 175 : 58;
        remainder = 0;
        down(s, x, y, 1);
        advance(s, 150000, &remainder);
        up(s, x, y, 1);
        advance(s, 100000, &remainder);
        if (frame_hash(s, 1) != (timed ? 0x78f2243du : 0x72071b21u))
            return 68;
    }
    return 0;
}
