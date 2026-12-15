# -*- coding: utf-8 -*-
"""Print top-level window state for a PID (visible/iconic/rect/title)."""
import ctypes
import ctypes.wintypes as wt
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
user32 = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)


def title(h):
    b = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(h, b, 256)
    return b.value


def cls(h):
    b = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(h, b, 256)
    return b.value


pid = int(sys.argv[1])
rows = []


def cb(h, l):
    p = wt.DWORD()
    user32.GetWindowThreadProcessId(h, ctypes.byref(p))
    if p.value != pid:
        return True
    r = wt.RECT()
    user32.GetWindowRect(h, ctypes.byref(r))
    rows.append((h, bool(user32.IsWindowVisible(h)), bool(user32.IsIconic(h)),
                 (r.left, r.top, r.right, r.bottom), cls(h), title(h)))
    return True


user32.EnumWindows(EnumProc(cb), 0)
for h, vis, ico, r, c, t in rows:
    print("hwnd=%s vis=%s iconic=%s rect=%s class=%s title=%r" % (h, vis, ico, r, c, t))
