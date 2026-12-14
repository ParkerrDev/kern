/* The 64-bit Win32 subset used by Lights. build.py takes DLL imports from
   these same declarations. The window uses Windows' logical 96 DPI units. */
typedef void *Handle;
typedef unsigned short Wide;
typedef unsigned long long Word;
typedef long long Result;
typedef Result (*Procedure)(Handle, unsigned, Word, Result);

typedef struct { int x, y; } Point;
typedef struct { int left, top, right, bottom; } Rect;
typedef struct {
    unsigned style;
    Procedure procedure;
    int class_bytes, window_bytes;
    Handle instance, icon, cursor, background;
    const Wide *menu, *name;
} WindowClass;
typedef struct {
    Handle window;
    unsigned message;
    Word wparam;
    Result lparam;
    unsigned time;
    Point point;
    unsigned reserved;
} Message;
typedef struct {
    Handle dc;
    int erase;
    Rect area;
    int restore, update;
    unsigned char reserved[32];
} Paint;
typedef struct {
    unsigned size;
    int width, height;
    unsigned short planes, bits;
    unsigned compression, image_size;
    int x_resolution, y_resolution;
    unsigned colors, important;
} BitmapHeader;
_Static_assert(sizeof(WindowClass) == 72 && sizeof(Message) == 48 &&
               sizeof(Paint) == 72 && sizeof(BitmapHeader) == 40, "expected Win64 ABI");

#define IMPORT(dll, type, name) __declspec(dllimport) type name
IMPORT(kernel32, __declspec(noreturn) void, ExitProcess)(unsigned);
IMPORT(kernel32, const Wide *, GetCommandLineW)(void);
IMPORT(kernel32, Handle, GetModuleHandleW)(const Wide *);
IMPORT(kernel32, Word, GetTickCount64)(void);
IMPORT(user32, unsigned short, RegisterClassW)(const WindowClass *);
IMPORT(user32, Handle, CreateWindowExW)(unsigned, const Wide *, const Wide *, unsigned,
    int, int, int, int, Handle, Handle, Handle, void *);
IMPORT(user32, int, AdjustWindowRect)(Rect *, unsigned, int);
IMPORT(user32, int, ShowWindow)(Handle, int);
IMPORT(user32, int, GetMessageW)(Message *, Handle, unsigned, unsigned);
IMPORT(user32, int, TranslateMessage)(const Message *);
IMPORT(user32, Result, DispatchMessageW)(const Message *);
IMPORT(user32, Result, DefWindowProcW)(Handle, unsigned, Word, Result);
IMPORT(user32, Result, CallWindowProcW)(Procedure, Handle, unsigned, Word, Result);
IMPORT(user32, Result, SetWindowLongPtrW)(Handle, int, Result);
IMPORT(user32, Result, SendMessageW)(Handle, unsigned, Word, Result);
IMPORT(user32, void, PostQuitMessage)(int);
IMPORT(user32, int, SystemParametersInfoW)(unsigned, unsigned, void *, unsigned);
IMPORT(user32, void, NotifyWinEvent)(unsigned, Handle, int, int);
IMPORT(user32, Word, SetTimer)(Handle, Word, unsigned, void *);
IMPORT(user32, int, KillTimer)(Handle, Word);
IMPORT(user32, Handle, SetFocus)(Handle);
IMPORT(user32, Handle, GetFocus)(void);
IMPORT(user32, Handle, SetCapture)(Handle);
IMPORT(user32, int, ReleaseCapture)(void);
IMPORT(user32, short, GetKeyState)(int);
IMPORT(user32, Handle, LoadCursorW)(Handle, const Wide *);
IMPORT(user32, Handle, SetCursor)(Handle);
IMPORT(user32, int, GetCursorPos)(Point *);
IMPORT(user32, int, ScreenToClient)(Handle, Point *);
IMPORT(user32, int, InvalidateRect)(Handle, const Rect *, int);
IMPORT(user32, Handle, BeginPaint)(Handle, Paint *);
IMPORT(user32, int, EndPaint)(Handle, const Paint *);
IMPORT(user32, int, FillRect)(Handle, const Rect *, Handle);
IMPORT(user32, int, DrawTextW)(Handle, const Wide *, int, Rect *, unsigned);
IMPORT(gdi32, Handle, CreateSolidBrush)(unsigned);
IMPORT(gdi32, Handle, CreateFontW)(int, int, int, int, int, unsigned, unsigned, unsigned,
    unsigned, unsigned, unsigned, unsigned, unsigned, const Wide *);
IMPORT(gdi32, Handle, SelectObject)(Handle, Handle);
IMPORT(gdi32, int, DeleteObject)(Handle);
IMPORT(gdi32, unsigned, SetTextColor)(Handle, unsigned);
IMPORT(gdi32, unsigned, SetBkColor)(Handle, unsigned);
IMPORT(gdi32, int, SetDIBitsToDevice)(Handle, int, int, unsigned, unsigned, int, int,
    unsigned, unsigned, const void *, const BitmapHeader *, unsigned);

enum {
    WM_DESTROY = 2, WM_SETFOCUS = 7, WM_KILLFOCUS = 8, WM_PAINT = 15,
    WM_ERASEBKGND = 20, WM_SETCURSOR = 32, WM_KEYDOWN = 256, WM_KEYUP = 257,
    WM_CHAR = 258, WM_TIMER = 275, WM_MOUSEMOVE = 512, WM_LBUTTONDOWN = 513,
    WM_LBUTTONUP = 514, WM_LBUTTONDBLCLK = 515, WM_CAPTURECHANGED = 533,
    BM_SETCHECK = 241, BM_CLICK = 245,
    VK_RETURN = 13, VK_CONTROL = 17, VK_MENU = 18, VK_SPACE = 32,
    VK_LWIN = 91, VK_RWIN = 92, GWLP_WNDPROC = -4,
    WS_CAPTION = 0xc00000, WS_SYSMENU = 0x80000, WS_MINIMIZEBOX = 0x20000,
    WS_CLIPCHILDREN = 0x02000000, WS_CHILD = 0x40000000, WS_VISIBLE = 0x10000000,
    WS_TABSTOP = 0x10000, BS_CHECKBOX = 2, SW_SHOW = 5, CW_USEDEFAULT = (-2147483647-1),
    DT_CENTER = 1, DT_VCENTER = 4, DT_SINGLELINE = 32,
    SPI_GETCLIENTAREAANIMATION = 0x1042, EVENT_OBJECT_STATECHANGE = 0x800a,
    OBJID_CLIENT = -4
};
