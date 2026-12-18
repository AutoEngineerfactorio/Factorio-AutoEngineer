import ctypes
import ctypes.wintypes as w

u = ctypes.windll.user32


def describe(h):
    r = w.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    print(
        "hwnd", h,
        "rect", (r.left, r.top, r.right, r.bottom),
        "iconic", bool(u.IsIconic(h)),
        "visible", bool(u.IsWindowVisible(h)),
        "zoomed", bool(u.IsZoomed(h)),
    )


def find(prefix):
    out = []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def cb(h, _):
        b = ctypes.create_unicode_buffer(500)
        u.GetWindowTextW(h, b, 500)
        if b.value.startswith(prefix):
            out.append((h, b.value))
        return True

    u.EnumWindows(cb, 0)
    return out


for h, t in find("Factorio"):
    describe(h)
