"""Zero-dependency custom dark-mode HSV + RGB + HEX color picker dialog."""

import colorsys
import ctypes
import tkinter as tk
from tkinter import ttk
from typing import Optional

from .effects import hex_to_rgb, rgb_to_hex
from .i18n import tr

BG = "#0F1117"
SURFACE = "#171B24"
SURFACE_ALT = "#1F2533"
BORDER = "#2A3244"
ACCENT = "#00C8FF"
TEXT = "#F1F5F9"
TEXT_MUTED = "#94A3B8"


def _dark_titlebar(win: tk.Toplevel) -> None:
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        val = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


class ColorPickerDialog(tk.Toplevel):
    """Interactive 2D SV + Hue bar + RGB sliders + HEX input color picker."""

    SV_SIZE = 200
    HUE_W = 24

    def __init__(self, parent: tk.Widget, initial_hex: str = "#00C8FF",
                 title: str = "Özel Renk Seç", lang: str = "tr"):
        super().__init__(parent)
        self._lang = lang
        self.title(title)
        self.configure(bg=BG)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        _dark_titlebar(self)

        self.result: Optional[str] = None
        self._initial_hex = initial_hex.upper()

        r, g, b = hex_to_rgb(self._initial_hex)
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        self._h = h
        self._s = s
        self._v = v
        self._updating = False

        self._sv_img = tk.PhotoImage(width=self.SV_SIZE, height=self.SV_SIZE)
        self._hue_img = tk.PhotoImage(width=self.HUE_W, height=self.SV_SIZE)

        self._build_ui()
        self._render_hue_bar()
        self._render_sv_box()
        self._sync_fields()

        # Center over parent
        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(0, px)}+{max(0, py)}")

        self.bind("<Escape>", lambda _e: self._cancel())
        self.bind("<Return>", lambda _e: self._apply())

    def _build_ui(self) -> None:
        body = tk.Frame(self, bg=BG)
        body.pack(padx=16, pady=14)

        # Top area: SV canvas + Hue bar
        top = tk.Frame(body, bg=BG)
        top.pack(fill="x")

        self._sv_canvas = tk.Canvas(
            top, width=self.SV_SIZE, height=self.SV_SIZE,
            bg=SURFACE, highlightthickness=1, highlightbackground=BORDER, cursor="crosshair"
        )
        self._sv_canvas.pack(side="left", padx=(0, 10))
        self._sv_canvas.create_image(0, 0, anchor="nw", image=self._sv_img)
        self._sv_cursor = self._sv_canvas.create_oval(0, 0, 10, 10, outline="#FFFFFF", width=2)
        self._sv_canvas.bind("<Button-1>", self._on_sv_drag)
        self._sv_canvas.bind("<B1-Motion>", self._on_sv_drag)

        self._hue_canvas = tk.Canvas(
            top, width=self.HUE_W, height=self.SV_SIZE,
            bg=SURFACE, highlightthickness=1, highlightbackground=BORDER, cursor="sb_v_double_arrow"
        )
        self._hue_canvas.pack(side="left", padx=(0, 14))
        self._hue_canvas.create_image(0, 0, anchor="nw", image=self._hue_img)
        self._hue_cursor = self._hue_canvas.create_rectangle(
            0, 0, self.HUE_W, 4, outline="#FFFFFF", width=2
        )
        self._hue_canvas.bind("<Button-1>", self._on_hue_drag)
        self._hue_canvas.bind("<B1-Motion>", self._on_hue_drag)

        # Right side: Preview + RGB sliders + HEX
        right = tk.Frame(top, bg=BG)
        right.pack(side="left", fill="y")

        # Preview (Old vs New)
        prev_row = tk.Frame(right, bg=BG)
        prev_row.pack(fill="x", pady=(0, 10))
        tk.Label(prev_row, text=tr(self._lang, "picker_prev_new"), font=("Segoe UI", 8), bg=BG, fg=TEXT_MUTED).pack(anchor="w")
        swatch_box = tk.Frame(prev_row, bg=BORDER, padx=1, pady=1)
        swatch_box.pack(fill="x", pady=(3, 0))
        self._old_swatch = tk.Frame(swatch_box, bg=self._initial_hex, height=28, width=75)
        self._old_swatch.pack(side="left", fill="x", expand=True)
        self._new_swatch = tk.Frame(swatch_box, bg=self._initial_hex, height=28, width=75)
        self._new_swatch.pack(side="left", fill="x", expand=True)

        # RGB sliders
        self._r_var = tk.IntVar()
        self._g_var = tk.IntVar()
        self._b_var = tk.IntVar()
        self._rgb_labels = {}
        for key, label, var in [
            ("R", tr(self._lang, "picker_r"), self._r_var),
            ("G", tr(self._lang, "picker_g"), self._g_var),
            ("B", tr(self._lang, "picker_b"), self._b_var),
        ]:
            hdr = tk.Frame(right, bg=BG)
            hdr.pack(fill="x")
            tk.Label(hdr, text=label, font=("Segoe UI", 8), bg=BG, fg=TEXT_MUTED).pack(side="left")
            val_lbl = tk.Label(hdr, text="0", font=("Segoe UI Semibold", 8), bg=BG, fg=TEXT)
            val_lbl.pack(side="right")
            self._rgb_labels[key] = val_lbl
            ttk.Scale(
                right, from_=0, to=255, orient="horizontal", style="Dark.Horizontal.TScale",
                variable=var, command=self._on_rgb_slider
            ).pack(fill="x", pady=(0, 5))

        # HEX input
        hex_row = tk.Frame(right, bg=BG)
        hex_row.pack(fill="x", pady=(4, 0))
        tk.Label(hex_row, text="HEX:", font=("Segoe UI Semibold", 9), bg=BG, fg=TEXT).pack(side="left", padx=(0, 6))
        self._hex_var = tk.StringVar(value=self._initial_hex)
        self._hex_entry = tk.Entry(
            hex_row, textvariable=self._hex_var, width=10,
            font=("Consolas", 10), bg=SURFACE_ALT, fg=TEXT,
            insertbackground=TEXT, relief="flat", highlightthickness=1, highlightbackground=BORDER
        )
        self._hex_entry.pack(side="left", ipady=3)
        self._hex_entry.bind("<KeyRelease>", self._on_hex_typed)

        # Bottom buttons
        btns = tk.Frame(body, bg=BG)
        btns.pack(fill="x", pady=(14, 0))
        tk.Button(
            btns, text=tr(self._lang, "picker_cancel"), font=("Segoe UI", 9),
            bg=SURFACE_ALT, fg=TEXT, activebackground=BORDER, activeforeground=TEXT,
            bd=0, padx=16, pady=6, cursor="hand2", command=self._cancel
        ).pack(side="right", padx=(8, 0))
        tk.Button(
            btns, text=tr(self._lang, "picker_apply"), font=("Segoe UI Semibold", 9),
            bg=ACCENT, fg="#0B0F17", activebackground="#26D4FF", activeforeground="#0B0F17",
            bd=0, padx=18, pady=6, cursor="hand2", command=self._apply
        ).pack(side="right")

    def _render_hue_bar(self) -> None:
        rows = []
        for y in range(self.SV_SIZE):
            hue = y / max(1, self.SV_SIZE - 1)
            r, g, b = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
            hx = f"#{int(r * 255):02X}{int(g * 255):02X}{int(b * 255):02X}"
            rows.append("{" + " ".join([hx] * self.HUE_W) + "}")
        self._hue_img.put(" ".join(rows))

    def _render_sv_box(self) -> None:
        # Render at 50x50 logical grid expanded by 4x? Put full 200x200 in 4-pixel blocks for instant speed!
        step = 4
        n = self.SV_SIZE // step
        hr, hg, hb = colorsys.hsv_to_rgb(self._h, 1.0, 1.0)
        rows = []
        for gy in range(n):
            v = 1.0 - (gy / max(1, n - 1))
            row_colors = []
            for gx in range(n):
                s = gx / max(1, n - 1)
                r = int((1.0 - s + s * hr) * v * 255)
                g = int((1.0 - s + s * hg) * v * 255)
                b = int((1.0 - s + s * hb) * v * 255)
                hx = f"#{r:02X}{g:02X}{b:02X}"
                row_colors.extend([hx] * step)
            row_str = "{" + " ".join(row_colors) + "}"
            rows.extend([row_str] * step)
        self._sv_img.put(" ".join(rows))

    def _current_rgb(self):
        r, g, b = colorsys.hsv_to_rgb(self._h, self._s, self._v)
        return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))

    def _sync_fields(self, update_hex: bool = True) -> None:
        self._updating = True
        r, g, b = self._current_rgb()
        hx = rgb_to_hex((r, g, b))

        self._new_swatch.config(bg=hx)
        self._r_var.set(r)
        self._g_var.set(g)
        self._b_var.set(b)
        self._rgb_labels["R"].config(text=str(r))
        self._rgb_labels["G"].config(text=str(g))
        self._rgb_labels["B"].config(text=str(b))
        if update_hex:
            self._hex_var.set(hx)

        cx = int(self._s * (self.SV_SIZE - 1))
        cy = int((1.0 - self._v) * (self.SV_SIZE - 1))
        self._sv_canvas.coords(self._sv_cursor, cx - 5, cy - 5, cx + 5, cy + 5)

        hy = int(self._h * (self.SV_SIZE - 1))
        self._hue_canvas.coords(self._hue_cursor, 0, hy - 2, self.HUE_W, hy + 2)
        self._updating = False

    def _on_sv_drag(self, event) -> None:
        self._s = max(0.0, min(1.0, event.x / max(1, self.SV_SIZE - 1)))
        self._v = max(0.0, min(1.0, 1.0 - (event.y / max(1, self.SV_SIZE - 1))))
        self._sync_fields()

    def _on_hue_drag(self, event) -> None:
        self._h = max(0.0, min(1.0, event.y / max(1, self.SV_SIZE - 1)))
        self._render_sv_box()
        self._sync_fields()

    def _on_rgb_slider(self, _val=None) -> None:
        if self._updating:
            return
        r, g, b = self._r_var.get(), self._g_var.get(), self._b_var.get()
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        hue_changed = abs(h - self._h) > 0.002
        self._h, self._s, self._v = h, s, v
        if hue_changed:
            self._render_sv_box()
        self._sync_fields()

    def _on_hex_typed(self, _event=None) -> None:
        if self._updating:
            return
        raw = self._hex_var.get().strip().lstrip("#")
        if len(raw) != 6:
            return
        try:
            r, g, b = int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
        except ValueError:
            return
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        self._h, self._s, self._v = h, s, v
        self._render_sv_box()
        self._sync_fields(update_hex=False)

    def _apply(self) -> None:
        self.result = rgb_to_hex(self._current_rgb())
        self.destroy()

    def _cancel(self) -> None:
        self.result = None
        self.destroy()


def open_color_picker(
    parent: tk.Widget, initial_hex: str, title: str = "Özel Renk Seç", lang: str = "tr"
) -> Optional[str]:
    dlg = ColorPickerDialog(parent, initial_hex=initial_hex, title=title, lang=lang)
    parent.wait_window(dlg)
    return dlg.result
