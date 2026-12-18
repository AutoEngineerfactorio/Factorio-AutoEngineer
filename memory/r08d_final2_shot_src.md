import ctypes
import ctypes.wintypes as w
import hashlib
import time

from PIL import Image

u = ctypes.windll.user32
g = ctypes.windll.gdi32
SRCCOPY = 0x00CC0020


class BMI(ctypes.Structure):
    _fields_ = [
        ("biSize", w.DWORD),
        ("biWidth", w.LONG),
        ("biHeight", w.LONG),
        ("biPlanes", w.WORD),
        ("biBitCount", w.WORD),
        ("biCompression", w.DWORD),
        ("biSizeImage", w.DWORD),
        ("biXPelsPerMeter", w.LONG),
        ("biYPelsPerMeter", w.LONG),
        ("biClrUsed", w.DWORD),
        ("biClrImportant", w.DWORD),
    ]


class BI(ctypes.Structure):
    _fields_ = [("bmiHeader", BMI), ("bmiColors", w.DWORD * 3)]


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


def pid_of(h):
    p = w.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(p))
    return p.value


def shot(h, path):
    r = w.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    W = r.right - r.left
    H = r.bottom - r.top
    if W <= 0 or H <= 0:
        return None
    hdc = u.GetWindowDC(h)
    mdc = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, W, H)
    g.SelectObject(mdc, bmp)
    g.BitBlt(mdc, 0, 0, W, H, hdc, 0, 0, SRCCOPY)
    info = BI()
    info.bmiHeader.biSize = ctypes.sizeof(BMI)
    info.bmiHeader.biWidth = W
    info.bmiHeader.biHeight = -H
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    info.bmiHeader.biCompression = 0
    buf = ctypes.create_string_buffer(W * H * 4)
    g.GetDIBits(mdc, bmp, 0, H, buf, ctypes.byref(info), 0)
    g.DeleteObject(bmp)
    g.DeleteDC(mdc)
    u.ReleaseDC(h, hdc)
    im = Image.frombuffer("RGB", (W, H), bytes(buf), "raw", "BGRX", 0, 1)
    im.save(path)
    return im, W, H


def restore(h, x=0, y=0, width=0, height=0):
    u.ShowWindow(h, 9)
    if width and height:
        u.MoveWindow(h, x, y, width, height, True)
    u.SetForegroundWindow(h)


BASE = r"D:\AI\Factorio-AutoEngineer-Source\.local\scratch"
DASH_PID = 5336
GAME_PID = 6820

dash = [(h, t) for h, t in find("Factorio AutoEngineer") if pid_of(h) == DASH_PID]
game = [(h, t) for h, t in find("Factorio:") if pid_of(h) == GAME_PID]
print("DASH", dash)
print("GAME", game)

if not dash or not game:
    raise SystemExit("window not found")

# Put the dashboard on top, unobstructed, then capture from the screen DC.
restore(dash[0][0], 0, 0, 1936, 1119)
time.sleep(2)
u.SetForegroundWindow(dash[0][0])
u.BringWindowToTop(dash[0][0])
time.sleep(2)
r1 = shot(dash[0][0], BASE + r"\r08d_final2_dashboard.png")
print("DASH_SHOT", r1[1], r1[2])

# Then the game window.
restore(game[0][0], 0, 0, 1936, 1119)
time.sleep(2)
u.SetForegroundWindow(game[0][0])
u.BringWindowToTop(game[0][0])
time.sleep(2)
r2 = shot(game[0][0], BASE + r"\r08d_final2_factorio.png")
print("GAME_SHOT", r2[1], r2[2])

for name in ("r08d_final2_dashboard.png", "r08d_final2_factorio.png"):
    data = open(BASE + "\\" + name, "rb").read()
    print(name, len(data), hashlib.sha256(data).hexdigest())
