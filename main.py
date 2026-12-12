"""LampFlow entry point with single-instance Windows mutex guard."""

import ctypes
import sys

from lampflow.ui import LampFlowApp

ERROR_ALREADY_EXISTS = 183

# use_last_error: ctypes saves GetLastError right after the call (a plain
# windll.kernel32.GetLastError() call can read a value clobbered in between).
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.restype = ctypes.c_void_p
_kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
_kernel32.CloseHandle.argtypes = [ctypes.c_void_p]


def main() -> None:
    # Per-session mutex so each Windows user can run their own LampFlow instance
    mutex = _kernel32.CreateMutexW(None, False, "Local\\LampFlow_SingleInstance_Mutex")
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        if mutex:
            _kernel32.CloseHandle(mutex)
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
