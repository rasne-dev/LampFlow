"""LampFlow entry point with single-instance Windows mutex guard."""

import ctypes
import sys

from lampflow.ui import LampFlowApp

ERROR_ALREADY_EXISTS = 183


def main() -> None:
    # Per-session mutex so each Windows user can run their own LampFlow instance
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\LampFlow_SingleInstance_Mutex")
    if ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        return

    start_minimized = "--minimized" in sys.argv
    try:
        app = LampFlowApp(start_minimized=start_minimized)
        app.run()
    finally:
        if mutex:
            ctypes.windll.kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()
