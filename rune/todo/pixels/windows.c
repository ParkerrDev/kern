static void draw(Handle target)
{
    /* A negative height specifies top-down 32-bit BI_RGB. */
    static const BitmapHeader header = {
        .size = sizeof(BitmapHeader), .width = WIDTH, .height = -HEIGHT, .planes = 1, .bits = 32
    };
    render(&scene, &display);
    SetDIBitsToDevice(target, 0, 0, WIDTH, HEIGHT, 0, 0, 0, HEIGHT, bgra, &header, 0);
}
