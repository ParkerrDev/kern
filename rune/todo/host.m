#import <AppKit/AppKit.h>
#include <stdlib.h>
#include <string.h>
#include "selftest.h"

static Todo scene;
static Canvas display;

static void failed(void) { exit(65); }

static int animate(void)
{
    return !NSWorkspace.sharedWorkspace.accessibilityDisplayShouldReduceMotion;
}

static Clock micros(void)
{
    return (Clock)(NSProcessInfo.processInfo.systemUptime*1000000);
}

@interface TodoView : NSView <NSWindowDelegate> {
    NSTimer *_timer;
    Clock _last, _fraction;
}
@end

@implementation TodoView
- (BOOL)isFlipped { return YES; }
- (BOOL)isOpaque { return YES; }
- (BOOL)acceptsFirstResponder { return YES; }

- (void)drawRect:(NSRect)rect
{
    (void)rect;
    draw_scene(&display, &scene);
    NSFont *body = [NSFont fontWithName:@"Inter-Regular" size:13] ?: [NSFont systemFontOfSize:13];
    NSFont *small = [NSFont fontWithName:@"Inter-Medium" size:12] ?:
                    [NSFont systemFontOfSize:12 weight:NSFontWeightMedium];
    for (int i = 0; i < display.count; i++) {
        Draw d = display.items[i];
        NSRect frame = NSMakeRect(d.x, d.y, d.w, d.h);
        NSColor *color = [NSColor colorWithSRGBRed:(d.color>>16)/255.
                            green:((d.color>>8)&255)/255. blue:(d.color&255)/255. alpha:1];
        if (d.kind == CLIP) {
            [NSGraphicsContext saveGraphicsState];
            NSRectClip(frame);
        } else if (d.kind == RESTORE) {
            [NSGraphicsContext restoreGraphicsState];
        } else if (d.kind == BOX) {
            [color setFill];
            CGFloat radius = MIN(d.radius, d.w/2.);
            [[NSBezierPath bezierPathWithRoundedRect:frame xRadius:radius yRadius:radius] fill];
        } else {
            NSString *text = [NSString stringWithUTF8String:d.text];
            NSDictionary *style = @{NSFontAttributeName: d.kind == BODY ? body : small,
                                     NSForegroundColorAttributeName: color};
            CGFloat h = [text sizeWithAttributes:style].height;
            [text drawAtPoint:NSMakePoint(d.x, d.y+(d.h-h)/2.) withAttributes:style];
        }
    }
}

- (void)frame:(NSTimer *)timer
{
    Clock now = micros();
    advance(&scene, now-_last, &_fraction);
    _last = now;
    self.needsDisplay = YES;
    if (!moving(&scene)) {
        [timer invalidate];
        _timer = nil;
    }
}

- (void)refresh
{
    self.needsDisplay = YES;
    if (!_timer && moving(&scene)) {
        _last = micros();
        _fraction = 0;
        _timer = [NSTimer timerWithTimeInterval:1./FPS target:self selector:@selector(frame:)
                                     userInfo:nil repeats:YES];
        [NSRunLoop.mainRunLoop addTimer:_timer forMode:NSRunLoopCommonModes];
    }
}

- (void)mouseDown:(NSEvent *)event
{
    NSPoint p = [self convertPoint:event.locationInWindow fromView:nil];
    [self.window makeFirstResponder:self];
    down(&scene, (int)p.x, (int)p.y, animate());
    [self refresh];
}

- (void)mouseDragged:(NSEvent *)event
{
    NSPoint p = [self convertPoint:event.locationInWindow fromView:nil];
    drag(&scene, (int)p.x, (int)p.y, animate());
    [self refresh];
}

- (void)mouseUp:(NSEvent *)event
{
    NSPoint p = [self convertPoint:event.locationInWindow fromView:nil];
    up(&scene, (int)p.x, (int)p.y, animate());
    [self refresh];
}

- (void)scrollWheel:(NSEvent *)event
{
    CGFloat points = -event.scrollingDeltaY * (event.hasPreciseScrollingDeltas ? 1 : 40);
    wheel(&scene, (int)MAX(-3000000., MIN(3000000., points)));
    [self refresh];
}

- (void)windowDidResignKey:(NSNotification *)note
{
    (void)note;
    cancel_press(&scene);
    self.needsDisplay = YES;
}

- (void)keyDown:(NSEvent *)event
{
    NSString *k = event.charactersIgnoringModifiers;
    if (event.modifierFlags & (NSEventModifierFlagControl | NSEventModifierFlagCommand |
                               NSEventModifierFlagOption)) {
        [super keyDown:event];
        return;
    }
    if (event.keyCode == 48) {
        key(&scene, event.modifierFlags & NSEventModifierFlagShift ? -1 : 1, animate());
    } else if ([k isEqualToString:@" "] || [k isEqualToString:@"\r"] || [k isEqualToString:@"\003"]) {
        if (!event.isARepeat)
            key(&scene, 0, animate());
    } else {
        [super keyDown:event];
        return;
    }
    [self refresh];
}
@end

@interface TodoApp : NSObject <NSApplicationDelegate>
@property(strong) NSWindow *window;
@end

@implementation TodoApp
- (void)applicationDidFinishLaunching:(NSNotification *)note
{
    (void)note;
    NSMenu *bar = [[NSMenu alloc] init];
    NSMenuItem *item = [bar addItemWithTitle:@"Todo" action:nil keyEquivalent:@""];
    item.submenu = [[NSMenu alloc] initWithTitle:@"Todo"];
    [item.submenu addItemWithTitle:@"Close Window" action:@selector(performClose:) keyEquivalent:@"w"];
    [item.submenu addItemWithTitle:@"Quit Todo" action:@selector(terminate:) keyEquivalent:@"q"];
    NSApp.mainMenu = bar;
    NSRect rect = NSMakeRect(0, 0, WIDTH, HEIGHT);
    self.window = [[NSWindow alloc] initWithContentRect:rect
        styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable
        backing:NSBackingStoreBuffered defer:NO];
    self.window.releasedWhenClosed = NO;
    self.window.title = @"Todo";
    TodoView *view = [[TodoView alloc] initWithFrame:rect];
    self.window.contentView = view;
    self.window.delegate = view;
    [self.window makeFirstResponder:view];
    [self.window center];
    [self.window makeKeyAndOrderFront:nil];
}

- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)app
{
    (void)app;
    return YES;
}
@end

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "--test"))
        return selftest(&scene, &display);
    int timed = argc == 3 && !strcmp(argv[1], "--scene") && !strcmp(argv[2], "timed");
    initialize(&scene, timed);
    @autoreleasepool {
        NSApplication *app = NSApplication.sharedApplication;
        [app setActivationPolicy:NSApplicationActivationPolicyRegular];
        TodoApp * __attribute__((objc_precise_lifetime)) delegate = [[TodoApp alloc] init];
        app.delegate = delegate;
        [app run];
        app.delegate = nil;
    }
    return 0;
}
