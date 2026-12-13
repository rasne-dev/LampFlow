# AGENTS.md — LampFlow

## Architecture & Stack
- **Language & Runtime:** Python 3.12+ (Windows only, zero third-party runtime dependencies; uses Win32 `ctypes` + `tkinter`).
- **Packaging:** PyInstaller (`--onefile --windowed`) produces standalone `dist\LampFlow.exe`.
- **Hardware Protocol:** Direct USB HID LampArray (`UsagePage 0x0059`, `Usage 0x0001`) via `setupapi.dll` + `hid.dll`.
  - Report ID 1: `LampArrayAttributesReport` (lamp count, min update interval)
  - Report ID 4: `LampMultiUpdateReport` (batches of 8 per-LED RGBI updates)
  - Report ID 5: `LampRangeUpdateReport` (single-packet uniform color fill)
  - Report ID 6: `LampArrayControlReport` (autonomous mode toggle)

## Module Layout
- `main.py` — Entry point with per-session Windows mutex (`Local\LampFlow_SingleInstance_Mutex`).
- `LampFlow.pyw` — Consoleless launcher for running from source.
- `lampflow/__init__.py` — Single source of truth for `__version__`.
- `lampflow/hid_lamparray.py` — HID LampArray device discovery & feature report I/O; a failed report is retried once (unless the error means the device is gone) before the handle is dropped.
- `lampflow/effects.py` — Uniform & per-LED effect renderers + Win32 GDI Ambilight sampler.
- `lampflow/color_picker.py` — Dark-mode 2D HSV + Hue + RGB + HEX custom color picker dialog.
- `lampflow/i18n.py` — Bilingual TR/EN localization strings and Windows locale detection.
- `lampflow/power_monitor.py` — Hidden Win32 window listening to `GUID_CONSOLE_DISPLAY_STATE`, `PBT_APMSUSPEND`/`RESUME`, and `WM_WTSSESSION_CHANGE` (lock/unlock + fast user switching).
- `lampflow/engine.py` — Background render loop, device reconnect, power rule resolution. Device keys are `VID:PID:product:uid` (uid = unique serial or device-path hash); legacy `VID:PID:product` keys are migrated on rescan. Control is re-claimed from autonomous mode every 1 s in all modes (Windows Dynamic Lighting / firmware can take it back), and effect changes crossfade over `FADE_S`; power overrides stay instant.
- `lampflow/config.py` — `%APPDATA%\LampFlow\config.json` persistence (type-validated on load, atomic write + `config.json.bak` fallback, color `profiles`), `error.log` for swallowed exceptions, optional `debug.log` diagnostics (`debug_log` setting, `log_debug()`; 512 KB then rotated to `debug.old.log`), `is_dynamic_lighting_on()` (reads `HKCU\Software\Microsoft\Lighting\AmbientLightingEnabled`; drives the UI warning), & `HKCU\...\Run` autostart (supports both source and frozen `.exe`).
- `lampflow/tray.py` — Win32 `Shell_NotifyIconW` tray icon & context menu.
- `lampflow/ui.py` — Dark-mode `tkinter` UI with native Windows 11 dark titlebar (`dwmapi`).
- `release.bat` — Persistent release build script (supports `--dry-run`, version sync, PyInstaller build, artifact check).

## Conventions
- Keep runtime dependencies at zero (stdlib + Win32 ctypes only).
- Modules that set ctypes `argtypes` on Win32 functions shared with other modules (e.g. `RegisterClassExW`) use a private `ctypes.WinDLL(...)` instance, never the shared `ctypes.windll.*` object.
- `dist/` and `build/` remain gitignored; release binaries (`LampFlow.exe`) are distributed via GitHub Releases, not committed into Git history.
- Version string lives only in `lampflow/__init__.py` (`__version__ = "X.Y.Z"`).

## Validation Commands
- Syntax check: `python -m compileall -q .`
- Dry-run release build: `release.bat --dry-run`
- Full EXE build: `release.bat`
