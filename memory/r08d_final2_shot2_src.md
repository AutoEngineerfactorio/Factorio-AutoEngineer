"""Fresh R08-D screenshot capture (read-only).

Captures the live dashboard window and the live Factorio window with
PrintWindow, selecting each window by the owning process id so a stale
Desktop Window Manager ghost cannot be captured instead. The window is
never moved, resized, minimised or closed: the capture is read-only.

Usage:
    python -B r08d_final2_shot2.py <dashboard_pid> <factorio_pid>
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as w
import hashlib
import sys
import time
from pathlib import Path

from PIL import Image

u = ctypes.windll.user32
g = ctypes.windll.gdi32

BASE = Path(r"D:\AI\Factorio-AutoEngineer-Source\.local\scratch")
DASH_PNG = BASE / "r08d_final2_dashboard.png"
GAME_PNG = BASE / "r08d_final2_factorio.png"
OUT_JSON = BASE / "r08d_final2_screenshots.json"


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


def pid_of(handle):
    pid = w.DWORD()
    u.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    return pid.value


def capture(handle, path):
    rect = w.RECT()
    if not u.GetWindowRect(handle, ctypes.byref(rect)):
        return None
    width = rect.right - rect.left
    height = rect.bottom - rect.top
    if width <= 0 or height <= 0:
        return None
    hdc = u.GetWindowDC(handle)
    mem_dc = g.CreateCompatibleDC(hdc)
    bitmap = g.CreateCompatibleBitmap(hdc, width, height)
    g.SelectObject(mem_dc, bitmap)
    # PW_RENDERFULLCONTENT: ask the window to repaint itself into the DC.
    u.PrintWindow(handle, mem_dc, 2)
    info = BI()
    info.bmiHeader.biSize = ctypes.sizeof(BMI)
    info.bmiHeader.biWidth = width
    info.bmiHeader.biHeight = -height
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    info.bmiHeader.biCompression = 0
    buffer = ctypes.create_string_buffer(width * height * 4)
    g.GetDIBits(mem_dc, bitmap, 0, height, buffer, ctypes.byref(info), 0)
    g.DeleteObject(bitmap)
    g.DeleteDC(mem_dc)
    u.ReleaseDC(handle, hdc)
    image = Image.frombuffer("RGB", (width, height), bytes(buffer), "raw", "BGRX", 0, 1)
    image.save(path)
    return image, width, height


def colour_stats(image):
    rgb = image.convert("RGB")
    pixels = rgb.load()
    width, height = rgb.size
    counts = {}
    for y in range(0, height, 2):
        for x in range(0, width, 2):
            key = pixels[x, y]
            counts[key] = counts.get(key, 0) + 1
    black = counts.get((0, 0, 0), 0)
    return {
        "sampled_step": 2,
        "sampled_pixels": sum(counts.values()),
        "pure_black_pixels": black,
        "non_black_pixels": sum(counts.values()) - black,
        "distinct_colours": len(counts),
        "top_colours": [
            {"rgb": list(k), "pixels": v}
            for k, v in sorted(counts.items(), key=lambda kv: -kv[1])[:12]
        ],
    }


def main():
    dash_pid = int(sys.argv[1])
    game_pid = int(sys.argv[2])
    dash = [(h, t) for h, t in find("Factorio AutoEngineer") if pid_of(h) == dash_pid]
    game = [(h, t) for h, t in find("Factorio:") if pid_of(h) == game_pid]
    print("DASH_WINDOWS", dash)
    print("GAME_WINDOWS", game)
    report = {"dashboard_pid": dash_pid, "factorio_pid": game_pid}
    if not dash:
        report["dashboard_error"] = "no dashboard window for pid"
    else:
        handle = dash[0][0]
        image, width, height = capture(handle, DASH_PNG)
        report["dashboard_png"] = str(DASH_PNG)
        report["dashboard_size"] = [width, height]
        report["dashboard_bytes"] = DASH_PNG.stat().st_size
        report["dashboard_sha256"] = hashlib.sha256(DASH_PNG.read_bytes()).hexdigest()
        report["dashboard_pixels"] = colour_stats(image)
        print("DASH", width, height, report["dashboard_sha256"], report["dashboard_pixels"]["non_black_pixels"])
    if not game:
        report["factorio_error"] = "no factorio window for pid"
    else:
        handle = game[0][0]
        image, width, height = capture(handle, GAME_PNG)
        report["factorio_png"] = str(GAME_PNG)
        report["factorio_size"] = [width, height]
        report["factorio_bytes"] = GAME_PNG.stat().st_size
        report["factorio_sha256"] = hashlib.sha256(GAME_PNG.read_bytes()).hexdigest()
        report["factorio_pixels"] = colour_stats(image)
        print("GAME", width, height, report["factorio_sha256"], report["factorio_pixels"]["non_black_pixels"])
    OUT_JSON.write_text(__import__("json").dumps(report, indent=2), encoding="utf-8")
    print("WROTE", OUT_JSON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
