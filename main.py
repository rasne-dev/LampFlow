"""LampFlow entry point with single-instance Windows mutex guard."""

import ctypes
import sys

from lampflow.tray import SHOW_WINDOW_MESSAGE_NAME
from lampflow.ui import LampFlowApp

ERROR_ALREADY_EXISTS = 183

# use_last_error: ctypes saves GetLastError right after the call (a plain
# windll.kernel32.GetLastError() call can read a value clobbered in between).
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.restype = ctypes.c_void_p
_kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
_kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

_user32 = ctypes.WinDLL("user32")
_user32.RegisterWindowMessageW.restype = ctypes.c_uint
_user32.RegisterWindowMessageW.argtypes = [ctypes.c_wchar_p]
_user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
_user32.AllowSetForegroundWindow.argtypes = [ctypes.c_uint32]
HWND_BROADCAST = 0xFFFF
ASFW_ANY = 0xFFFFFFFF


def _show_running_instance() -> None:
    """Ask the LampFlow already running in this Windows session to show its window."""
    msg = _user32.RegisterWindowMessageW(SHOW_WINDOW_MESSAGE_NAME)
    if msg:
        # Let the running instance take the foreground (Windows blocks focus stealing otherwise)
        _user32.AllowSetForegroundWindow(ASFW_ANY)
        _user32.PostMessageW(HWND_BROADCAST, msg, 0, 0)


def main() -> None:
    # Per-session mutex so each Windows user can run their own LampFlow instance
    mutex = _kernel32.CreateMutexW(None, False, "Local\\LampFlow_SingleInstance_Mutex")
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        if mutex:
            _kernel32.CloseHandle(mutex)
        if "--minimized" not in sys.argv:  # autostart launches stay silent
            _show_running_instance()
        return

    start_minimized = "--minimized" in sys.argv
    try:
        app = LampFlowApp(start_minimized=start_minimized)
        app.run()
    finally:
        if mutex:
            _kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()
