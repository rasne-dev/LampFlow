"""Core LampFlow controller engine linking HID devices, effects, and power events."""

import ctypes
import threading
import time
from typing import Callable, List, Optional, Tuple

_winmm = ctypes.windll.winmm

from .config import (
    PROFILE_FIELDS, PROFILE_NAME_MAX, AppConfig, load_config, log_debug, log_error, sanitize_profile,
    save_config, set_debug_logging,
)
from .effects import EffectRenderer, RGB, hex_to_rgb, lerp_rgb, perceptual_scale, scale_rgb
from .hid_lamparray import HidLampArrayDevice, LampArrayInfo, discover_lamparray_devices
from .i18n import tr
from .power_monitor import PowerMonitor


UNIFORM_KEEPALIVE_S = 1.0
# Config changes worth a line in the diagnostic log (sliders are left out: too chatty)
LOGGED_CONFIG_KEYS = ("effect", "master_on", "on_display_off", "on_sleep", "on_lock", "debug_log")
# How often control is re-claimed from Windows Dynamic Lighting / device firmware
RECLAIM_INTERVAL_S = 1.0
# Crossfade length when the effect changes or lighting comes back on
FADE_S = 0.4


def legacy_device_key(info: LampArrayInfo) -> str:
    """Key format used up to v1.0.3: identical models shared one key."""
    return f"{info.vendor_id:04X}:{info.product_id:04X}:{info.product}"


def device_key(info: LampArrayInfo) -> str:
    return f"{legacy_device_key(info)}:{info.uid}" if info.uid else legacy_device_key(info)


class LampFlowEngine:
    def __init__(self, on_status: Optional[Callable[[str], None]] = None,
                 on_preview: Optional[Callable[[List[RGB]], None]] = None):
        self.config: AppConfig = load_config()
        set_debug_logging(self.config.debug_log)
        self._on_status = on_status
        self._on_preview = on_preview

        self._devices: List[HidLampArrayDevice] = []
        self._renderer = EffectRenderer()
        self._power_monitor = PowerMonitor(self._on_power_event)

        self._lock = threading.Lock()
        self._wake = threading.Event()  # set to interrupt the render loop's idle wait
        self._running = False
        self._thread: Optional[threading.Thread] = None

        # Power override states
        self._display_off = False
        self._sleeping = False
        self._locked = False
        self._session_inactive = False
        self._last_reconnect = 0.0
        self._last_uniform_sent: Optional[RGB] = None
        self._last_uniform_time = 0.0
        self._last_reclaim = 0.0
        self._last_scan_summary = ""
        # Crossfade state: last frame sent, and the frame a running fade started from
        self._last_frame: List[RGB] = []
        self._fade_from: Optional[List[RGB]] = None
        self._fade_start = 0.0
        self._fx_key: Optional[Tuple[Optional[str], str]] = None
        self._dirty = True
        self._wake.set()

    @property
    def devices(self) -> List[LampArrayInfo]:
        with self._lock:
            return [d.info for d in self._devices]

    def is_device_enabled(self, key: str) -> bool:
        with self._lock:
            return key not in self.config.disabled_devices

    def set_device_enabled(self, key: str, enabled: bool) -> None:
        with self._lock:
            disabled = list(self.config.disabled_devices)
            if enabled:
                disabled = [k for k in disabled if k != key]
            elif key not in disabled:
                disabled.append(key)
            self.config.disabled_devices = disabled
            save_config(self.config)

            for dev in self._devices:
                if device_key(dev.info) == key and dev.is_open:
                    dev.set_autonomous_mode(not enabled)
            self._dirty = True
            self._wake.set()
            self._last_uniform_sent = None
        self._notify_status()

    def _active_devices_unlocked(self) -> List[HidLampArrayDevice]:
        disabled = set(self.config.disabled_devices)
        return [d for d in self._devices if device_key(d.info) not in disabled]

    @property
    def power_state_label(self) -> str:
        lang = self.config.language
        if self._session_inactive:
            return tr(lang, "state_other_user")
        if self._sleeping:
            return tr(lang, "state_sleep")
        if self._display_off:
            return tr(lang, "state_display_off")
        if self._locked:
            return tr(lang, "state_lock")
        return tr(lang, "state_active")

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self.rescan_devices()
        self._power_monitor.start()
        self._thread = threading.Thread(target=self._loop, name="LampFlow-Engine", daemon=True)
        self._thread.start()

    def stop(self, turn_off: bool = False) -> None:
        """Stop rendering. Unless `turn_off`, the LEDs are handed back to the device
        (autonomous mode / Windows Dynamic Lighting) instead of freezing on the last frame."""
        self._running = False
        self._power_monitor.stop()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        with self._lock:
            for dev in self._devices:
                if turn_off and dev.is_open:
                    dev.set_all_color(0, 0, 0, 255)
                dev.close(restore_autonomous=not turn_off)
            self._devices.clear()

    def _migrate_disabled_keys_unlocked(self, infos: List[LampArrayInfo]) -> None:
        """Convert pre-v1.0.4 device keys to the per-device format, keeping the old
        behavior (all devices of that model stay disabled)."""
        disabled = list(self.config.disabled_devices)
        legacy_hits = {legacy_device_key(i) for i in infos if legacy_device_key(i) in disabled}
        if not legacy_hits:
            return
        for info in infos:
            new_key = device_key(info)
            if legacy_device_key(info) in legacy_hits and new_key not in disabled:
                disabled.append(new_key)
        self.config.disabled_devices = [k for k in disabled if k not in legacy_hits]
        save_config(self.config)

    def rescan_devices(self) -> List[LampArrayInfo]:
        infos = discover_lamparray_devices()
        with self._lock:
            self._migrate_disabled_keys_unlocked(infos)
            for dev in self._devices:
                dev.close(restore_autonomous=False)
            self._devices = []
            for info in infos:
                dev = HidLampArrayDevice(info)
                if dev.open():
                    if device_key(info) in self.config.disabled_devices:
                        dev.set_autonomous_mode(True)
                    self._devices.append(dev)
                    log_debug(f"device ready: {info.product} ({info.lamp_count} LED, "
                              f"min interval {info.min_update_interval_us} us)")
                else:
                    log_debug(f"device open failed: {info.product} (error {dev.last_error})")
            summary = f"scan: {len(infos)} found, {len(self._devices)} open"
            if summary != self._last_scan_summary:  # periodic rescans would repeat it every 3 s
                self._last_scan_summary = summary
                log_debug(summary)
            self._dirty = True
            self._wake.set()
            self._last_uniform_sent = None
        self._notify_status()
        return [d.info for d in self._devices]

    def update_config(self, persist: bool = True, **kwargs) -> None:
        """Apply config changes live; `persist=False` skips the disk write (see save_now)."""
        if "debug_log" in kwargs:
            set_debug_logging(kwargs["debug_log"])
        changed = {k: v for k, v in kwargs.items()
                   if k in LOGGED_CONFIG_KEYS and getattr(self.config, k, None) != v}
        if changed:
            log_debug(f"settings: {changed}")
        with self._lock:
            for k, v in kwargs.items():
                if hasattr(self.config, k):
                    setattr(self.config, k, v)
            self._dirty = True
            self._wake.set()
            self._last_uniform_sent = None
            if persist:
                save_config(self.config)
        self._notify_status()

    def save_now(self) -> None:
        with self._lock:
            save_config(self.config)

    # --- Color profiles -------------------------------------------------
    def profile_names(self) -> List[str]:
        with self._lock:
            return sorted(self.config.profiles, key=str.casefold)

    def save_profile(self, name: str) -> str:
        """Store the current lighting settings under `name`; returns the stored name."""
        name = name.strip()[:PROFILE_NAME_MAX]
        if not name:
            raise ValueError("empty profile name")
        with self._lock:
            profiles = dict(self.config.profiles)
            profiles[name] = {k: getattr(self.config, k) for k in PROFILE_FIELDS}
            self.config.profiles = profiles
            save_config(self.config)
        return name

    def apply_profile(self, name: str) -> bool:
        with self._lock:
            prof = sanitize_profile(self.config.profiles.get(name))
        if not prof:
            return False
        self.update_config(master_on=True, **prof)
        return True

    def delete_profile(self, name: str) -> None:
        with self._lock:
            profiles = dict(self.config.profiles)
            if profiles.pop(name, None) is not None:
                self.config.profiles = profiles
                save_config(self.config)

    def toggle_master(self) -> bool:
        with self._lock:
            self.config.master_on = not self.config.master_on
            log_debug(f"settings: {{'master_on': {self.config.master_on}}}")
            self._dirty = True
            self._wake.set()
            self._last_uniform_sent = None
            save_config(self.config)
            val = self.config.master_on
        self._notify_status()
        return val

    def simulate_display_off(self, seconds: float = 3.0) -> None:
        """Let user test the display-off rule for a few seconds without waiting."""
        def _worker():
            self._on_power_event("display_off")
            time.sleep(seconds)
            self._on_power_event("display_on")
        threading.Thread(target=_worker, daemon=True).start()

    def _on_power_event(self, event: str) -> None:
        with self._lock:
            if event == "display_off":
                self._display_off = True
            elif event == "display_on":
                self._display_off = False
            elif event == "sleep":
                self._sleeping = True
            elif event == "resume":
                self._sleeping = False
                self._display_off = False
                self._last_reconnect = 0.0  # force quick reconnect after wake
            elif event == "lock":
                self._locked = True
            elif event == "unlock":
                self._locked = False
            elif event == "session_disconnect":
                # Another Windows user became active: release HID handles so their LampFlow takes over
                self._session_inactive = True
                for dev in self._devices:
                    dev.close(restore_autonomous=False)
            elif event == "session_connect":
                # Switched back to this Windows user: reload config & reclaim HID devices
                self._session_inactive = False
                self._display_off = False
                self._last_reconnect = 0.0
            self._dirty = True
            self._wake.set()
            self._last_uniform_sent = None
            mode, dim, _ = self._resolve_override()
            log_debug(f"power event: {event} -> {mode or ('dim' if dim < 1.0 else 'effect')}")
            if event in ("display_off", "sleep", "lock"):
                # Apply immediately: Windows may suspend/throttle the process right
                # after these events, before the render loop gets another frame.
                self._push_override_unlocked()
        self._notify_status()

    def _push_override_unlocked(self) -> None:
        """Send the current 'off'/'color' power override to all active devices now."""
        mode, _, fixed = self._resolve_override()
        if mode == "off":
            col: RGB = (0, 0, 0)
        elif mode == "color" and fixed is not None:
            col = scale_rgb(fixed, self.config.brightness / 100.0)
        else:
            return
        for dev in self._active_devices_unlocked():
            if dev.is_open:
                ok = dev.set_autonomous_mode(False) and dev.set_all_color(col[0], col[1], col[2], 255)
                log_debug(f"override {mode} sent to {dev.info.product}: "
                          f"{'ok' if ok else f'failed (error {dev.last_error})'}")

    def _notify_status(self) -> None:
        if not self._on_status:
            return
        try:
            self._on_status(self.get_status_summary())
        except Exception:
            pass

    def get_status_summary(self) -> str:
        with self._lock:
            lang = self.config.language
            if not self._devices:
                return tr(lang, "status_none")
            active = self._active_devices_unlocked()
            total_leds = sum(d.info.lamp_count for d in active)
            state = self.power_state_label
            if not active:
                return tr(lang, "status_all_disabled", total=len(self._devices), state=state)
            if len(active) == 1:
                d = active[0].info
                return f"{d.product} • {d.lamp_count} LED • {state}"
            return tr(lang, "status_multi", active=len(active), total=len(self._devices), leds=total_leds, state=state)

    def _resolve_override(self) -> Tuple[Optional[str], float, Optional[RGB]]:
        """Return (mode_override, brightness_multiplier, fixed_color)."""
        cfg = self.config
        if not cfg.master_on:
            return ("off", 0.0, (0, 0, 0))
        if self._sleeping and cfg.on_sleep == "off":
            return ("off", 0.0, (0, 0, 0))
        if self._display_off:
            if cfg.on_display_off == "off":
                return ("off", 0.0, (0, 0, 0))
            if cfg.on_display_off == "dim":
                return (None, max(0.02, cfg.on_display_off_dim / 100.0), None)
            if cfg.on_display_off == "color":
                return ("color", 1.0, hex_to_rgb(cfg.on_display_off_color))
        if self._locked:
            if cfg.on_lock == "off":
                return ("off", 0.0, (0, 0, 0))
            if cfg.on_lock == "dim":
                return (None, 0.15, None)
        return (None, 1.0, None)

    def _idle_wait(self, seconds: float) -> None:
        """Sleep up to `seconds`, returning early when a power/config change arrives."""
        if self._wake.wait(seconds):
            self._wake.clear()

    def _loop(self) -> None:
        t0 = time.perf_counter()
        last_preview_t = 0.0
        _winmm.timeBeginPeriod(1)
        try:
            while self._running:
                try:
                    self._run_loop_body(t0, last_preview_t)
                except Exception:
                    # Never let one bad frame kill the render thread (LEDs would freeze).
                    log_error("render loop")
                    with self._lock:
                        self._dirty = True
                        self._last_uniform_sent = None
                    time.sleep(0.5)
        finally:
            _winmm.timeEndPeriod(1)

    def _run_loop_body(self, t0: float, last_preview_t: float) -> None:
        while self._running:
            now = time.perf_counter()
            t = now - t0

            with self._lock:
                session_inactive = self._session_inactive
                cfg = self.config
                fps = max(50, min(60, cfg.fps))
                override_mode, dim_mult, fixed_col = self._resolve_override()
                all_devices = list(self._devices)
                devices = self._active_devices_unlocked()
                need_rescan = (not all_devices) or any(not d.is_open for d in all_devices)
                dirty = self._dirty
                self._dirty = False

            if session_inactive:
                time.sleep(0.25)
                continue

            if need_rescan and (now - self._last_reconnect) > 3.0:
                self._last_reconnect = now
                for d in all_devices:
                    if not d.is_open:
                        log_debug(f"device lost: {d.info.product} (error {d.last_error}), reconnecting")
                self.rescan_devices()
                with self._lock:
                    devices = self._active_devices_unlocked()

            brightness = (cfg.brightness / 100.0) * dim_mult
            primary = hex_to_rgb(cfg.primary_color)
            secondary = hex_to_rgb(cfg.secondary_color)
            preview_colors: List[RGB] = []
            # Never update faster than the slowest active device accepts (LampArray
            # MinUpdateInterval); flooding it made fades stutter on some controllers.
            min_dev_dt = max((d.info.min_update_interval_us for d in devices), default=0) / 1_000_000
            frame_dt = max(1.0 / fps, min(min_dev_dt, 0.1))

            # Re-send static colors periodically so that Windows Dynamic Lighting or the
            # device firmware cannot silently take the LEDs back (e.g. after display off).
            stale = (now - self._last_uniform_time) >= UNIFORM_KEEPALIVE_S

            # Windows Dynamic Lighting (or the firmware) can switch the device back to
            # autonomous mode at any time, e.g. on display/power changes; frames sent then
            # are ignored. Re-claim control in every mode, not only during power overrides.
            if devices and (now - self._last_reclaim) >= RECLAIM_INTERVAL_S:
                self._last_reclaim = now
                for dev in devices:
                    if dev.is_open and not dev.set_autonomous_mode(False):
                        log_debug(f"re-claim failed: {dev.info.product} (error {dev.last_error})")
                    recovered = getattr(dev, "recovered_sends", 0)
                    if recovered:
                        dev.recovered_sends = 0
                        log_debug(f"{dev.info.product}: {recovered} send(s) recovered on retry "
                                  f"(last error {dev.last_error})")
                stale = True  # re-send static colors right after re-claiming

            max_leds = max((d.info.lamp_count for d in devices), default=24)

            # Crossfade on effect change or when lighting returns from an override;
            # switching to an override (off / display-off color) stays instant.
            fx_key = (override_mode, cfg.effect)
            if fx_key != self._fx_key:
                if override_mode is None and self._fx_key is not None and self._last_frame:
                    self._fade_from = list(self._last_frame)
                    self._fade_start = now
                else:
                    self._fade_from = None
                self._fx_key = fx_key
            fading = self._fade_from is not None and (now - self._fade_start) < FADE_S
            if self._fade_from is not None and not fading:
                self._fade_from = None
                self._last_uniform_sent = None  # make sure the final frame is sent

            if fading:
                if self._renderer.is_per_led(cfg.effect):
                    target = self._renderer.render_per_led(
                        cfg.effect, max_leds, t, primary, secondary, brightness, cfg.speed
                    )
                else:
                    target = [self._renderer.render_uniform(
                        cfg.effect, t, primary, secondary, brightness, cfg.speed
                    )] * max_leds
                k = perceptual_scale((now - self._fade_start) / FADE_S)
                src = self._fade_from
                frame = [
                    lerp_rgb(src[min(i, len(src) - 1)], target[i], k) for i in range(len(target))
                ]
                for dev in devices:
                    dev.set_led_colors(frame[: dev.info.lamp_count], 255)
                self._last_uniform_sent = None
                self._last_frame = frame
                preview_colors = frame[:24]
                rem = frame_dt - (time.perf_counter() - now)
                if rem > 0.002:
                    self._idle_wait(rem)
            elif override_mode == "off":
                col = (0, 0, 0)
                if dirty or stale or self._last_uniform_sent != col:
                    for dev in devices:
                        dev.set_all_color(0, 0, 0, 255)
                    self._last_uniform_sent = col
                    self._last_uniform_time = now
                self._last_frame = [col] * max_leds
                preview_colors = [col] * 24
                self._idle_wait(0.12)
            elif override_mode == "color" and fixed_col is not None:
                col = scale_rgb(fixed_col, cfg.brightness / 100.0)
                if dirty or stale or self._last_uniform_sent != col:
                    for dev in devices:
                        dev.set_all_color(col[0], col[1], col[2], 255)
                    self._last_uniform_sent = col
                    self._last_uniform_time = now
                self._last_frame = [col] * max_leds
                preview_colors = [col] * 24
                self._idle_wait(0.12)
            elif self._renderer.is_per_led(cfg.effect):
                self._last_uniform_sent = None
                colors = self._renderer.render_per_led(
                    cfg.effect, max_leds, t, primary, secondary, brightness, cfg.speed
                )
                for dev in devices:
                    dev.set_led_colors(colors[: dev.info.lamp_count], 255)
                self._last_frame = colors
                preview_colors = colors[:24]
                elapsed = time.perf_counter() - now
                rem = frame_dt - elapsed
                if rem > 0.002:
                    self._idle_wait(rem)
            else:
                col = self._renderer.render_uniform(
                    cfg.effect, t, primary, secondary, brightness, cfg.speed
                )
                is_static = cfg.effect in ("static", "off")
                if dirty or stale or self._last_uniform_sent != col:
                    for dev in devices:
                        dev.set_all_color(col[0], col[1], col[2], 255)
                    self._last_uniform_sent = col
                    self._last_uniform_time = now
                self._last_frame = [col] * max_leds
                preview_colors = [col] * 24
                if is_static:
                    self._idle_wait(0.10)
                else:
                    elapsed = time.perf_counter() - now
                    rem = frame_dt - elapsed
                    if rem > 0.002:
                        self._idle_wait(rem)

            if self._on_preview and preview_colors and (now - last_preview_t) >= 0.05:
                last_preview_t = now
                try:
                    self._on_preview(preview_colors)
                except Exception:
                    pass
