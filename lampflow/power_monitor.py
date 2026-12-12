"""Windows display power, sleep/resume, and session lock monitor via Win32 APIs."""

import ctypes
from ctypes import wintypes
import threading
from typing import Callable, Optional

# Private DLL instances: argtypes are stored per function object, and the shared
# ctypes.windll.user32 is also configured by another module with its own WNDCLASSEXW
# type, which made RegisterClassExW fail here with ArgumentError.
user32 = ctypes.WinDLL("user32")
kernel32 = ctypes.WinDLL("kernel32")
wtsapi32 = ctypes.windll.wtsapi32

WM_DESTROY = 0x0002
WM_POWERBROADCAST = 0x0218
WM_WTSSESSION_CHANGE = 0x02B1

PBT_APMSUSPEND = 0x0004
PBT_APMRESUMESUSPEND = 0x0007
PBT_APMRESUMEAUTOMATIC = 0x0012
PBT_POWERSETTINGCHANGE = 0x8013

WTS_CONSOLE_CONNECT = 0x1
WTS_CONSOLE_DISCONNECT = 0x2
WTS_SESSION_LOCK = 0x7
WTS_SESSION_UNLOCK = 0x8
NOTIFY_FOR_THIS_SESSION = 0

DEVICE_NOTIFY_WINDOW_HANDLE = 0

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


# GUID_CONSOLE_DISPLAY_STATE = {6FE69556-704A-47A0-8F24-C28D936FDA47}
GUID_CONSOLE_DISPLAY_STATE = GUID(
    0x6FE69556,
    0x704A,
    0x47A0,
    (ctypes.c_ubyte * 8)(0x8F, 0x24, 0xC2, 0x8D, 0x93, 0x6F, 0xDA, 0x47),
)


class POWERBROADCAST_SETTING(ctypes.Structure):
    _fields_ = [
        ("PowerSetting", GUID),
        ("DataLength", wintypes.DWORD),
        ("Data", ctypes.c_ubyte * 4),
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


user32.DefWindowProcW.restype = LRESULT
user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
user32.CreateWindowExW.restype = wintypes.HWND
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
user32.RegisterPowerSettingNotification.restype = ctypes.c_void_p
user32.RegisterPowerSettingNotification.argtypes = [wintypes.HWND, ctypes.POINTER(GUID), wintypes.DWORD]
user32.UnregisterPowerSettingNotification.argtypes = [ctypes.c_void_p]
user32.RegisterSuspendResumeNotification.restype = ctypes.c_void_p
user32.RegisterSuspendResumeNotification.argtypes = [wintypes.HANDLE, wintypes.DWORD]
user32.UnregisterSuspendResumeNotification.argtypes = [ctypes.c_void_p]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
wtsapi32.WTSRegisterSessionNotification.argtypes = [wintypes.HWND, wintypes.DWORD]
wtsapi32.WTSUnRegisterSessionNotification.argtypes = [wintypes.HWND]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]


def _guid_eq(a: GUID, b: GUID) -> bool:
    return (
        a.Data1 == b.Data1
        and a.Data2 == b.Data2
        and a.Data3 == b.Data3
        and bytes(a.Data4) == bytes(b.Data4)
    )


class PowerMonitor:
    """Listens to Windows display power, system sleep/resume, and lock/unlock events."""

    def __init__(self, on_event: Callable[[str], None]):
        self._on_event = on_event
        self._thread: Optional[threading.Thread] = None
        self._hwnd: Optional[int] = None
        self._power_handle: Optional[int] = None
        self._suspend_handle: Optional[int] = None
        self._wndproc_ref: Optional[WNDPROC] = None
        self._running = False

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, name="LampFlow-PowerMonitor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_DESTROY, 0, 0)

    def _handle_wndproc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if msg == WM_POWERBROADCAST:
            if wparam == PBT_POWERSETTINGCHANGE and lparam:
                setting = ctypes.cast(lparam, ctypes.POINTER(POWERBROADCAST_SETTING)).contents
                if _guid_eq(setting.PowerSetting, GUID_CONSOLE_DISPLAY_STATE):
                    state = setting.Data[0]
                    if state == 0:
                        self._emit("display_off")
                    elif state == 1:
                        self._emit("display_on")
                    elif state == 2:
                        self._emit("display_dim")
                return 1
            elif wparam == PBT_APMSUSPEND:
                self._emit("sleep")
                return 1
            elif wparam in (PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND):
                self._emit("resume")
                return 1
        elif msg == WM_WTSSESSION_CHANGE:
            if wparam == WTS_CONSOLE_DISCONNECT:
                self._emit("session_disconnect")
            elif wparam == WTS_CONSOLE_CONNECT:
                self._emit("session_connect")
            elif wparam == WTS_SESSION_LOCK:
                self._emit("lock")
            elif wparam == WTS_SESSION_UNLOCK:
                self._emit("unlock")
            return 0
        elif msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _emit(self, event: str) -> None:
        try:
            self._on_event(event)
        except Exception:
            pass

    def _run(self) -> None:
        hinst = kernel32.GetModuleHandleW(None)
        class_name = f"LampFlowPowerMonitor_{id(self)}"
        self._wndproc_ref = WNDPROC(self._handle_wndproc)

        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = hinst
        wc.lpszClassName = class_name
        user32.RegisterClassExW(ctypes.byref(wc))

        # A hidden top-level window (never shown) is used instead of a message-only
        # (HWND_MESSAGE) window: message-only windows do not receive broadcast
        # messages such as WM_POWERBROADCAST / PBT_APMSUSPEND.
        hwnd = user32.CreateWindowExW(
            0, class_name, "LampFlowPowerMonitor", 0,
            0, 0, 0, 0,
            None, None, hinst, None,
        )
        if not hwnd:
            return
        self._hwnd = hwnd

        self._power_handle = user32.RegisterPowerSettingNotification(
            hwnd, ctypes.byref(GUID_CONSOLE_DISPLAY_STATE), DEVICE_NOTIFY_WINDOW_HANDLE
        )
        try:
            # Explicit suspend/resume registration (Windows 8+), delivered directly to this window.
            self._suspend_handle = user32.RegisterSuspendResumeNotification(hwnd, DEVICE_NOTIFY_WINDOW_HANDLE)
        except Exception:
            self._suspend_handle = None
        wtsapi32.WTSRegisterSessionNotification(hwnd, NOTIFY_FOR_THIS_SESSION)

        msg = wintypes.MSG()
        while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self._power_handle:
            user32.UnregisterPowerSettingNotification(self._power_handle)
            self._power_handle = None
        if self._suspend_handle:
            user32.UnregisterSuspendResumeNotification(self._suspend_handle)
            self._suspend_handle = None
        wtsapi32.WTSUnRegisterSessionNotification(hwnd)
        user32.DestroyWindow(hwnd)
        self._hwnd = None
