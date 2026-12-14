/* Four by four samples per logical pixel. Keep the subpixel spring offset
   until sampling, even when Windows scales the finished scene. */
enum { PAD = 5, TRACK_W = 38, TRACK_H = 22, RADIUS = 11, KNOB_RADIUS = 9,
       W = TRACK_W + 2 * PAD, H = TRACK_H + 2 * PAD, UNITS = 10000 };
enum { BACKGROUND = 0x121315, OFF = 0x262729, BLUE = 0x4392f7, KNOB = 0xfafafa };

static unsigned sample(int x, int y, int knob, int on, int focus, int pressed)
{
    /* Distances in eighths of a point from the nearest part of the spine. */
    const int start = 8 * RADIUS, end = 8 * (TRACK_W - RADIUS);
    int dx = x < start ? start - x : x > end ? x - end : 0;
    int dy = y - start;
    int distance = dx * dx + dy * dy;
    int inner = 8 * (RADIUS + 2), outer = 8 * (RADIUS + 4);
    if (focus && distance >= inner * inner && distance < outer * outer)
        return BLUE;
    if (distance >= start * start)
        return BACKGROUND;
    int radius = 8 * KNOB_RADIUS;
    dx = x - knob - radius;
    unsigned color = dx * dx + dy * dy < radius * radius ? KNOB : on ? BLUE : OFF;
    if (!pressed)
        return color;
    return (((color & 0xff00ff) * 7 / 8) & 0xff00ff) |
           (((color & 0xff00) * 7 / 8) & 0xff00);
}

static void raster(unsigned pixels[H][W], int knob_units, int on, int focus, int pressed)
{
    int knob = (knob_units * 8 + UNITS / 2) / UNITS;
    for (int y = 0; y < H; ++y) {
        for (int x = 0; x < W; ++x) {
            unsigned red = 0, green = 0, blue = 0;
            for (int j = 1; j < 8; j += 2) {
                for (int i = 1; i < 8; i += 2) {
                    unsigned color = sample((x-PAD)*8+i, (y-PAD)*8+j, knob, on, focus, pressed);
                    red += color >> 16;
                    green += (color >> 8) & 255;
                    blue += color & 255;
                }
            }
            pixels[y][x] = ((red / 16) << 16) | ((green / 16) << 8) | (blue / 16);
        }
    }
}
