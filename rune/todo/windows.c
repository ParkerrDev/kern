#include "../hello/windows/win32.h"
#include "selftest.h"

IMPORT(gdi32, int, SetBkMode)(Handle, int);
IMPORT(gdi32, int, SaveDC)(Handle);
IMPORT(gdi32, int, RestoreDC)(Handle, int);
IMPORT(gdi32, int, IntersectClipRect)(Handle, int, int, int, int);
IMPORT(gdi32, int, RoundRect)(Handle, int, int, int, int, int, int);
IMPORT(gdi32, Handle, GetStockObject)(int);
IMPORT(gdi32, Handle, CreateCompatibleDC)(Handle);
IMPORT(gdi32, int, DeleteDC)(Handle);
IMPORT(gdi32, Handle, CreateCompatibleBitmap)(Handle, int, int);
IMPORT(gdi32, int, BitBlt)(Handle, int, int, int, int, Handle, int, int, unsigned);

static Todo scene;
static Canvas display;
static Handle body, small, hand, arrow;
static Clock last, fraction;
static int ticking;

static void failed(void) { ExitProcess(65); }

static int animate(void)
{
    int enabled = 0;
    SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, &enabled, 0);
    return enabled;
}

static void refresh(Handle hwnd)
{
    InvalidateRect(hwnd, 0, 0);
    if (moving(&scene) && !ticking) {
        fraction = 0;
        last = GetTickCount64();
        ticking = SetTimer(hwnd, 1, 1000/FPS, 0) != 0;
        if (!ticking)
            ExitProcess(1);
    }
}

static void draw(Handle target)
{
    Handle dc = CreateCompatibleDC(target);
    Handle bitmap = CreateCompatibleBitmap(target, WIDTH, HEIGHT);
    if (!dc || !bitmap)
        ExitProcess(1);
    Handle old = SelectObject(dc, bitmap);
    SelectObject(dc, GetStockObject(8)); /* NULL_PEN */
    SetBkMode(dc, 1);
    draw_scene(&display, &scene);
    for (int i = 0; i < display.count; i++) {
        Draw d = display.items[i];
        int rgb = (d.color>>16) | (d.color&0xff00) | ((d.color&255)<<16);
        Rect r = {d.x, d.y, d.x+d.w, d.y+d.h};
        if (d.kind == CLIP) {
            SaveDC(dc);
            IntersectClipRect(dc, r.left, r.top, r.right, r.bottom);
        } else if (d.kind == RESTORE) {
            RestoreDC(dc, -1);
        } else if (d.kind == BOX) {
            Handle brush = CreateSolidBrush(rgb);
            if (d.radius) {
                Handle previous = SelectObject(dc, brush);
                RoundRect(dc, r.left, r.top, r.right, r.bottom, d.radius*2, d.radius*2);
                SelectObject(dc, previous);
            } else {
                FillRect(dc, &r, brush);
            }
            DeleteObject(brush);
        } else {
            Wide text[32];
            int n = 0;
            while (n < 31 && d.text[n]) {
                text[n] = (unsigned char)d.text[n];
                n++;
            }
            text[n] = 0;
            SelectObject(dc, d.kind == BODY ? body : small);
            SetTextColor(dc, rgb);
            DrawTextW(dc, text, n, &r, DT_VCENTER|DT_SINGLELINE);
        }
    }
    BitBlt(target, 0, 0, WIDTH, HEIGHT, dc, 0, 0, 0x00cc0020);
    SelectObject(dc, old);
    DeleteObject(bitmap);
    DeleteDC(dc);
}

static Result frame(Handle hwnd, unsigned message, Word w, Result data)
{
    int x = (short)data, y = (short)(data>>16);
    switch (message) {
    case WM_PAINT: {
        Paint p;
        Handle dc = BeginPaint(hwnd, &p);
        draw(dc);
        EndPaint(hwnd, &p);
        return 0;
    }
    case WM_ERASEBKGND:
        return 1;
    case WM_TIMER: {
        Clock now = GetTickCount64();
        advance(&scene, (now-last)*1000, &fraction);
        last = now;
        if (!moving(&scene)) {
            KillTimer(hwnd, 1);
            ticking = 0;
        }
        break;
    }
    case WM_LBUTTONDOWN:
        SetFocus(hwnd);
        SetCapture(hwnd);
        down(&scene, x, y, animate());
        break;
    case WM_MOUSEMOVE:
        SetCursor(hit(&scene, x, y) < 0 ? arrow : hand);
        if (scene.held < 0)
            return 0;
        drag(&scene, x, y, animate());
        break;
    case WM_LBUTTONUP:
        up(&scene, x, y, animate());
        ReleaseCapture();
        break;
    case WM_CAPTURECHANGED:
        if (scene.held < 0)
            return 0;
        cancel_press(&scene);
        break;
    case WM_KILLFOCUS:
        cancel_press(&scene);
        break;
    case 0x020a: /* WM_MOUSEWHEEL */
        wheel(&scene, -(short)(w>>16)*40/120);
        break;
    case WM_KEYDOWN:
        if (GetKeyState(VK_CONTROL) < 0 || GetKeyState(VK_MENU) < 0 ||
            GetKeyState(VK_LWIN) < 0 || GetKeyState(VK_RWIN) < 0)
            return DefWindowProcW(hwnd, message, w, data);
        if (w == 9)
            key(&scene, GetKeyState(16) < 0 ? -1 : 1, animate());
        else if ((w == VK_RETURN || w == VK_SPACE) && !(data & (1<<30)))
            key(&scene, 0, animate());
        break;
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    default:
        return DefWindowProcW(hwnd, message, w, data);
    }
    refresh(hwnd);
    return 0;
}

static unsigned run(int timed)
{
    initialize(&scene, timed);
    Handle app = GetModuleHandleW(0);
    arrow = LoadCursorW(0, (const Wide *)32512);
    hand = LoadCursorW(0, (const Wide *)32649);
    body = CreateFontW(-13, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, u"Segoe UI");
    small = CreateFontW(-12, 0, 0, 0, 500, 0, 0, 0, 1, 0, 0, 5, 0, u"Segoe UI");
    WindowClass cls = {.procedure = frame, .instance = app, .cursor = arrow, .name = u"RuneTodo"};
    if (!app || !arrow || !hand || !body || !small || !RegisterClassW(&cls))
        return 1;
    unsigned style = WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX;
    Rect r = {0, 0, WIDTH, HEIGHT};
    if (!AdjustWindowRect(&r, style, 0))
        return 1;
    Handle window = CreateWindowExW(0, cls.name, u"Todo", style, CW_USEDEFAULT, CW_USEDEFAULT,
                                    r.right-r.left, r.bottom-r.top, 0, 0, app, 0);
    if (!window)
        return 1;
    ShowWindow(window, SW_SHOW);
    Message message;
    int status;
    while ((status = GetMessageW(&message, 0, 0, 0)) > 0) {
        TranslateMessage(&message);
        DispatchMessageW(&message);
    }
    DeleteObject(body);
    DeleteObject(small);
    return status < 0;
}

static int argument(const Wide *p, const Wide *value)
{
    while (*value && *p == *value) {
        p++;
        value++;
    }
    while (*p == ' ' || *p == '\t')
        p++;
    return !*value && !*p;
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
    if (!*p || argument(p, u"--scene default"))
        ExitProcess(run(0));
    if (argument(p, u"--scene timed"))
        ExitProcess(run(1));
    if (argument(p, u"/test"))
        ExitProcess(selftest(&scene, &display));
    ExitProcess(64);
}
