- (void)drawRect:(NSRect)rect
{
    (void)rect;
    render(&scene, &display);
    unsigned char *planes[5] = {bgra};
    NSBitmapImageRep *image = [[NSBitmapImageRep alloc]
        initWithBitmapDataPlanes:planes pixelsWide:WIDTH pixelsHigh:HEIGHT
        bitsPerSample:8 samplesPerPixel:4 hasAlpha:YES isPlanar:NO
        colorSpaceName:NSDeviceRGBColorSpace
        bitmapFormat:NSBitmapFormatAlphaFirst | NSBitmapFormatThirtyTwoBitLittleEndian
        bytesPerRow:WIDTH*4 bitsPerPixel:32];
    if (!image)
        failed();
    [image drawInRect:NSMakeRect(0, 0, WIDTH, HEIGHT)
             fromRect:NSZeroRect operation:NSCompositingOperationCopy fraction:1
       respectFlipped:YES hints:@{NSImageHintInterpolation: @(NSImageInterpolationNone)}];
}
