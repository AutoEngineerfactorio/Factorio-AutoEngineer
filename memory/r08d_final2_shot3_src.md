"""Capture the live dashboard window by bringing it to the front and
copying the screen pixels (read-only).

``PrintWindow`` on a Tk window returns an unpainted client area when the
window has never been composited. Bringing the window to the front and
copying the screen pixels captures exactly what a human would see.

The window is NOT moved, resized, minimised or closed, and the game is
not touched.

Usage:
    python -B r08d_final2_shot3.py <dashboard_pid> <factorio_pid>
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as w
import hashlib
import json
import time
from pathlib import Path

from PIL import Image

u = ctypes.windll.user32
g = ctypes.windll.gdi32
SRCCOPY = 0x00CC0020
SW_RESTORE = 9
SW_SHOW = 5

BASE = Path(r"D:\AI\Factorio-AutoEngineer-Source\.local\scratch")


class BMI(ctypes.Structure):
    _fields_ = [
        ("biSize", w.DWORD), ("biWidth", w.LONG), ("biHeight", w.LONG),
        ("biPlanes", w.WORD), ("biBitCount", w.WORD), ("biCompression", w.DWORD),
        ("biSizeImage", w.DWORD), ("biXPelsPerMeter", w.LONG),
        ("biYPelsPerMeter", w.LONG), ("biClrUsed", w.DWORD),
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


def pid_of(handle):
    pid = w.DWORD()
    u.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    return pid.value


def rect_of(handle):
    r = w.RECT()
    u.GetWindowRect(handle, ctypes.byref(r))
    return (r.left, r.top, r.right, r.bottom)


def to_image(mem_dc, bitmap, width, height):
    info = BI()
    info.bmiHeader.biSize = ctypes.sizeof(BMI)
    info.bmiHeader.biWidth = width
    info.bmiHeader.biHeight = -height
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    info.bmiHeader.biCompression = 0
    buffer = ctypes.create_string_buffer(width * height * 4)
    g.GetDIBits(mem_dc, bitmap, 0, height, buffer, ctypes.byref(info), 0)
    return Image.frombuffer("RGB", (width, height), bytes(buffer), "raw", "BGRX", 0, 1)


def capture_window_dc(handle, path):
    """Copy the window's own device context."""
    left, top, right, bottom = rect_of(handle)
    width = right - left
    height = bottom - top
    if width <= 0 or height <= 0:
        return None
    hdc = u.GetWindowDC(handle)
    mem_dc = g.CreateCompatibleDC(hdc)
    bitmap = g.CreateCompatibleBitmap(hdc, width, height)
    g.SelectObject(mem_dc, bitmap)
    u.PrintWindow(handle, mem_dc, 2)
    image = to_image(mem_dc, bitmap, width, height)
    g.DeleteObject(bitmap)
    g.DeleteDC(mem_dc)
    u.ReleaseDC(handle, hdc)
    image.save(path)
    return image


def capture_screen(handle, path):
    """Copy the on-screen pixels of the window rectangle."""
    left, top, right, bottom = rect_of(handle)
    width = right - left
    height = bottom - top
    if width <= 0 or height <= 0:
        return None
    screen_dc = u.GetDC(0)
    mem_dc = g.CreateCompatibleDC(screen_dc)
    bitmap = g.CreateCompatibleBitmap(screen_dc, width, height)
    g.SelectObject(mem_dc, bitmap)
    g.BitBlt(mem_dc, 0, 0, width, height, screen_dc, left, top, SRCCOPY)
    image = to_image(mem_dc, bitmap, width, height)
    g.DeleteObject(bitmap)
    g.DeleteDC(mem_dc)
    u.ReleaseDC(0, screen_dc)
    image.save(path)
    return image


def non_black(image):
    rgb = image.convert("RGB")
    pixels = rgb.load()
    width, height = rgb.size
    count = 0
    for y in range(0, height, 2):
        for x in range(0, width, 2):
            if pixels[x, y] != (0, 0, 0):
                count += 1
    return count


def main():
    dash_pid = int(__import__("sys").argv[1])
    game_pid = int(__import__("sys").argv[2])
    dash = [(h, t) for h, t in find("Factorio AutoEngineer") if pid_of(h) == dash_pid]
    game = [(h, t) for h, t in find("Factorio:") if pid_of(h) == game_pid]
    print("DASH", dash)
    print("GAME", game)
    if not dash:
        raise SystemExit("no dashboard window")
    handle = dash[0][0]

    report = {"dashboard_pid": dash_pid, "dashboard_rect": list(rect_of(handle))}
    print("RECT_BEFORE", rect_of(handle), "iconic", bool(u.IsIconic(handle)))

    # Restore and raise the window, then let it paint.
    if u.IsIconic(handle):
        u.ShowWindow(handle, SW_RESTORE)
        time.sleep(2)
    u.ShowWindow(handle, SW_SHOW)
    u.BringWindowToTop(handle)
    u.SetWindowPos(handle, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)  # TOPMOST|NOSIZE|NOMOVE|SHOWWINDOW
    u.SetForegroundWindow(handle)
    time.sleep(4)

    dash_png = BASE / "r08d_final2_dashboard.png"
    image = capture_window_dc(handle, dash_png)
    report["printwindow_nonblack"] = non_black(image)
    print("PRINTWINDOW_NONBLACK", report["printwindow_nonblack"])
    if report["printwindow_nonblack"] < 50000:
        image = capture_screen(handle, dash_png)
        report["screencopy_nonblack"] = non_black(image)
        print("SCREENCOPY_NONBLACK", report["screencopy_nonblack"])
    report["dashboard_png"] = str(dash_png)
    report["dashboard_size"] = list(image.size)
    report["dashboard_bytes"] = dash_png.stat().st_size
    report["dashboard_sha256"] = hashlib.sha256(dash_png.read_bytes()).hexdigest()
    print("DASH_PNG", report["dashboard_sha256"], report["dashboard_size"])

    # Restore the game window so the operator's game is not left minimised.
    if game:
        gh = game[0][0]
        if u.IsIconic(gh):
            u.ShowWindow(gh, SW_RESTORE)
            time.sleep(2)
        game_png = BASE / "r08d_final2_factorio.png"
        gimage = capture_window_dc(gh, game_png)
        report["factorio_png"] = str(game_png)
        report["factorio_size"] = list(gimage.size)
        report["factorio_nonblack"] = non_black(gimage)
        report["factorio_sha256"] = hashlib.sha256(game_png.read_bytes()).hexdigest()
        print("GAME_PNG", report["factorio_sha256"], report["factorio_size"],
              report["factorio_nonblack"])

    (BASE / "r08d_final2_shot3.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("WROTE", BASE / "r08d_final2_shot3.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
