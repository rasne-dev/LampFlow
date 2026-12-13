import json
import os
import sys
import time
import traceback
import winreg
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, List

from .i18n import detect_default_lang

APP_NAME = "LampFlow"
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
CONFIG_FILE = CONFIG_DIR / "config.json"
ERROR_LOG_FILE = CONFIG_DIR / "error.log"
BACKUP_FILE = CONFIG_DIR / "config.json.bak"
TEMP_FILE = CONFIG_DIR / "config.json.tmp"
DEBUG_LOG_FILE = CONFIG_DIR / "debug.log"
DEBUG_LOG_MAX = 512 * 1024
LIGHTING_REG_PATH = r"Software\Microsoft\Lighting"

# Lighting settings stored in a user color profile
PROFILE_FIELDS = ("effect", "primary_color", "secondary_color", "brightness", "speed")
PROFILE_NAME_MAX = 32
RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


@dataclass
class AppConfig:
    master_on: bool = True
    effect: str = "rainbow_wave"
    primary_color: str = "#00C8FF"
    secondary_color: str = "#9B30FF"
    brightness: int = 80
    speed: int = 45
    fps: int = 50

    # Power / Display rules
    on_display_off: str = "off"        # "off" | "dim" | "color" | "keep"
    on_display_off_dim: int = 10
    on_display_off_color: str = "#1A0033"
    on_sleep: str = "off"              # "off" | "keep"
    on_lock: str = "keep"              # "keep" | "off" | "dim"

    # App behavior
    language: str = field(default_factory=detect_default_lang)  # "tr" | "en"
    minimize_to_tray: bool = True
    start_minimized: bool = False
    autostart: bool = False
    debug_log: bool = False  # diagnostic log of power events / device I/O (debug.log)

    # Per-device selection (keys of disabled LampArray devices)
    disabled_devices: List[str] = field(default_factory=list)

    # Saved color profiles: name -> {field: value} for PROFILE_FIELDS
    profiles: Dict[str, Dict[str, Any]] = field(default_factory=dict)


def _same_type(default, value) -> bool:
    """True if a loaded JSON value matches the type of the field's default value."""
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, int):
        return isinstance(value, int) and not isinstance(value, bool)
    if isinstance(default, list):
        return isinstance(value, list) and all(isinstance(x, str) for x in value)
    if isinstance(default, dict):
        return isinstance(value, dict)
    return isinstance(value, type(default))


def sanitize_profile(data: Any) -> Dict[str, Any]:
    """Keep only known profile fields with the right types; {} if nothing usable."""
    if not isinstance(data, dict):
        return {}
    defaults = AppConfig()
    out: Dict[str, Any] = {}
    for k in PROFILE_FIELDS:
        if k in data and _same_type(getattr(defaults, k), data[k]):
            out[k] = data[k]
    if "brightness" in out:
        out["brightness"] = max(5, min(100, out["brightness"]))
    if "speed" in out:
        out["speed"] = max(1, min(100, out["speed"]))
    return out


def _read_config_file(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: top-level JSON is not an object")
    return data


def load_config() -> AppConfig:
    cfg = AppConfig()
    data: Dict[str, Any] = {}
    # Fall back to the backup if the main file is missing or damaged (e.g. the PC
    # lost power while it was being written), so the last settings are not lost.
    for path in (CONFIG_FILE, BACKUP_FILE):
        try:
            if path.exists():
                data = _read_config_file(path)
                break
        except Exception:
            log_error(f"load_config ({path.name})")
    for k, v in data.items():
        # Ignore unknown keys and values of the wrong type (hand-edited or
        # corrupted file) so they cannot crash the render loop later.
        if hasattr(cfg, k) and _same_type(getattr(cfg, k), v):
            setattr(cfg, k, v)
    cfg.profiles = {
        str(name)[:PROFILE_NAME_MAX]: prof
        for name, prof in ((n, sanitize_profile(p)) for n, p in cfg.profiles.items())
        if prof and str(name).strip()
    }
    cfg.brightness = max(5, min(100, cfg.brightness))
    cfg.speed = max(1, min(100, cfg.speed))
    cfg.on_display_off_dim = max(1, min(100, cfg.on_display_off_dim))
    return cfg


def save_config(cfg: AppConfig) -> bool:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        # Atomic write: a crash or power loss mid-write can no longer leave a
        # truncated config.json behind. The previous good file is kept as .bak.
        TEMP_FILE.write_text(json.dumps(asdict(cfg), indent=2, ensure_ascii=False), encoding="utf-8")
        if CONFIG_FILE.exists():
            os.replace(CONFIG_FILE, BACKUP_FILE)
        os.replace(TEMP_FILE, CONFIG_FILE)
        return True
    except OSError:
        log_error("save_config")
        return False


def log_error(context: str) -> None:
    """Append the current exception's traceback to %APPDATA%\\LampFlow\\error.log (best effort)."""
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        if ERROR_LOG_FILE.exists() and ERROR_LOG_FILE.stat().st_size > 256 * 1024:
            ERROR_LOG_FILE.unlink()
        with ERROR_LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {context}\n{traceback.format_exc()}\n")
    except Exception:
        pass


_debug_enabled = False


def set_debug_logging(enabled: bool) -> None:
    global _debug_enabled
    _debug_enabled = bool(enabled)
    if enabled:
        log_debug("diagnostic log enabled")


def log_debug(message: str) -> None:
    """Append one line to %APPDATA%\\LampFlow\\debug.log when diagnostics are on (best effort)."""
    if not _debug_enabled:
        return
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        if DEBUG_LOG_FILE.exists() and DEBUG_LOG_FILE.stat().st_size > DEBUG_LOG_MAX:
            # Keep one previous file so the moments before a problem are not lost
            os.replace(DEBUG_LOG_FILE, DEBUG_LOG_FILE.with_suffix(".old.log"))
        stamp = time.strftime("%Y-%m-%d %H:%M:%S") + f".{int(time.time() * 1000) % 1000:03d}"
        with DEBUG_LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {message}\n")
    except Exception:
        pass


def is_dynamic_lighting_on() -> bool:
    """True if Windows 'Use Dynamic Lighting on my devices' is on (HKCU Lighting\\AmbientLightingEnabled).

    Windows then drives the same LampArray devices and can take them back from LampFlow.
    """
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, LIGHTING_REG_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, "AmbientLightingEnabled")
            return bool(val)
    except Exception:
        return False


def get_launch_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimized'
    root_dir = Path(__file__).resolve().parent.parent
    pyw_script = root_dir / "LampFlow.pyw"
    python_exe = Path(sys.executable)
    pythonw = python_exe.with_name("pythonw.exe")
    exe = pythonw if pythonw.exists() else python_exe
    return f'"{exe}" "{pyw_script}" --minimized'


def is_autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, APP_NAME)
            return bool(val)
    except FileNotFoundError:
        return False
    except Exception:
        return False


def set_autostart(enabled: bool) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, get_launch_command())
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False
