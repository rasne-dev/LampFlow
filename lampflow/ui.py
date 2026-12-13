"""Modern dark-mode Windows desktop UI for LampFlow."""

import ctypes
import getpass
import os
import time
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, List, Optional

from .color_picker import open_color_picker
from .config import CONFIG_DIR, is_autostart_enabled, is_dynamic_lighting_on, set_autostart
from .effects import EFFECTS, RGB, hex_to_rgb, rgb_to_hex
from .engine import LampFlowEngine, device_key, legacy_device_key
from .i18n import display_off_options, lock_options, sleep_options, tr
from .tray import TrayIcon

# Effects that actually render the user-chosen primary / secondary colors.
PRIMARY_COLOR_EFFECTS = ("static", "breathing", "dual_wave")
SECONDARY_COLOR_EFFECTS = ("dual_wave",)

BG = "#0F1117"
SURFACE = "#171B24"
SURFACE_ALT = "#1F2533"
SURFACE_ACTIVE = "#1E2D44"
BORDER = "#2A3244"
ACCENT = "#00C8FF"
ACCENT_HOVER = "#26D4FF"
DANGER = "#E5484D"
SUCCESS = "#30A46C"
TEXT = "#F1F5F9"
TEXT_MUTED = "#94A3B8"
WARN = "#F5A524"
WARN_BG = "#2A2214"
DL_CHECK_INTERVAL_S = 5.0

PRESET_COLORS = [
    "#00C8FF", "#3B82F6", "#8B5CF6", "#EC4899",
    "#EF4444", "#F97316", "#FACC15", "#22C55E",
    "#14B8A6", "#FFFFFF",
]


def _readable_fg(hex_color: str) -> str:
    """Dark or light text, whichever is more readable on the given background color."""
    r, g, b = hex_to_rgb(hex_color)
    luminance = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
    return "#0B0F17" if luminance > 0.55 else "#FFFFFF"


def _style_color_button(btn: tk.Button, hex_color: str, text: str) -> None:
    fg = _readable_fg(hex_color)
    btn.config(bg=hex_color, fg=fg, activebackground=hex_color, activeforeground=fg, text=text)


def _enable_dark_titlebar(root: tk.Tk) -> None:
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        val = ctypes.c_int(1)
        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


class LampFlowApp:
    def __init__(self, start_minimized: bool = False):
        self.root = tk.Tk()
        self.root.title("LampFlow — RGB Kontrolcü")
        self.root.geometry("780x760")
        self.root.minsize(640, 460)
        self.root.configure(bg=BG)
        _enable_dark_titlebar(self.root)

        # Engine/power threads only hand over data here; the Tk main thread picks it up in
        # _poll_engine. Calling root.after() from those threads blocks them until the UI
        # thread is free, which froze the LED animation while the window was busy.
        self._pending_status: Optional[str] = None
        self._pending_preview: Optional[List[RGB]] = None
        self.engine = LampFlowEngine(
            on_status=lambda s: setattr(self, "_pending_status", s),
            on_preview=lambda cols: setattr(self, "_pending_preview", cols),
        )
        self.tray = TrayIcon(
            on_open=lambda: self.root.after(0, self.show_window),
            on_toggle=lambda: self.root.after(0, self._on_toggle_master),
            on_exit=lambda: self.root.after(0, self.quit_app),
            is_on_fn=lambda: self.engine.config.master_on,
            lang_fn=lambda: self.engine.config.language,
        )

        self._effect_cards: Dict[str, tk.Frame] = {}
        self._effect_labels: Dict[str, tuple] = {}
        self._device_vars: Dict[str, tk.BooleanVar] = {}
        self._section_labels: Dict[str, tk.Label] = {}
        self._preview_rects: List[int] = []
        self._shown_device_keys: List[str] = []
        self._save_job = None  # pending debounced config save (slider drags)
        self._dl_on = False
        self._dl_checked_at = 0.0

        self._setup_styles()
        self._build_ui()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        # Windows sign-out / shutdown: make sure a pending slider change is on disk.
        self.root.protocol("WM_SAVE_YOURSELF", self._flush_pending_save)

        self.engine.start()
        self.tray.start()
        self._refresh_ui_from_config()

        if start_minimized or self.engine.config.start_minimized:
            self.root.withdraw()
        self._poll_engine()

    def _poll_engine(self) -> None:
        status, self._pending_status = self._pending_status, None
        if status is not None:
            self._update_status(status)
        preview, self._pending_preview = self._pending_preview, None
        if preview is not None:
            self._update_preview(preview)
        # The user may toggle Dynamic Lighting in Settings while LampFlow is open
        if time.monotonic() - self._dl_checked_at >= DL_CHECK_INTERVAL_S:
            self._update_dl_warning()
        self.root.after(50, self._poll_engine)

    def _setup_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground=SURFACE_ALT, background=SURFACE_ALT,
                        foreground=TEXT, bordercolor=BORDER, arrowcolor=TEXT, padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", SURFACE_ALT)],
                  selectbackground=[("readonly", SURFACE_ACTIVE)],
                  selectforeground=[("readonly", TEXT)])
        style.configure("Dark.Horizontal.TScale", background=SURFACE, troughcolor=SURFACE_ALT,
                        bordercolor=SURFACE, lightcolor=ACCENT, darkcolor=ACCENT)
        style.configure("Dark.Vertical.TScrollbar", background=SURFACE_ALT, troughcolor=BG,
                        bordercolor=BG, arrowcolor=TEXT_MUTED, gripcount=0)
        style.map("Dark.Vertical.TScrollbar", background=[("active", BORDER)])

    def _build_ui(self) -> None:
        # Scrollable main container with mouse-wheel support
        scroll_wrap = tk.Frame(self.root, bg=BG)
        scroll_wrap.pack(fill="both", expand=True)

        self._scroll_canvas = tk.Canvas(scroll_wrap, bg=BG, highlightthickness=0, bd=0)
        vbar = ttk.Scrollbar(
            scroll_wrap, orient="vertical", style="Dark.Vertical.TScrollbar",
            command=self._scroll_canvas.yview
        )
        self._scroll_canvas.configure(yscrollcommand=vbar.set)

        vbar.pack(side="right", fill="y")
        self._scroll_canvas.pack(side="left", fill="both", expand=True)

        outer = tk.Frame(self._scroll_canvas, bg=BG)
        self._scroll_win_id = self._scroll_canvas.create_window((0, 0), window=outer, anchor="nw")

        def _on_frame_configure(_event=None):
            self._scroll_canvas.configure(scrollregion=self._scroll_canvas.bbox("all"))

        def _on_canvas_configure(event):
            self._scroll_canvas.itemconfig(self._scroll_win_id, width=event.width)

        def _on_mousewheel(event):
            try:
                if event.widget.winfo_toplevel() is not self.root:
                    return
            except (AttributeError, tk.TclError):
                return
            bbox = self._scroll_canvas.bbox("all")
            if not bbox:
                return
            if (bbox[3] - bbox[1]) > self._scroll_canvas.winfo_height():
                self._scroll_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        outer.bind("<Configure>", _on_frame_configure)
        self._scroll_canvas.bind("<Configure>", _on_canvas_configure)
        self.root.bind_all("<MouseWheel>", _on_mousewheel)

        # Inner padding frame
        content = tk.Frame(outer, bg=BG)
        content.pack(fill="both", expand=True, padx=18, pady=14)
        outer = content

        # --- HEADER ---
        header = tk.Frame(outer, bg=BG)
        header.pack(fill="x", pady=(0, 12))

        title_col = tk.Frame(header, bg=BG)
        title_col.pack(side="left", fill="x", expand=True)

        tk.Label(
            title_col, text="LampFlow", font=("Segoe UI Semibold", 18),
            bg=BG, fg=TEXT, anchor="w"
        ).pack(anchor="w")

        self.status_var = tk.StringVar(value="Cihaz taranıyor...")
        self.status_label = tk.Label(
            title_col, textvariable=self.status_var, font=("Segoe UI", 9),
            bg=BG, fg=TEXT_MUTED, anchor="w"
        )
        self.status_label.pack(anchor="w", pady=(2, 0))

        btn_row = tk.Frame(header, bg=BG)
        btn_row.pack(side="right")

        self.lang_btn = tk.Button(
            btn_row, text="TR / EN", font=("Segoe UI Semibold", 9),
            bg=SURFACE_ALT, fg=ACCENT, activebackground=BORDER, activeforeground=ACCENT,
            bd=0, padx=10, pady=7, cursor="hand2", command=self._on_toggle_language
        )
        self.lang_btn.pack(side="left", padx=(0, 8))

        self.rescan_btn = tk.Button(
            btn_row, text="Yenile", font=("Segoe UI", 9),
            bg=SURFACE_ALT, fg=TEXT, activebackground=BORDER, activeforeground=TEXT,
            bd=0, padx=12, pady=7, cursor="hand2", command=self._on_rescan
        )
        self.rescan_btn.pack(side="left", padx=(0, 8))

        self.master_btn = tk.Button(
            btn_row, text="● AÇIK", font=("Segoe UI Semibold", 10),
            bg=SUCCESS, fg="#FFFFFF", activebackground=SUCCESS, activeforeground="#FFFFFF",
            bd=0, padx=16, pady=7, cursor="hand2", command=self._on_toggle_master
        )
        self.master_btn.pack(side="left")

        # --- LIVE RGB PREVIEW STRIP ---
        preview_card = tk.Frame(outer, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        preview_card.pack(fill="x", pady=(0, 12))

        self.preview_canvas = tk.Canvas(preview_card, height=22, bg=SURFACE, highlightthickness=0)
        self.preview_canvas.pack(fill="x", padx=8, pady=8)
        self.preview_canvas.bind("<Configure>", self._draw_preview_slots)

        # --- DETECTED DEVICES ---
        dev_card = self._make_section(outer, "sec_devices")
        # Shown only while Windows Dynamic Lighting can fight LampFlow for the devices
        self.dl_warn = tk.Frame(dev_card, bg=WARN_BG, highlightbackground=WARN, highlightthickness=1)
        self.dl_warn_lbl = tk.Label(
            self.dl_warn, text="", font=("Segoe UI", 9), bg=WARN_BG, fg=TEXT,
            anchor="w", justify="left"
        )
        self.dl_warn_lbl.pack(fill="x", padx=10, pady=(8, 4))
        self.dl_warn_lbl.bind("<Configure>", lambda e: e.widget.config(wraplength=max(120, e.width - 4)))
        self.dl_warn_btn = tk.Button(
            self.dl_warn, text="", font=("Segoe UI Semibold", 9),
            bg=WARN, fg="#0B0F17", activebackground=WARN, activeforeground="#0B0F17",
            bd=0, padx=12, pady=5, cursor="hand2", command=self._open_lighting_settings
        )
        self.dl_warn_btn.pack(anchor="w", padx=10, pady=(0, 8))
        self.devices_body = tk.Frame(dev_card, bg=SURFACE)
        self.devices_body.pack(fill="x", padx=14, pady=(0, 10))

        # --- EFFECTS GRID ---
        fx_card = self._make_section(outer, "sec_effects")
        grid = tk.Frame(fx_card, bg=SURFACE)
        grid.pack(fill="x", padx=12, pady=(0, 12))
        for col in range(3):
            grid.columnconfigure(col, weight=1, uniform="fx")

        for idx, (fx_id, title, desc, _per_led) in enumerate(EFFECTS):
            r, c = divmod(idx, 3)
            card = tk.Frame(
                grid, bg=SURFACE_ALT, highlightbackground=BORDER, highlightthickness=1,
                highlightcolor=TEXT, cursor="hand2", takefocus=1
            )
            card.grid(row=r, column=c, sticky="nsew", padx=4, pady=4)

            lbl_t = tk.Label(card, text=title, font=("Segoe UI Semibold", 9),
                             bg=SURFACE_ALT, fg=TEXT, anchor="w", justify="left")
            lbl_t.pack(fill="x", padx=10, pady=(7, 1))
            lbl_d = tk.Label(card, text=desc, font=("Segoe UI", 8),
                             bg=SURFACE_ALT, fg=TEXT_MUTED, anchor="w", justify="left")
            lbl_d.pack(fill="x", padx=10, pady=(0, 7))
            # Wrap long titles/descriptions instead of clipping them on narrow windows.
            card.bind("<Configure>", lambda e, labels=(lbl_t, lbl_d): [
                lb.config(wraplength=max(60, e.width - 24)) for lb in labels
            ])

            for w in (card, lbl_t, lbl_d):
                w.bind("<Button-1>", lambda _e, fid=fx_id: self._select_effect(fid))
            for key in ("<Return>", "<space>"):
                card.bind(key, lambda _e, fid=fx_id: self._select_effect(fid))

            self._effect_cards[fx_id] = card
            self._effect_labels[fx_id] = (lbl_t, lbl_d)

        # --- COLORS & SLIDERS ---
        ctrl_card = self._make_section(outer, "sec_controls")
        ctrl_body = tk.Frame(ctrl_card, bg=SURFACE)
        ctrl_body.pack(fill="x", padx=14, pady=(0, 12))

        # Colors row
        color_row = tk.Frame(ctrl_body, bg=SURFACE)
        color_row.pack(fill="x", pady=(0, 10))

        self.primary_btn = tk.Button(
            color_row, text="Ana Renk • #00C8FF", font=("Segoe UI Semibold", 9),
            bg="#00C8FF", fg="#0B0F17", bd=0, padx=10, pady=5, cursor="hand2",
            command=lambda: self._pick_color("primary_color", "pick_primary")
        )
        self.primary_btn.pack(side="left", padx=(0, 8))

        self.secondary_btn = tk.Button(
            color_row, text="İkincil • #9B30FF", font=("Segoe UI Semibold", 9),
            bg="#9B30FF", fg="#FFFFFF", bd=0, padx=10, pady=5, cursor="hand2",
            command=lambda: self._pick_color("secondary_color", "pick_secondary")
        )
        self.secondary_btn.pack(side="left", padx=(0, 12))

        # Presets on their own row so they are not clipped on narrow windows
        swatch_row = tk.Frame(ctrl_body, bg=SURFACE)
        swatch_row.pack(fill="x", pady=(0, 10))
        for hex_col in PRESET_COLORS:
            sw = tk.Button(
                swatch_row, bg=hex_col, activebackground=hex_col,
                width=2, height=1, bd=0, cursor="hand2",
                command=lambda hc=hex_col: self._set_primary_color(hc)
            )
            sw.pack(side="left", padx=2)

        # Sliders row
        sliders = tk.Frame(ctrl_body, bg=SURFACE)
        sliders.pack(fill="x")
        sliders.columnconfigure(0, weight=1)
        sliders.columnconfigure(1, weight=1)

        # Brightness
        b_col = tk.Frame(sliders, bg=SURFACE)
        b_col.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.bright_lbl = tk.Label(b_col, text="Parlaklık: %80", font=("Segoe UI", 9),
                                   bg=SURFACE, fg=TEXT, anchor="w")
        self.bright_lbl.pack(fill="x")
        self.bright_var = tk.IntVar(value=80)
        ttk.Scale(
            b_col, from_=5, to=100, orient="horizontal", style="Dark.Horizontal.TScale",
            variable=self.bright_var, command=self._on_brightness_change
        ).pack(fill="x", pady=(3, 0))

        # Speed
        s_col = tk.Frame(sliders, bg=SURFACE)
        s_col.grid(row=0, column=1, sticky="ew", padx=(12, 0))
        self.speed_lbl = tk.Label(s_col, text="Efekt Hızı: %45", font=("Segoe UI", 9),
                                  bg=SURFACE, fg=TEXT, anchor="w")
        self.speed_lbl.pack(fill="x")
        self.speed_var = tk.IntVar(value=45)
        ttk.Scale(
            s_col, from_=1, to=100, orient="horizontal", style="Dark.Horizontal.TScale",
            variable=self.speed_var, command=self._on_speed_change
        ).pack(fill="x", pady=(3, 0))

        # --- POWER & DISPLAY RULES ---
        # --- COLOR PROFILES ---
        prof_card = self._make_section(outer, "sec_profiles")
        prof_body = tk.Frame(prof_card, bg=SURFACE)
        prof_body.pack(fill="x", padx=14, pady=(0, 12))
        prof_body.columnconfigure(1, weight=1)

        self.lbl_profile = tk.Label(prof_body, text="", font=("Segoe UI", 9), bg=SURFACE, fg=TEXT)
        self.lbl_profile.grid(row=0, column=0, sticky="w", pady=4, padx=(0, 12))
        self.profile_var = tk.StringVar()
        self.profile_cb = ttk.Combobox(prof_body, textvariable=self.profile_var, state="readonly")
        self.profile_cb.grid(row=0, column=1, sticky="ew", pady=4)
        self.profile_cb.bind("<<ComboboxSelected>>", self._on_profile_selected)
        self.profile_del_btn = tk.Button(
            prof_body, text="Sil", font=("Segoe UI", 9),
            bg=SURFACE_ALT, fg=TEXT, activebackground=BORDER, activeforeground=TEXT,
            disabledforeground=TEXT_MUTED, bd=0, padx=12, pady=5, cursor="hand2",
            command=self._on_profile_delete
        )
        self.profile_del_btn.grid(row=0, column=2, sticky="w", padx=(8, 0), pady=4)

        self.lbl_profile_new = tk.Label(prof_body, text="", font=("Segoe UI", 9), bg=SURFACE, fg=TEXT)
        self.lbl_profile_new.grid(row=1, column=0, sticky="w", pady=4, padx=(0, 12))
        self.profile_name_var = tk.StringVar()
        self.profile_entry = tk.Entry(
            prof_body, textvariable=self.profile_name_var, font=("Segoe UI", 9),
            bg=SURFACE_ALT, fg=TEXT, insertbackground=TEXT, relief="flat",
            highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT
        )
        self.profile_entry.grid(row=1, column=1, sticky="ew", pady=4, ipady=4)
        self.profile_entry.bind("<Return>", lambda _e: self._on_profile_save())
        self.profile_save_btn = tk.Button(
            prof_body, text="Kaydet", font=("Segoe UI Semibold", 9),
            bg=SURFACE_ALT, fg=ACCENT, activebackground=BORDER, activeforeground=ACCENT,
            disabledforeground=TEXT_MUTED, bd=0, padx=12, pady=5, cursor="hand2",
            command=self._on_profile_save
        )
        self.profile_save_btn.grid(row=1, column=2, padx=(8, 0), pady=4)
        self.profile_name_var.trace_add("write", lambda *_: self._update_profile_buttons())

        self.profile_msg = tk.Label(
            prof_body, text="", font=("Segoe UI", 8), bg=SURFACE, fg=TEXT_MUTED,
            anchor="w", justify="left"
        )
        self.profile_msg.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(2, 0))
        self.profile_msg.bind("<Configure>", lambda e: e.widget.config(wraplength=max(120, e.width - 4)))
        self._profile_msg_key: Optional[tuple] = None

        pwr_card = self._make_section(outer, "sec_power")
        pwr_body = tk.Frame(pwr_card, bg=SURFACE)
        pwr_body.pack(fill="x", padx=14, pady=(0, 12))
        pwr_body.columnconfigure(1, weight=1)

        # Display off rule
        self.lbl_disp_off = tk.Label(pwr_body, text="", font=("Segoe UI", 9), bg=SURFACE, fg=TEXT)
        self.lbl_disp_off.grid(row=0, column=0, sticky="w", pady=4, padx=(0, 12))
        self.disp_off_var = tk.StringVar()
        self.disp_off_cb = ttk.Combobox(pwr_body, textvariable=self.disp_off_var, state="readonly")
        self.disp_off_cb.grid(row=0, column=1, sticky="ew", pady=4)
        self.disp_off_cb.bind("<<ComboboxSelected>>", self._on_power_rule_change)

        # Color + test actions sit under the combobox so it keeps its width on narrow windows
        disp_actions = tk.Frame(pwr_body, bg=SURFACE)
        disp_actions.grid(row=1, column=1, sticky="w", pady=(0, 4))

        self.disp_color_btn = tk.Button(
            disp_actions, text="Renk", font=("Segoe UI", 8),
            bg="#1A0033", fg=TEXT, bd=0, padx=10, pady=4, cursor="hand2",
            command=lambda: self._pick_color("on_display_off_color", "pick_disp_off")
        )
        self.disp_color_btn.pack(side="left")

        self.test_btn = tk.Button(
            disp_actions, text="Test Et (3 sn)", font=("Segoe UI", 9),
            bg=SURFACE_ALT, fg=ACCENT, activebackground=BORDER, activeforeground=ACCENT,
            disabledforeground=TEXT_MUTED,
            bd=0, padx=12, pady=5, cursor="hand2", command=self._on_test_display_off
        )
        self.test_btn.pack(side="left", padx=(8, 0))

        # Sleep rule
        self.lbl_sleep = tk.Label(pwr_body, text="", font=("Segoe UI", 9), bg=SURFACE, fg=TEXT)
        self.lbl_sleep.grid(row=2, column=0, sticky="w", pady=4, padx=(0, 12))
        self.sleep_var = tk.StringVar()
        self.sleep_cb = ttk.Combobox(pwr_body, textvariable=self.sleep_var, state="readonly")
        self.sleep_cb.grid(row=2, column=1, sticky="ew", pady=4)
        self.sleep_cb.bind("<<ComboboxSelected>>", self._on_power_rule_change)

        # Lock screen rule
        self.lbl_lock = tk.Label(pwr_body, text="", font=("Segoe UI", 9), bg=SURFACE, fg=TEXT)
        self.lbl_lock.grid(row=3, column=0, sticky="w", pady=4, padx=(0, 12))
        self.lock_var = tk.StringVar()
        self.lock_cb = ttk.Combobox(pwr_body, textvariable=self.lock_var, state="readonly")
        self.lock_cb.grid(row=3, column=1, sticky="ew", pady=4)
        self.lock_cb.bind("<<ComboboxSelected>>", self._on_power_rule_change)

        # --- SYSTEM OPTIONS ---
        sys_card = self._make_section(outer, "sec_system")
        sys_body = tk.Frame(sys_card, bg=SURFACE)
        sys_body.pack(fill="x", padx=14, pady=(0, 10))

        self.user_info_lbl = tk.Label(
            sys_body, text="", font=("Segoe UI", 8), bg=SURFACE, fg=TEXT_MUTED, anchor="w", justify="left"
        )
        self.user_info_lbl.pack(fill="x", pady=(0, 6))
        self.user_info_lbl.bind("<Configure>", lambda e: e.widget.config(wraplength=max(120, e.width - 4)))

        self.autostart_var = tk.BooleanVar(value=is_autostart_enabled())
        self.tray_close_var = tk.BooleanVar(value=True)
        self.start_min_var = tk.BooleanVar(value=False)

        self.cb_autostart = tk.Checkbutton(
            sys_body, text="", variable=self.autostart_var, command=self._on_autostart_toggle,
            font=("Segoe UI", 9), bg=SURFACE, fg=TEXT, anchor="w",
            selectcolor=SURFACE_ALT, activebackground=SURFACE, activeforeground=TEXT, cursor="hand2"
        )
        self.cb_autostart.pack(fill="x", anchor="w", pady=2)

        self.cb_tray_close = tk.Checkbutton(
            sys_body, text="", variable=self.tray_close_var, command=self._on_sys_opt_change,
            font=("Segoe UI", 9), bg=SURFACE, fg=TEXT, anchor="w",
            selectcolor=SURFACE_ALT, activebackground=SURFACE, activeforeground=TEXT, cursor="hand2"
        )
        self.cb_tray_close.pack(fill="x", anchor="w", pady=2)

        self.cb_start_min = tk.Checkbutton(
            sys_body, text="", variable=self.start_min_var, command=self._on_sys_opt_change,
            font=("Segoe UI", 9), bg=SURFACE, fg=TEXT, anchor="w",
            selectcolor=SURFACE_ALT, activebackground=SURFACE, activeforeground=TEXT, cursor="hand2"
        )
        self.cb_start_min.pack(fill="x", anchor="w", pady=2)

        self.debug_var = tk.BooleanVar(value=False)
        self.cb_debug = tk.Checkbutton(
            sys_body, text="", variable=self.debug_var, command=self._on_debug_toggle,
            font=("Segoe UI", 9), bg=SURFACE, fg=TEXT, anchor="w",
            selectcolor=SURFACE_ALT, activebackground=SURFACE, activeforeground=TEXT, cursor="hand2"
        )
        self.cb_debug.pack(fill="x", anchor="w", pady=2)
        self.open_log_btn = tk.Button(
            sys_body, text="", font=("Segoe UI", 9),
            bg=SURFACE_ALT, fg=TEXT, activebackground=BORDER, activeforeground=TEXT,
            bd=0, padx=12, pady=4, cursor="hand2", command=self._open_log_folder
        )
        self.open_log_btn.pack(anchor="w", padx=(24, 0), pady=(2, 4))

    def _make_section(self, parent: tk.Widget, title_key: str) -> tk.Frame:
        card = tk.Frame(parent, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="x", pady=(0, 10))
        lbl = tk.Label(
            card, text="", font=("Segoe UI Semibold", 10),
            bg=SURFACE, fg=ACCENT, anchor="w"
        )
        lbl.pack(fill="x", padx=14, pady=(10, 8))
        self._section_labels[title_key] = lbl
        return card

    def _draw_preview_slots(self, _event=None) -> None:
        self.preview_canvas.delete("all")
        self._preview_rects.clear()
        w = max(self.preview_canvas.winfo_width(), 240)
        h = max(self.preview_canvas.winfo_height(), 20)
        count = 24
        step = w / count
        for i in range(count):
            x0 = i * step + 1
            x1 = (i + 1) * step - 1
            rid = self.preview_canvas.create_rectangle(x0, 2, x1, h - 2, fill="#1F2533", outline="")
            self._preview_rects.append(rid)

    def _update_preview(self, colors: List[RGB]) -> None:
        if not self._preview_rects or not self.root.winfo_viewable():
            return
        n = min(len(colors), len(self._preview_rects))
        for i in range(n):
            self.preview_canvas.itemconfig(self._preview_rects[i], fill=rgb_to_hex(colors[i]))

    def _update_status(self, text: str) -> None:
        self.status_var.set(text)
        # The engine reconnects devices on its own (hot-plug, resume): keep the list in sync.
        if [device_key(i) for i in self.engine.devices] != self._shown_device_keys:
            self._rebuild_device_list()

    def _refresh_ui_from_config(self) -> None:
        cfg = self.engine.config
        lang = cfg.language

        # Window title & header buttons
        self.root.title(tr(lang, "window_title"))
        self.lang_btn.config(text="EN" if lang == "tr" else "TR")
        self.rescan_btn.config(text=tr(lang, "refresh"))

        # Section headings
        for key, lbl in self._section_labels.items():
            lbl.config(text=tr(lang, key))

        # Master button
        if cfg.master_on:
            self.master_btn.config(text=tr(lang, "master_on"), bg=SUCCESS, activebackground=SUCCESS)
        else:
            self.master_btn.config(text=tr(lang, "master_off"), bg=DANGER, activebackground=DANGER)

        # Effect cards & labels
        for fx_id, card in self._effect_cards.items():
            active = (fx_id == cfg.effect)
            bg = SURFACE_ACTIVE if active else SURFACE_ALT
            border = ACCENT if active else BORDER
            card.config(bg=bg, highlightbackground=border)
            lbl_t, lbl_d = self._effect_labels[fx_id]
            lbl_t.config(text=tr(lang, f"fx_{fx_id}_t"), bg=bg, fg=ACCENT if active else TEXT)
            lbl_d.config(text=tr(lang, f"fx_{fx_id}_d"), bg=bg)

        # Colors
        _style_color_button(self.primary_btn, cfg.primary_color,
                            f"{tr(lang, 'primary_color')} • {cfg.primary_color}")
        _style_color_button(self.secondary_btn, cfg.secondary_color,
                            f"{tr(lang, 'secondary_color')} • {cfg.secondary_color}")
        _style_color_button(self.disp_color_btn, cfg.on_display_off_color, tr(lang, "btn_color"))
        if str(self.test_btn["state"]) != "disabled":
            self.test_btn.config(text=tr(lang, "btn_test"))

        # Sliders
        self.bright_var.set(cfg.brightness)
        self.bright_lbl.config(text=tr(lang, "brightness", v=cfg.brightness))
        self.speed_var.set(cfg.speed)
        self.speed_lbl.config(text=tr(lang, "speed", v=cfg.speed))

        # Power rules
        self.lbl_disp_off.config(text=tr(lang, "lbl_display_off"))
        self.lbl_sleep.config(text=tr(lang, "lbl_sleep"))
        self.lbl_lock.config(text=tr(lang, "lbl_lock"))

        d_opts = display_off_options(lang)
        s_opts = sleep_options(lang)
        l_opts = lock_options(lang)
        self.disp_off_cb.config(values=[lbl for _, lbl in d_opts])
        self.sleep_cb.config(values=[lbl for _, lbl in s_opts])
        self.lock_cb.config(values=[lbl for _, lbl in l_opts])
        self.disp_off_var.set(dict(d_opts).get(cfg.on_display_off, d_opts[0][1]))
        self.sleep_var.set(dict(s_opts).get(cfg.on_sleep, s_opts[0][1]))
        self.lock_var.set(dict(l_opts).get(cfg.on_lock, l_opts[0][1]))

        # Color profiles
        self.lbl_profile.config(text=tr(lang, "lbl_profile"))
        self.lbl_profile_new.config(text=tr(lang, "lbl_profile_new"))
        self.profile_save_btn.config(text=tr(lang, "btn_profile_save"))
        self.profile_del_btn.config(text=tr(lang, "btn_profile_delete"))
        self._refresh_profiles()

        # System options
        self.user_info_lbl.config(text=tr(lang, "active_user", user=getpass.getuser()))
        self.cb_autostart.config(text=tr(lang, "opt_autostart"))
        self.cb_tray_close.config(text=tr(lang, "opt_tray_close"))
        self.cb_start_min.config(text=tr(lang, "opt_start_min"))
        self.autostart_var.set(is_autostart_enabled())
        self.tray_close_var.set(cfg.minimize_to_tray)
        self.start_min_var.set(cfg.start_minimized)
        self.cb_debug.config(text=tr(lang, "opt_debug_log"))
        self.open_log_btn.config(text=tr(lang, "btn_open_log"))
        self.debug_var.set(cfg.debug_log)
        self.dl_warn_lbl.config(text=tr(lang, "dl_warning"))
        self.dl_warn_btn.config(text=tr(lang, "dl_open_settings"))
        self._rebuild_device_list()
        self.status_var.set(self.engine.get_status_summary())

    def _rebuild_device_list(self) -> None:
        for child in self.devices_body.winfo_children():
            child.destroy()
        self._device_vars.clear()

        lang = self.engine.config.language
        devs = self.engine.devices
        self._shown_device_keys = [device_key(i) for i in devs]
        self._update_dl_warning()
        if not devs:
            empty = tk.Label(
                self.devices_body,
                text=tr(lang, "no_devices"),
                font=("Segoe UI", 9), bg=SURFACE, fg=TEXT_MUTED, anchor="w", justify="left"
            )
            empty.pack(fill="x", pady=2)
            empty.bind("<Configure>", lambda e: e.widget.config(wraplength=max(120, e.width - 4)))
            return

        model_counts: Dict[str, int] = {}
        for info in devs:
            model_counts[legacy_device_key(info)] = model_counts.get(legacy_device_key(info), 0) + 1

        for info in devs:
            key = device_key(info)
            enabled = self.engine.is_device_enabled(key)
            var = tk.BooleanVar(value=enabled)
            self._device_vars[key] = var

            row = tk.Frame(self.devices_body, bg=SURFACE_ALT, highlightbackground=BORDER, highlightthickness=1)
            row.pack(fill="x", pady=3)

            cb = tk.Checkbutton(
                row,
                text=f"{info.product}",
                variable=var,
                font=("Segoe UI Semibold", 9),
                bg=SURFACE_ALT, fg=TEXT,
                selectcolor=SURFACE, activebackground=SURFACE_ALT, activeforeground=TEXT,
                cursor="hand2",
                command=lambda k=key, v=var: self._on_device_toggle(k, v.get()),
            )
            cb.pack(side="left", padx=(8, 6), pady=5)

            meta = f"{info.manufacturer} • {info.lamp_count} LED • {info.vendor_id:04X}:{info.product_id:04X}"
            if model_counts[legacy_device_key(info)] > 1:
                # Same model twice: show the serial (or a short id) so the rows can be told apart
                meta += f" • #{info.serial or info.uid[-6:]}"
            tk.Label(
                row, text=meta, font=("Segoe UI", 8),
                bg=SURFACE_ALT, fg=TEXT_MUTED
            ).pack(side="right", padx=10, pady=5)

    def _update_dl_warning(self) -> None:
        self._dl_checked_at = time.monotonic()
        self._dl_on = is_dynamic_lighting_on()
        show = self._dl_on and bool(self._shown_device_keys)
        if show and not self.dl_warn.winfo_manager():
            self.dl_warn.pack(fill="x", padx=14, pady=(0, 8), before=self.devices_body)
        elif not show and self.dl_warn.winfo_manager():
            self.dl_warn.pack_forget()

    def _open_lighting_settings(self) -> None:
        try:
            os.startfile("ms-settings:personalization-lighting")
        except OSError:
            pass
        self._dl_checked_at = 0.0  # re-check soon after the user comes back

    def _open_log_folder(self) -> None:
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(str(CONFIG_DIR))
        except OSError:
            pass

    def _on_debug_toggle(self) -> None:
        self.engine.update_config(debug_log=self.debug_var.get())

    def _on_device_toggle(self, key: str, enabled: bool) -> None:
        self.engine.set_device_enabled(key, enabled)
        self.status_var.set(self.engine.get_status_summary())

    def _select_effect(self, fx_id: str) -> None:
        self.engine.update_config(effect=fx_id, master_on=True)
        self._refresh_ui_from_config()

    def _on_toggle_master(self) -> None:
        self.engine.toggle_master()
        self._refresh_ui_from_config()

    def _on_toggle_language(self) -> None:
        new_lang = "en" if self.engine.config.language == "tr" else "tr"
        self.engine.update_config(language=new_lang)
        self._refresh_ui_from_config()
        self.tray.refresh_tooltip()

    def _on_rescan(self) -> None:
        self.engine.rescan_devices()
        self._refresh_ui_from_config()

    def _pick_color(self, field: str, title_key: str = "pick_primary") -> None:
        lang = self.engine.config.language
        cur = getattr(self.engine.config, field)
        chosen = open_color_picker(self.root, initial_hex=cur, title=tr(lang, title_key), lang=lang)
        if chosen:
            self._apply_color(field, chosen.upper())

    def _set_primary_color(self, hex_col: str) -> None:
        self._apply_color("primary_color", hex_col)

    def _apply_color(self, field: str, hex_col: str) -> None:
        """Save a color and make it visible right away.

        If the active effect does not use the chosen color (e.g. rainbow), switch to an
        effect that does: primary -> static color, secondary -> dual-color wave.
        """
        changes = {field: hex_col}
        effect = self.engine.config.effect
        if field == "primary_color" and effect not in PRIMARY_COLOR_EFFECTS:
            changes.update(effect="static", master_on=True)
        elif field == "secondary_color" and effect not in SECONDARY_COLOR_EFFECTS:
            changes.update(effect="dual_wave", master_on=True)
        self.engine.update_config(**changes)
        self._refresh_ui_from_config()

    def _on_brightness_change(self, val: str) -> None:
        v = int(float(val))
        self.bright_lbl.config(text=tr(self.engine.config.language, "brightness", v=v))
        self.engine.update_config(persist=False, brightness=v)
        self._schedule_save()

    def _on_speed_change(self, val: str) -> None:
        v = int(float(val))
        self.speed_lbl.config(text=tr(self.engine.config.language, "speed", v=v))
        self.engine.update_config(persist=False, speed=v)
        self._schedule_save()

    def _schedule_save(self) -> None:
        """Slider drags fire many events per second: write config.json once they settle."""
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(500, self._flush_save)

    def _flush_save(self) -> None:
        self._save_job = None
        self.engine.save_now()

    def _on_power_rule_change(self, _event=None) -> None:
        lang = self.engine.config.language
        disp_inv = {lbl: key for key, lbl in display_off_options(lang)}
        sleep_inv = {lbl: key for key, lbl in sleep_options(lang)}
        lock_inv = {lbl: key for key, lbl in lock_options(lang)}
        self.engine.update_config(
            on_display_off=disp_inv.get(self.disp_off_var.get(), "off"),
            on_sleep=sleep_inv.get(self.sleep_var.get(), "off"),
            on_lock=lock_inv.get(self.lock_var.get(), "keep"),
        )

    # --- Color profiles -------------------------------------------------
    def _refresh_profiles(self, select: Optional[str] = None) -> None:
        names = self.engine.profile_names()
        lang = self.engine.config.language
        if names:
            current = select if select in names else self.profile_var.get()
            self.profile_cb.config(values=names, state="readonly")
            self.profile_var.set(current if current in names else "")
        else:
            self.profile_cb.config(values=[], state="disabled")
            self.profile_var.set(tr(lang, "profiles_empty"))
        self._update_profile_buttons()
        if self._profile_msg_key is None:
            self.profile_msg.config(text=tr(lang, "profile_hint"))
        else:
            key, name = self._profile_msg_key
            self.profile_msg.config(text=tr(lang, key, name=name))

    def _update_profile_buttons(self) -> None:
        has_name = bool(self.profile_name_var.get().strip())
        self.profile_save_btn.config(state="normal" if has_name else "disabled")
        selected = self.profile_var.get() in self.engine.profile_names()
        self.profile_del_btn.config(state="normal" if selected else "disabled")

    def _show_profile_msg(self, key: str, name: str) -> None:
        self._profile_msg_key = (key, name)
        self.profile_msg.config(text=tr(self.engine.config.language, key, name=name))

    def _on_profile_selected(self, _event=None) -> None:
        name = self.profile_var.get()
        if self.engine.apply_profile(name):
            self._refresh_ui_from_config()
            self._show_profile_msg("profile_applied", name)
        self._update_profile_buttons()

    def _on_profile_save(self) -> None:
        name = self.profile_name_var.get().strip()
        if not name:
            self.profile_entry.focus_set()
            return
        lang = self.engine.config.language
        if name in self.engine.profile_names() and not messagebox.askyesno(
            tr(lang, "profile_overwrite_title"), tr(lang, "profile_overwrite", name=name), parent=self.root
        ):
            return
        stored = self.engine.save_profile(name)
        self.profile_name_var.set("")
        self._refresh_profiles(select=stored)
        self._show_profile_msg("profile_saved", stored)

    def _on_profile_delete(self) -> None:
        name = self.profile_var.get()
        if name not in self.engine.profile_names():
            return
        lang = self.engine.config.language
        if not messagebox.askyesno(
            tr(lang, "profile_delete_title"), tr(lang, "profile_delete", name=name), parent=self.root
        ):
            return
        self.engine.delete_profile(name)
        self.profile_var.set("")
        self._refresh_profiles()
        self._show_profile_msg("profile_deleted", name)

    def _on_test_display_off(self) -> None:
        if str(self.test_btn["state"]) == "disabled":
            return
        self.test_btn.config(state="disabled", text=tr(self.engine.config.language, "btn_testing"))
        self.engine.simulate_display_off(3.0)
        self.root.after(3100, self._end_test_display_off)

    def _end_test_display_off(self) -> None:
        self.test_btn.config(state="normal", text=tr(self.engine.config.language, "btn_test"))

    def _on_autostart_toggle(self) -> None:
        enabled = self.autostart_var.get()
        if not set_autostart(enabled):
            lang = self.engine.config.language
            self.autostart_var.set(is_autostart_enabled())
            messagebox.showerror(tr(lang, "err_autostart_title"), tr(lang, "err_autostart"), parent=self.root)
            return
        self.engine.update_config(autostart=enabled)

    def _on_sys_opt_change(self) -> None:
        self.engine.update_config(
            minimize_to_tray=self.tray_close_var.get(),
            start_minimized=self.start_min_var.get(),
        )

    def show_window(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _on_close(self) -> None:
        if self.engine.config.minimize_to_tray:
            self.root.withdraw()
        else:
            self.quit_app()

    def _flush_pending_save(self) -> None:
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
            self._flush_save()

    def quit_app(self) -> None:
        self._flush_pending_save()
        self.tray.stop()
        self.engine.stop(turn_off=False)
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()
