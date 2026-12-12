"""Zero-dependency Windows System Tray icon and context menu via Win32 ctypes."""

import ctypes
from ctypes import wintypes
import threading
import time
from typing import Callable, Optional

from .i18n import tr

# Private DLL instances: argtypes are stored per function object, and the shared
# ctypes.windll.user32 is also configured by another module with its own WNDCLASSEXW
# type, which made RegisterClassExW fail here with ArgumentError.
user32 = ctypes.WinDLL("user32")
shell32 = ctypes.windll.shell32
kernel32 = ctypes.WinDLL("kernel32")
gdi32 = ctypes.windll.gdi32

WM_DESTROY = 0x0002
WM_COMMAND = 0x0111
WM_USER = 0x0400
WM_TRAYICON = WM_USER + 20
# Broadcast by a second LampFlow launch (see main.py) to bring this instance's window up
SHOW_WINDOW_MESSAGE_NAME = "LampFlow_ShowExistingWindow"
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004

MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
TPM_RIGHTBUTTON = 0x0002
TPM_BOTTOMALIGN = 0x0020

ID_OPEN = 1001
ID_TOGGLE = 1002
ID_EXIT = 1003

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", wintypes.HICON),
    ]


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HICON),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", wintypes.HICON),
    ]


class ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wintypes.BOOL),
        ("xHotspot", wintypes.DWORD),
        ("yHotspot", wintypes.DWORD),
        ("hbmMask", wintypes.HBITMAP),
        ("hbmColor", wintypes.HBITMAP),
    ]


user32.DefWindowProcW.restype = LRESULT
user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
user32.CreateWindowExW.restype = wintypes.HWND
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.TrackPopupMenu.argtypes = [
    wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, ctypes.c_void_p
]
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.CreateIconIndirect.restype = wintypes.HICON
user32.CreateIconIndirect.argtypes = [ctypes.POINTER(ICONINFO)]
user32.DestroyIcon.argtypes = [wintypes.HICON]
shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
user32.RegisterWindowMessageW.restype = wintypes.UINT
user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
gdi32.CreateBitmap.restype = wintypes.HBITMAP
gdi32.CreateBitmap.argtypes = [ctypes.c_int, ctypes.c_int, wintypes.UINT, wintypes.UINT, ctypes.c_void_p]
gdi32.DeleteObject.argtypes = [ctypes.c_void_p]


def _create_rgb_icon() -> int:
    """Create a crisp 16x16 glowing cyan/violet ring HICON in memory."""
    w, h = 16, 16
    pixels = bytearray(w * h * 4)
    cx, cy = 7.5, 7.5
    for y in range(h):
        for x in range(w):
            dx, dy = x - cx, y - cy
            dist = (dx * dx + dy * dy) ** 0.5
            idx = (y * w + x) * 4
            if 3.2 <= dist <= 7.2:
                t = x / (w - 1)
                r = int(0 + 165 * t)
                g = int(215 - 150 * t)
                b = 255
                a = 255
            elif dist < 3.2:
                r, g, b, a = 18, 22, 32, 255
            else:
                r, g, b, a = 0, 0, 0, 0
            # BGRA
            pixels[idx] = b
            pixels[idx + 1] = g
            pixels[idx + 2] = r
            pixels[idx + 3] = a

    color_buf = (ctypes.c_ubyte * len(pixels))(*pixels)
    mask_buf = (ctypes.c_ubyte * (w * h // 8))()
    hbm_color = gdi32.CreateBitmap(w, h, 1, 32, color_buf)
    hbm_mask = gdi32.CreateBitmap(w, h, 1, 1, mask_buf)

    ii = ICONINFO()
    ii.fIcon = True
    ii.hbmColor = hbm_color
    ii.hbmMask = hbm_mask
    hicon = user32.CreateIconIndirect(ctypes.byref(ii))
    gdi32.DeleteObject(hbm_color)
    gdi32.DeleteObject(hbm_mask)
    return hicon


class TrayIcon:
    def __init__(
        self,
        on_open: Callable[[], None],
        on_toggle: Callable[[], None],
        on_exit: Callable[[], None],
        is_on_fn: Callable[[], bool],
        lang_fn: Callable[[], str] = lambda: "tr",
    ):
        self._on_open = on_open
        self._on_toggle = on_toggle
        self._on_exit = on_exit
        self._is_on_fn = is_on_fn
        self._lang_fn = lang_fn
        self._hwnd: Optional[int] = None
        self._hicon: Optional[int] = None
        self._nid: Optional[NOTIFYICONDATAW] = None
        # Explorer broadcasts this when the taskbar is (re)created, e.g. after explorer.exe restarts.
        self._taskbar_created_msg = user32.RegisterWindowMessageW("TaskbarCreated")
        self._show_window_msg = user32.RegisterWindowMessageW(SHOW_WINDOW_MESSAGE_NAME)
        self._wndproc_ref: Optional[WNDPROC] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, name="LampFlow-Tray", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_DESTROY, 0, 0)

    def _show_menu(self, hwnd: int) -> None:
        lang = self._lang_fn()
        menu = user32.CreatePopupMenu()
        toggle_label = tr(lang, "tray_turn_off") if self._is_on_fn() else tr(lang, "tray_turn_on")
        user32.AppendMenuW(menu, MF_STRING, ID_OPEN, tr(lang, "tray_open"))
        user32.AppendMenuW(menu, MF_STRING, ID_TOGGLE, toggle_label)
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, ID_EXIT, tr(lang, "tray_exit"))

        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(hwnd)
        user32.TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_BOTTOMALIGN, pt.x, pt.y, 0, hwnd, None)
        user32.DestroyMenu(menu)

    def refresh_tooltip(self) -> None:
        """Update the tray tooltip after a language change."""
        nid = self._nid
        if nid is None:
            return
        nid.szTip = tr(self._lang_fn(), "window_title")
        nid.uFlags = NIF_TIP
        shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP

    def _add_icon(self, attempts: int = 1) -> bool:
        """Add the tray icon, retrying while the taskbar is not ready yet (early autostart)."""
        for i in range(attempts):
            if self._nid is not None and shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(self._nid)):
                return True
            if i + 1 < attempts:
                time.sleep(1.0)
        return False

    def _wndproc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if self._taskbar_created_msg and msg == self._taskbar_created_msg:
            self._add_icon()
            return 0
        if self._show_window_msg and msg == self._show_window_msg:
            self._on_open()
            return 0
        if msg == WM_TRAYICON:
            if lparam in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                self._on_open()
            elif lparam == WM_RBUTTONUP:
                self._show_menu(hwnd)
            return 0
        elif msg == WM_COMMAND:
            cmd = wparam & 0xFFFF
            if cmd == ID_OPEN:
                self._on_open()
            elif cmd == ID_TOGGLE:
                self._on_toggle()
            elif cmd == ID_EXIT:
                self._on_exit()
            return 0
        elif msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _run(self) -> None:
        hinst = kernel32.GetModuleHandleW(None)
        class_name = f"LampFlowTray_{id(self)}"
        self._wndproc_ref = WNDPROC(self._wndproc)

        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = hinst
        wc.lpszClassName = class_name
        user32.RegisterClassExW(ctypes.byref(wc))

        hwnd = user32.CreateWindowExW(
            0, class_name, "LampFlowTray", 0,
            0, 0, 0, 0, None, None, hinst, None
        )
        if not hwnd:
            return
        self._hwnd = hwnd
        self._hicon = _create_rgb_icon()

        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = self._hicon
        nid.szTip = tr(self._lang_fn(), "window_title")
        self._nid = nid
        self._add_icon(attempts=15)

        msg = wintypes.MSG()
        while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
        if self._hicon:
            user32.DestroyIcon(self._hicon)
            self._hicon = None
        user32.DestroyWindow(hwnd)
        self._hwnd = None
