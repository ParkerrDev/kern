#import <AppKit/AppKit.h>
#include <stdlib.h>
#include <string.h>
#include "../selftest.h"

enum { Width = 320, Height = 200, Units = 10000, Hz = 60 };

static long long readField(const Scene *scene, enum SceneField field, int x, int y)
{
    long long value = scene_get(scene, field, x, y);
    if (value == SC_ERROR)
        exit(EXIT_FAILURE);
    return value;
}

static BOOL hit(const Scene *scene, NSPoint p)
{
    return p.x >= 0 && p.y >= 0 && p.x < Width && p.y < Height &&
           readField(scene, SC_HIT, (int)p.x, (int)p.y);
}

static NSColor *rgb(CGFloat r, CGFloat g, CGFloat b)
{
    return [NSColor colorWithSRGBRed:r green:g blue:b alpha:1];
}

static NSBezierPath *capsule(NSRect rect)
{
    CGFloat radius = NSHeight(rect) / 2;
    return [NSBezierPath bezierPathWithRoundedRect:rect xRadius:radius yRadius:radius];
}

@interface Lights : NSView <NSAccessibilitySwitch, NSWindowDelegate> {
    Scene _scene;
    BOOL _tracking, _pressed, _keyboard;
    NSTimer *_timer;
    NSTimeInterval _last, _fraction;
}
@end

@implementation Lights

- (BOOL)isFlipped { return YES; }
- (BOOL)isOpaque { return YES; }
- (BOOL)acceptsFirstResponder { return YES; }

- (NSRect)track
{
    return NSMakeRect(readField(&_scene, SC_LEFT, 0, 0) / Units,
                      readField(&_scene, SC_TOP, 0, 0) / Units, 38, 22);
}

- (void)drawRect:(NSRect)dirtyRect
{
    [rgb(0.069670, 0.073178, 0.080390) setFill];
    NSRectFill(dirtyRect);
    NSRect track = [self track];
    NSColor *accent = rgb(0.261663, 0.572092, 0.970196);
    NSString *title = _scene.on ? @"Lights on" : @"Lights off";
    NSFont *font = [NSFont fontWithName:@"Inter-SemiBold" size:13] ?:
                   [NSFont systemFontOfSize:13 weight:NSFontWeightSemibold];
    NSDictionary *style = @{NSFontAttributeName: font,
                             NSForegroundColorAttributeName: rgb(0.937241, 0.941239, 0.949427)};
    NSSize size = [title sizeWithAttributes:style];
    NSPoint origin = NSMakePoint(NSMidX(track) - size.width / 2,
                                 NSMinY(track) - 16 - (13 * 1.25 + size.height) / 2);
    [title drawAtPoint:origin withAttributes:style];
    if (_keyboard && self.window.keyWindow && self.window.firstResponder == self) {
        NSBezierPath *ring = capsule(NSInsetRect(track, -3, -3));
        ring.lineWidth = 2;
        [accent setStroke];
        [ring stroke];
    }
    NSColor *off = [NSColor colorWithWhite:1 alpha:0.085];
    [(_scene.on ? accent : off) setFill];
    [capsule(track) fill];
    CGFloat knob = readField(&_scene, SC_KNOB_X, 0, 0) / (CGFloat)Units;
    NSRect circle = NSMakeRect(NSMinX(track) + knob, NSMidY(track) - 9, 18, 18);
    [rgb(0.980256, 0.980256, 0.980256) setFill];
    [[NSBezierPath bezierPathWithOvalInRect:circle] fill];
    if (_pressed) {
        [[NSColor colorWithWhite:0 alpha:0.13] setFill];
        [capsule(track) fill];
    }
}

- (BOOL)moving
{
    int moving = scene_moving(&_scene);
    if (moving < 0)
        exit(EXIT_FAILURE);
    return moving != 0;
}

- (void)advance:(enum SceneEvent)event at:(NSPoint)p
{
    BOOL motion = !NSWorkspace.sharedWorkspace.accessibilityDisplayShouldReduceMotion;
    if (scene_update(&_scene, event, (int)p.x, (int)p.y, motion))
        exit(EXIT_FAILURE);
    self.needsDisplay = YES;
}

- (void)frame:(NSTimer *)timer
{
    NSTimeInterval now = NSProcessInfo.processInfo.systemUptime;
    _fraction += Hz * MIN(1.0, MAX(0.0, now - _last));
    _last = now;
    int steps = (int)_fraction;
    _fraction -= steps;
    for (int i = 0; i < steps && [self moving]; i++)
        [self advance:SC_TICK at:NSZeroPoint];
    if (![self moving]) {
        [timer invalidate];
        _timer = nil;
    }
}

- (void)activate:(enum SceneEvent)event at:(NSPoint)p
{
    [self advance:event at:p];
    NSAccessibilityPostNotification(self, NSAccessibilityValueChangedNotification);
    if (!_timer && [self moving]) {
        _last = NSProcessInfo.processInfo.systemUptime;
        _fraction = 0;
        _timer = [NSTimer timerWithTimeInterval:1.0 / Hz target:self selector:@selector(frame:)
                                      userInfo:nil repeats:YES];
        [NSRunLoop.mainRunLoop addTimer:_timer forMode:NSRunLoopCommonModes];
    }
}

- (NSPoint)point:(NSEvent *)event
{
    return [self convertPoint:event.locationInWindow fromView:nil];
}

- (void)mouseDown:(NSEvent *)event
{
    _tracking = _pressed = hit(&_scene, [self point:event]);
    if (_tracking) {
        _keyboard = NO;
        [self.window makeFirstResponder:self];
        self.needsDisplay = YES;
    }
}

- (void)mouseDragged:(NSEvent *)event
{
    _pressed = _tracking && hit(&_scene, [self point:event]);
    self.needsDisplay = YES;
}

- (void)mouseUp:(NSEvent *)event
{
    NSPoint p = [self point:event];
    BOOL click = _tracking && hit(&_scene, p);
    _tracking = _pressed = NO;
    self.needsDisplay = YES;
    if (click)
        [self activate:SC_CLICK at:p];
}

- (void)windowDidResignKey:(NSNotification *)note
{
    (void)note;
    _tracking = _pressed = NO;
    self.needsDisplay = YES;
}

- (void)windowDidBecomeKey:(NSNotification *)note
{
    (void)note;
    self.needsDisplay = YES;
}

- (void)keyDown:(NSEvent *)event
{
    NSEventModifierFlags mods = NSEventModifierFlagControl | NSEventModifierFlagOption |
                                NSEventModifierFlagCommand;
    NSString *key = event.charactersIgnoringModifiers;
    BOOL space = [key isEqualToString:@" "];
    BOOL enter = [key isEqualToString:@"\r"] || [key isEqualToString:@"\003"];
    if ((event.modifierFlags & mods) || !(space || enter)) {
        [super keyDown:event];
        return;
    }
    if (!event.isARepeat) {
        _keyboard = YES;
        [self activate:space ? SC_SPACE : SC_ENTER at:NSZeroPoint];
    }
}

- (BOOL)isAccessibilityElement { return YES; }
- (NSString *)accessibilityLabel { return @"Lights"; }
- (NSAccessibilityRole)accessibilityRole { return NSAccessibilityCheckBoxRole; }
- (NSAccessibilitySubrole)accessibilitySubrole { return NSAccessibilitySwitchSubrole; }
- (id)accessibilityParent { return self.window; }

- (NSRect)accessibilityFrame
{
    return [self.window convertRectToScreen:[self convertRect:[self track] toView:nil]];
}

- (NSString *)accessibilityValue
{
    return readField(&_scene, SC_CHECKED, 0, 0) ? @"on" : @"off";
}

- (BOOL)accessibilityPerformPress
{
    [self activate:SC_ACTIVATE at:NSZeroPoint];
    return YES;
}
@end

@interface App : NSObject <NSApplicationDelegate>
@property(strong) NSWindow *window;
@end

@implementation App
- (void)applicationDidFinishLaunching:(NSNotification *)note
{
    (void)note;
    NSMenu *bar = [[NSMenu alloc] init];
    NSMenuItem *item = [bar addItemWithTitle:@"Lights" action:nil keyEquivalent:@""];
    item.submenu = [[NSMenu alloc] initWithTitle:@"Lights"];
    [item.submenu addItemWithTitle:@"Close Window" action:@selector(performClose:) keyEquivalent:@"w"];
    [item.submenu addItemWithTitle:@"Quit Lights" action:@selector(terminate:) keyEquivalent:@"q"];
    NSApp.mainMenu = bar;
    NSRect rect = NSMakeRect(0, 0, Width, Height);
    NSWindowStyleMask style = NSWindowStyleMaskTitled | NSWindowStyleMaskClosable |
                              NSWindowStyleMaskMiniaturizable;
    self.window = [[NSWindow alloc] initWithContentRect:rect styleMask:style
                                              backing:NSBackingStoreBuffered defer:NO];
    self.window.releasedWhenClosed = NO;
    self.window.title = @"Hello";
    Lights *lights = [[Lights alloc] initWithFrame:rect];
    self.window.contentView = lights;
    self.window.delegate = lights;
    [self.window makeFirstResponder:lights];
    [self.window center];
    [self.window makeKeyAndOrderFront:nil];
}

- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)sender
{
    (void)sender;
    return YES;
}
@end

int main(int argc, char **argv)
{
    if (argc == 2 && strcmp(argv[1], "--test") == 0) {
        int status = scene_selftest();
        if (status)
            return status;
        Scene scene = {0};
        if (hit(&scene, NSMakePoint(145.99, 106.5)) ||
            !hit(&scene, NSMakePoint(146, 106.5)))
            return 8;
        return 0;
    }
    @autoreleasepool {
        NSApplication *app = NSApplication.sharedApplication;
        [app setActivationPolicy:NSApplicationActivationPolicyRegular];
        App * __attribute__((objc_precise_lifetime)) delegate = [[App alloc] init];
        app.delegate = delegate;
        [app run];
        app.delegate = nil;
    }
    return 0;
}
