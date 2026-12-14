- (void)drawRect:(NSRect)rect
{
    (void)rect;
    int scale = self.window.backingScaleFactor >= 1.5 ? 2 : 1;
    render(&scene, scale);
    unsigned char *planes[5] = {bgra};
    NSBitmapImageRep *image = [[NSBitmapImageRep alloc]
        initWithBitmapDataPlanes:planes pixelsWide:WIDTH*scale pixelsHigh:HEIGHT*scale
        bitsPerSample:8 samplesPerPixel:4 hasAlpha:YES isPlanar:NO
        colorSpaceName:NSDeviceRGBColorSpace
        bitmapFormat:NSBitmapFormatAlphaFirst | NSBitmapFormatThirtyTwoBitLittleEndian
        bytesPerRow:WIDTH*scale*4 bitsPerPixel:32];
    if (!image)
        failed();
    [image drawInRect:NSMakeRect(0, 0, WIDTH, HEIGHT)
             fromRect:NSZeroRect operation:NSCompositingOperationCopy fraction:1
       respectFlipped:YES hints:@{NSImageHintInterpolation: @(NSImageInterpolationNone)}];
}
