#include "../selftest.h"
#include "win32.h"
#include "raster.h"

enum { WIDTH = 320, HEIGHT = 200, HZ = 60, TIMER = 1 };
static Handle window, button, font, background, arrow, hand;
static Procedure standard_button;
static Scene scene;
static int left, top, held, inside, keyboard, timing;
static Word last, remainder;
static unsigned pixels[H][W];

static long long get(enum SceneField field, int x, int y)
{
    long long value = scene_get(&scene, field, x, y);
    if (value == SC_ERROR)
        ExitProcess(65);
    return value;
}

static int moving(void)
{
    int value = scene_moving(&scene);
    if (value < 0)
        ExitProcess(65);
    return value;
}

static void dispatch(enum SceneEvent event, int x, int y)
{
    int animate = 0;
    SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, &animate, 0);
    if (scene_update(&scene, event, x, y, animate))
        ExitProcess(65);
    SendMessageW(button, BM_SETCHECK, get(SC_CHECKED, 0, 0), 0);
    NotifyWinEvent(EVENT_OBJECT_STATECHANGE, button, OBJID_CLIENT, 0);
    InvalidateRect(window, 0, 0);
    InvalidateRect(button, 0, 0);
    if (!timing && moving()) {
        remainder = 0;
        last = GetTickCount64();
        timing = SetTimer(button, TIMER, 1000 / HZ, 0) != 0;
        if (!timing)
            ExitProcess(1);
    }
}

static void tick(void)
{
    Word now = GetTickCount64(), elapsed = now - last;
    last = now;
    remainder += HZ * (elapsed > 1000 ? 1000 : elapsed);
    for (unsigned i = 0; i < remainder / 1000 && moving(); ++i)
        if (scene_update(&scene, SC_TICK, 0, 0, 1))
            ExitProcess(65);
    remainder %= 1000;
    InvalidateRect(button, 0, 0);
    if (!moving()) {
        KillTimer(button, TIMER);
        timing = 0;
    }
}

static void paint_switch(Handle hwnd)
{
    static const BitmapHeader bitmap = {
        .size = sizeof(BitmapHeader), .width = W, .height = -H, .planes = 1, .bits = 32
    };
    Paint paint;
    Handle dc = BeginPaint(hwnd, &paint);
    raster(pixels, (int)get(SC_KNOB_X, 0, 0), (int)scene.on,
           keyboard && GetFocus() == hwnd, held && inside);
    SetDIBitsToDevice(dc, 0, 0, W, H, 0, 0, 0, H, pixels, &bitmap, 0);
    EndPaint(hwnd, &paint);
}

static int hit(int x, int y)
{
    return get(SC_HIT, x, y) == 1;
}

/* The native checkbox still answers accessibility requests. Pointer capture
   only arms it inside the Kern outline. Release outside cancels the press. */
static Result control(Handle hwnd, unsigned message, Word key, Result data)
{
    int x = left + (short)data - PAD;
    int y = top + (short)(data >> 16) - PAD;
    switch (message) {
    case WM_PAINT:
        paint_switch(hwnd);
        return 0;
    case WM_ERASEBKGND:
        return 1;
    case WM_SETCURSOR: {
        Point p;
        int hot = GetCursorPos(&p) && ScreenToClient(hwnd, &p) &&
                  hit(left + p.x - PAD, top + p.y - PAD);
        SetCursor(hot ? hand : arrow);
        return 1;
    }
    case WM_LBUTTONDBLCLK:
    case WM_LBUTTONDOWN:
        if (hit(x, y)) {
            keyboard = 0;
            SetFocus(hwnd);
            SetCapture(hwnd);
            held = inside = 1;
            InvalidateRect(hwnd, 0, 0);
        }
        return 0;
    case WM_MOUSEMOVE:
        if (held && inside != hit(x, y)) {
            inside = !inside;
            InvalidateRect(hwnd, 0, 0);
        }
        return 0;
    case WM_LBUTTONUP:
        if (held) {
            held = 0;
            ReleaseCapture();
            InvalidateRect(hwnd, 0, 0);
            if (hit(x, y))
                dispatch(SC_CLICK, x, y);
        }
        return 0;
    case WM_CAPTURECHANGED:
        held = 0;
        InvalidateRect(hwnd, 0, 0);
        return 0;
    case WM_SETFOCUS:
    case WM_KILLFOCUS:
        InvalidateRect(hwnd, 0, 0);
        break;
    case WM_KEYDOWN:
        keyboard = 1;
        InvalidateRect(hwnd, 0, 0);
        if ((key == VK_SPACE || key == VK_RETURN) && !(data & (1LL << 30)) &&
            GetKeyState(VK_CONTROL) >= 0 && GetKeyState(VK_MENU) >= 0 &&
            GetKeyState(VK_LWIN) >= 0 && GetKeyState(VK_RWIN) >= 0)
            dispatch(key == VK_SPACE ? SC_SPACE : SC_ENTER, 0, 0);
        return 0;
    case WM_KEYUP:
    case WM_CHAR:
        return 0;
    case BM_CLICK:
        dispatch(SC_ACTIVATE, 0, 0);
        return 0;
    case WM_TIMER:
        if (key == TIMER && timing) {
            tick();
            return 0;
        }
        break;
    }
    return CallWindowProcW(standard_button, hwnd, message, key, data);
}

static Result frame(Handle hwnd, unsigned message, Word key, Result data)
{
    switch (message) {
    case WM_SETFOCUS:
        if (button)
            SetFocus(button);
        return 0;
    case WM_PAINT: {
        Paint paint;
        Handle dc = BeginPaint(hwnd, &paint);
        FillRect(dc, &paint.area, background);
        Handle old = SelectObject(dc, font);
        SetBkColor(dc, 0x151312);
        SetTextColor(dc, 0xf2f0ef);
        Rect label = {0, top - 32, WIDTH, top - 16};
        DrawTextW(dc, scene.on ? u"Lights on" : u"Lights off", -1, &label,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        SelectObject(dc, old);
        EndPaint(hwnd, &paint);
        return 0;
    }
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, message, key, data);
}

static unsigned run(void)
{
    Handle app = GetModuleHandleW(0);
    arrow = LoadCursorW(0, (const Wide *)32512);
    hand = LoadCursorW(0, (const Wide *)32649);
    background = CreateSolidBrush(0x151312);
    font = CreateFontW(-13, 0, 0, 0, 600, 0, 0, 0, 1, 0, 0, 5, 0, u"Segoe UI");
    WindowClass cls = {.procedure = frame, .instance = app, .cursor = arrow, .name = u"RuneLights"};
    if (!app || !arrow || !hand || !font || !background || !RegisterClassW(&cls))
        return 1;
    unsigned style = WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX | WS_CLIPCHILDREN;
    Rect r = {0, 0, WIDTH, HEIGHT};
    if (!AdjustWindowRect(&r, style, 0))
        return 1;
    window = CreateWindowExW(0, cls.name, u"Hello", style, CW_USEDEFAULT, CW_USEDEFAULT,
                            r.right-r.left, r.bottom-r.top, 0, 0, app, 0);
    if (!window)
        return 1;
    left = (int)(get(SC_LEFT, 0, 0) / UNITS);
    top = (int)(get(SC_TOP, 0, 0) / UNITS);
    button = CreateWindowExW(0, u"BUTTON", u"Lights", WS_CHILD|WS_VISIBLE|WS_TABSTOP|BS_CHECKBOX,
                            left-PAD, top-PAD, W, H, window, (Handle)1, app, 0);
    if (!button)
        return 1;
    standard_button = (Procedure)SetWindowLongPtrW(button, GWLP_WNDPROC, (Result)control);
    if (!standard_button)
        return 1;
    ShowWindow(window, SW_SHOW);
    Message message;
    int status;
    while ((status = GetMessageW(&message, 0, 0, 0)) > 0) {
        TranslateMessage(&message);
        DispatchMessageW(&message);
    }
    DeleteObject(font);
    DeleteObject(background);
    return status < 0;
}

static unsigned selftest(void)
{
    int status = scene_selftest();
    if (status)
        return status;
    raster(pixels, 20000, 0, 0, 0);
    if (pixels[PAD+11][PAD+11] != KNOB || pixels[PAD+11][PAD+27] != OFF ||
        pixels[PAD][PAD] != BACKGROUND)
        return 8;
    raster(pixels, 180000, 1, 1, 0);
    if (pixels[PAD+11][PAD+11] != BLUE || pixels[PAD+11][PAD+27] != KNOB ||
        pixels[PAD+11][PAD-3] != BLUE)
        return 9;
    return 0;
}

void start(void)
{
    const Wide *p = GetCommandLineW();
    int quoted = 0;
    while (*p && (quoted || (*p != ' ' && *p != '\t'))) {
        if (*p == '"')
            quoted = !quoted;
        ++p;
    }
    while (*p == ' ' || *p == '\t')
        ++p;
    if (!*p)
        ExitProcess(run());
    const Wide *flag = u"/test";
    while (*flag && *p == *flag) {
        ++p;
        ++flag;
    }
    while (*p == ' ' || *p == '\t')
        ++p;
    ExitProcess(*flag || *p ? 64 : selftest());
}
