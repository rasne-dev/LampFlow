import json
import os
import sys
import winreg
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import List

from .i18n import detect_default_lang

APP_NAME = "LampFlow"
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
CONFIG_FILE = CONFIG_DIR / "config.json"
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


def load_config() -> AppConfig:
    try:
        if CONFIG_FILE.exists():
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            cfg = AppConfig()
            for k, v in data.items():
                if hasattr(cfg, k):
                    setattr(cfg, k, v)
            return cfg
    except Exception:
        pass
    return AppConfig()


def save_config(cfg: AppConfig) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")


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
