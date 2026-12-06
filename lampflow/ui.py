"""Modern dark-mode Windows desktop UI for LampFlow."""

import ctypes
import tkinter as tk
from tkinter import colorchooser, ttk
from typing import Dict, List

from .config import is_autostart_enabled, set_autostart
from .effects import EFFECTS, RGB, rgb_to_hex
from .engine import LampFlowEngine
from .tray import TrayIcon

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

PRESET_COLORS = [
    "#00C8FF", "#3B82F6", "#8B5CF6", "#EC4899",
    "#EF4444", "#F97316", "#FACC15", "#22C55E",
    "#14B8A6", "#FFFFFF",
]

DISPLAY_OFF_OPTIONS = [
    ("off", "Işıkları Kapat (Önerilen)"),
    ("dim", "Parlaklığı Kıs (%10)"),
    ("color", "Özel Sabit Renk"),
    ("keep", "Değiştirme"),
]

SLEEP_OPTIONS = [
    ("off", "Işıkları Kapat (Önerilen)"),
    ("keep", "Değiştirme"),
]

LOCK_OPTIONS = [
    ("keep", "Değiştirme"),
    ("off", "Işıkları Kapat"),
    ("dim", "Parlaklığı Kıs (%15)"),
]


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
        self.root.geometry("760x720")
        self.root.minsize(700, 650)
        self.root.configure(bg=BG)
        _enable_dark_titlebar(self.root)

        self.engine = LampFlowEngine(
            on_status=lambda s: self.root.after(0, self._update_status, s),
            on_preview=lambda cols: self.root.after(0, self._update_preview, cols),
        )
        self.tray = TrayIcon(
            on_open=lambda: self.root.after(0, self.show_window),
            on_toggle=lambda: self.root.after(0, self._on_toggle_master),
            on_exit=lambda: self.root.after(0, self.quit_app),
            is_on_fn=lambda: self.engine.config.master_on,
        )

        self._effect_cards: Dict[str, tk.Frame] = {}
        self._effect_labels: Dict[str, tuple] = {}
        self._preview_rects: List[int] = []

        self._setup_styles()
        self._build_ui()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.engine.start()
        self.tray.start()
        self._refresh_ui_from_config()

        if start_minimized or self.engine.config.start_minimized:
            self.root.withdraw()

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

    def _build_ui(self) -> None:
        # Scrollable main container
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True, padx=18, pady=14)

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

        # --- EFFECTS GRID ---
        fx_card = self._make_section(outer, "Aydınlatma Efektleri")
        grid = tk.Frame(fx_card, bg=SURFACE)
        grid.pack(fill="x", padx=12, pady=(0, 12))
        for col in range(3):
            grid.columnconfigure(col, weight=1, uniform="fx")

        for idx, (fx_id, title, desc, _per_led) in enumerate(EFFECTS):
            r, c = divmod(idx, 3)
            card = tk.Frame(
                grid, bg=SURFACE_ALT, highlightbackground=BORDER, highlightthickness=1,
                cursor="hand2"
            )
            card.grid(row=r, column=c, sticky="nsew", padx=4, pady=4)

            lbl_t = tk.Label(card, text=title, font=("Segoe UI Semibold", 9),
                             bg=SURFACE_ALT, fg=TEXT, anchor="w")
            lbl_t.pack(fill="x", padx=10, pady=(7, 1))
            lbl_d = tk.Label(card, text=desc, font=("Segoe UI", 8),
                             bg=SURFACE_ALT, fg=TEXT_MUTED, anchor="w")
            lbl_d.pack(fill="x", padx=10, pady=(0, 7))

            for w in (card, lbl_t, lbl_d):
                w.bind("<Button-1>", lambda _e, fid=fx_id: self._select_effect(fid))

            self._effect_cards[fx_id] = card
            self._effect_labels[fx_id] = (lbl_t, lbl_d)

        # --- COLORS & SLIDERS ---
        ctrl_card = self._make_section(outer, "Renk, Parlaklık ve Hız")
        ctrl_body = tk.Frame(ctrl_card, bg=SURFACE)
        ctrl_body.pack(fill="x", padx=14, pady=(0, 12))

        # Colors row
        color_row = tk.Frame(ctrl_body, bg=SURFACE)
        color_row.pack(fill="x", pady=(0, 10))

        self.primary_btn = tk.Button(
            color_row, text="Ana Renk", font=("Segoe UI Semibold", 9),
            bg="#00C8FF", fg="#0B0F17", bd=0, padx=12, pady=5, cursor="hand2",
            command=lambda: self._pick_color("primary_color")
        )
        self.primary_btn.pack(side="left", padx=(0, 8))

        self.secondary_btn = tk.Button(
            color_row, text="İkincil Renk", font=("Segoe UI Semibold", 9),
            bg="#9B30FF", fg="#FFFFFF", bd=0, padx=12, pady=5, cursor="hand2",
            command=lambda: self._pick_color("secondary_color")
        )
        self.secondary_btn.pack(side="left", padx=(0, 14))

        for hex_col in PRESET_COLORS:
            sw = tk.Button(
                color_row, bg=hex_col, activebackground=hex_col,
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
        pwr_card = self._make_section(outer, "Güç ve Ekran Kuralları")
        pwr_body = tk.Frame(pwr_card, bg=SURFACE)
        pwr_body.pack(fill="x", padx=14, pady=(0, 12))
        pwr_body.columnconfigure(1, weight=1)

        # Display off rule
        tk.Label(pwr_body, text="Ekran kapandığında:", font=("Segoe UI", 9),
                 bg=SURFACE, fg=TEXT).grid(row=0, column=0, sticky="w", pady=4, padx=(0, 12))
        self.disp_off_var = tk.StringVar()
        self.disp_off_cb = ttk.Combobox(
            pwr_body, textvariable=self.disp_off_var, state="readonly",
            values=[lbl for _, lbl in DISPLAY_OFF_OPTIONS]
        )
        self.disp_off_cb.grid(row=0, column=1, sticky="ew", pady=4)
        self.disp_off_cb.bind("<<ComboboxSelected>>", self._on_power_rule_change)

        self.disp_color_btn = tk.Button(
            pwr_body, text="Renk", font=("Segoe UI", 8),
            bg="#1A0033", fg=TEXT, bd=0, padx=10, pady=4, cursor="hand2",
            command=lambda: self._pick_color("on_display_off_color")
        )
        self.disp_color_btn.grid(row=0, column=2, padx=(8, 0), pady=4)

        self.test_btn = tk.Button(
            pwr_body, text="Test Et (3 sn)", font=("Segoe UI", 9),
            bg=SURFACE_ALT, fg=ACCENT, activebackground=BORDER, activeforeground=ACCENT,
            bd=0, padx=12, pady=5, cursor="hand2", command=self._on_test_display_off
        )
        self.test_btn.grid(row=0, column=3, padx=(8, 0), pady=4)

        # Sleep rule
        tk.Label(pwr_body, text="Uyku moduna geçince:", font=("Segoe UI", 9),
                 bg=SURFACE, fg=TEXT).grid(row=1, column=0, sticky="w", pady=4, padx=(0, 12))
        self.sleep_var = tk.StringVar()
        self.sleep_cb = ttk.Combobox(
            pwr_body, textvariable=self.sleep_var, state="readonly",
            values=[lbl for _, lbl in SLEEP_OPTIONS]
        )
        self.sleep_cb.grid(row=1, column=1, sticky="ew", pady=4)
        self.sleep_cb.bind("<<ComboboxSelected>>", self._on_power_rule_change)

        # Lock screen rule
        tk.Label(pwr_body, text="Kilit ekranında (Win+L):", font=("Segoe UI", 9),
                 bg=SURFACE, fg=TEXT).grid(row=2, column=0, sticky="w", pady=4, padx=(0, 12))
        self.lock_var = tk.StringVar()
        self.lock_cb = ttk.Combobox(
            pwr_body, textvariable=self.lock_var, state="readonly",
            values=[lbl for _, lbl in LOCK_OPTIONS]
        )
        self.lock_cb.grid(row=2, column=1, sticky="ew", pady=4)
        self.lock_cb.bind("<<ComboboxSelected>>", self._on_power_rule_change)

        # --- SYSTEM OPTIONS ---
        sys_card = self._make_section(outer, "Sistem Ayarları")
        sys_body = tk.Frame(sys_card, bg=SURFACE)
        sys_body.pack(fill="x", padx=14, pady=(0, 10))

        self.autostart_var = tk.BooleanVar(value=is_autostart_enabled())
        self.tray_close_var = tk.BooleanVar(value=True)
        self.start_min_var = tk.BooleanVar(value=False)

        for var, label, cmd in [
            (self.autostart_var, "Windows başlangıcında otomatik başlat", self._on_autostart_toggle),
            (self.tray_close_var, "Pencereyi kapatınca sistem tepsisine gizle", self._on_sys_opt_change),
            (self.start_min_var, "Küçültülmüş (tepside) başlat", self._on_sys_opt_change),
        ]:
            tk.Checkbutton(
                sys_body, text=label, variable=var, command=cmd,
                font=("Segoe UI", 9), bg=SURFACE, fg=TEXT,
                selectcolor=SURFACE_ALT, activebackground=SURFACE, activeforeground=TEXT,
                cursor="hand2"
            ).pack(side="left", padx=(0, 14))

    def _make_section(self, parent: tk.Widget, title: str) -> tk.Frame:
        card = tk.Frame(parent, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="x", pady=(0, 10))
        tk.Label(
            card, text=title, font=("Segoe UI Semibold", 10),
            bg=SURFACE, fg=ACCENT, anchor="w"
        ).pack(fill="x", padx=14, pady=(10, 8))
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

    def _refresh_ui_from_config(self) -> None:
        cfg = self.engine.config

        # Master button
        if cfg.master_on:
            self.master_btn.config(text="● AÇIK", bg=SUCCESS, activebackground=SUCCESS)
        else:
            self.master_btn.config(text="○ KAPALI", bg=DANGER, activebackground=DANGER)

        # Effect highlight
        for fx_id, card in self._effect_cards.items():
            active = (fx_id == cfg.effect)
            bg = SURFACE_ACTIVE if active else SURFACE_ALT
            border = ACCENT if active else BORDER
            card.config(bg=bg, highlightbackground=border)
            lbl_t, lbl_d = self._effect_labels[fx_id]
            lbl_t.config(bg=bg, fg=ACCENT if active else TEXT)
            lbl_d.config(bg=bg)

        # Colors
        self.primary_btn.config(bg=cfg.primary_color)
        self.secondary_btn.config(bg=cfg.secondary_color)
        self.disp_color_btn.config(bg=cfg.on_display_off_color)

        # Sliders
        self.bright_var.set(cfg.brightness)
        self.bright_lbl.config(text=f"Parlaklık: %{cfg.brightness}")
        self.speed_var.set(cfg.speed)
        self.speed_lbl.config(text=f"Efekt Hızı: %{cfg.speed}")

        # Power rules
        disp_map = dict(DISPLAY_OFF_OPTIONS)
        sleep_map = dict(SLEEP_OPTIONS)
        lock_map = dict(LOCK_OPTIONS)
        self.disp_off_var.set(disp_map.get(cfg.on_display_off, DISPLAY_OFF_OPTIONS[0][1]))
        self.sleep_var.set(sleep_map.get(cfg.on_sleep, SLEEP_OPTIONS[0][1]))
        self.lock_var.set(lock_map.get(cfg.on_lock, LOCK_OPTIONS[0][1]))

        # System options
        self.autostart_var.set(is_autostart_enabled())
        self.tray_close_var.set(cfg.minimize_to_tray)
        self.start_min_var.set(cfg.start_minimized)
        self.status_var.set(self.engine.get_status_summary())

    def _select_effect(self, fx_id: str) -> None:
        self.engine.update_config(effect=fx_id, master_on=True)
        self._refresh_ui_from_config()

    def _on_toggle_master(self) -> None:
        self.engine.toggle_master()
        self._refresh_ui_from_config()

    def _on_rescan(self) -> None:
        self.engine.rescan_devices()
        self._refresh_ui_from_config()

    def _pick_color(self, field: str) -> None:
        cur = getattr(self.engine.config, field)
        chosen = colorchooser.askcolor(color=cur, title="Renk Seç", parent=self.root)
        if chosen and chosen[1]:
            self.engine.update_config(**{field: chosen[1].upper()})
            self._refresh_ui_from_config()

    def _set_primary_color(self, hex_col: str) -> None:
        self.engine.update_config(primary_color=hex_col)
        self._refresh_ui_from_config()

    def _on_brightness_change(self, val: str) -> None:
        v = int(float(val))
        self.bright_lbl.config(text=f"Parlaklık: %{v}")
        self.engine.update_config(brightness=v)

    def _on_speed_change(self, val: str) -> None:
        v = int(float(val))
        self.speed_lbl.config(text=f"Efekt Hızı: %{v}")
        self.engine.update_config(speed=v)

    def _on_power_rule_change(self, _event=None) -> None:
        disp_inv = {lbl: key for key, lbl in DISPLAY_OFF_OPTIONS}
        sleep_inv = {lbl: key for key, lbl in SLEEP_OPTIONS}
        lock_inv = {lbl: key for key, lbl in LOCK_OPTIONS}
        self.engine.update_config(
            on_display_off=disp_inv.get(self.disp_off_var.get(), "off"),
            on_sleep=sleep_inv.get(self.sleep_var.get(), "off"),
            on_lock=lock_inv.get(self.lock_var.get(), "keep"),
        )

    def _on_test_display_off(self) -> None:
        self.engine.simulate_display_off(3.0)

    def _on_autostart_toggle(self) -> None:
        enabled = self.autostart_var.get()
        set_autostart(enabled)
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

    def quit_app(self) -> None:
        self.tray.stop()
        self.engine.stop(turn_off=False)
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()
