import json
import os
import sys
import time
import traceback
import winreg
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import List

from .i18n import detect_default_lang

APP_NAME = "LampFlow"
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
CONFIG_FILE = CONFIG_DIR / "config.json"
ERROR_LOG_FILE = CONFIG_DIR / "error.log"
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

    # Per-device selection (keys of disabled LampArray devices)
    disabled_devices: List[str] = field(default_factory=list)


def _same_type(default, value) -> bool:
    """True if a loaded JSON value matches the type of the field's default value."""
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, int):
        return isinstance(value, int) and not isinstance(value, bool)
    if isinstance(default, list):
        return isinstance(value, list) and all(isinstance(x, str) for x in value)
    return isinstance(value, type(default))


def load_config() -> AppConfig:
    cfg = AppConfig()
    try:
        if CONFIG_FILE.exists():
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for k, v in data.items():
                    # Ignore unknown keys and values of the wrong type (hand-edited or
                    # corrupted file) so they cannot crash the render loop later.
                    if hasattr(cfg, k) and _same_type(getattr(cfg, k), v):
                        setattr(cfg, k, v)
    except Exception:
        log_error("load_config")
    cfg.brightness = max(5, min(100, cfg.brightness))
    cfg.speed = max(1, min(100, cfg.speed))
    cfg.on_display_off_dim = max(1, min(100, cfg.on_display_off_dim))
    return cfg


def save_config(cfg: AppConfig) -> bool:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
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
