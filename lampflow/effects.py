"""RGB effect generators and zero-dependency Win32 screen Ambilight sampler."""

import colorsys
import ctypes
from ctypes import wintypes
import math
import time
from typing import List, Tuple

RGB = Tuple[int, int, int]

EFFECTS = [
    ("rainbow_wave", "Gökkuşağı Dalga", "Akıcı çok renkli dalga", True),
    ("aurora", "Kutup Işıkları", "Turkuaz, yeşil ve mor geçişler", True),
    ("dual_wave", "Çift Renk Dalga", "Ana ve ikincil renk dalgası", True),
    ("fire", "Ateş / Şömine", "Sıcak titreyen alev efekti", True),
    ("breathing", "Nefes Alma", "Yumuşak parlayıp sönme", False),
    ("spectrum", "Renk Döngüsü", "Tüm fanlarda yumuşak renk geçişi", False),
    ("static", "Sabit Renk", "Tek renk sabit aydınlatma", False),
    ("ambilight", "Ekran Rengi (Ambilight)", "Ekrandaki hakim renge canlı uyum", False),
    ("off", "Kapalı", "Tüm LED'leri söndür", False),
]


def hex_to_rgb(hex_color: str) -> RGB:
    s = hex_color.strip().lstrip("#")
    if len(s) != 6:
        return (0, 200, 255)
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return (0, 200, 255)


def rgb_to_hex(rgb: RGB) -> str:
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def scale_rgb(rgb: RGB, factor: float) -> RGB:
    f = max(0.0, min(1.0, factor))
    return (
        int(round(rgb[0] * f)),
        int(round(rgb[1] * f)),
        int(round(rgb[2] * f)),
    )


def perceptual_scale(x: float) -> float:
    """Gamma-like perceptual curve so LED fades look smooth to the human eye."""
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def lerp_rgb(a: RGB, b: RGB, t: float) -> RGB:
    t = max(0.0, min(1.0, t))
    return (
        int(round(a[0] + (b[0] - a[0]) * t)),
        int(round(a[1] + (b[1] - a[1]) * t)),
        int(round(a[2] + (b[2] - a[2]) * t)),
    )


def hsv_to_rgb255(h: float, s: float, v: float) -> RGB:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


# --- Zero-dependency Win32 GDI Ambilight Sampler ---
user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
SM_CXSCREEN = 0
SM_CYSCREEN = 1
SRCCOPY = 0x00CC0020
HALFTONE = 4
BI_RGB = 0
DIB_RGB_COLORS = 0


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


class ScreenColorSampler:
    """Fast 16x9 downsampled average screen color via GDI StretchBlt."""

    def __init__(self):
        self._w = 16
        self._h = 9
        self._smooth: Tuple[float, float, float] = (0.0, 120.0, 255.0)
        self._target: Tuple[float, float, float] = self._smooth
        self._last_capture = 0.0
        self._buf = (ctypes.c_ubyte * (self._w * self._h * 4))()
        self._bmi = BITMAPINFO()
        self._bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        self._bmi.bmiHeader.biWidth = self._w
        self._bmi.bmiHeader.biHeight = -self._h
        self._bmi.bmiHeader.biPlanes = 1
        self._bmi.bmiHeader.biBitCount = 32
        self._bmi.bmiHeader.biCompression = BI_RGB

    # A full-screen capture takes ~20+ ms, longer than one 50 FPS frame: capture at
    # ~15 Hz and keep easing toward the last captured color on the frames in between.
    CAPTURE_INTERVAL_S = 0.066

    def sample(self) -> RGB:
        now = time.perf_counter()
        if now - self._last_capture >= self.CAPTURE_INTERVAL_S:
            self._last_capture = now
            target = self._capture()
            if target is not None:
                self._target = target
        alpha = 0.14
        sr, sg, sb = self._smooth
        tr, tg, tb = self._target
        self._smooth = (sr + (tr - sr) * alpha, sg + (tg - sg) * alpha, sb + (tb - sb) * alpha)
        return (int(self._smooth[0]), int(self._smooth[1]), int(self._smooth[2]))

    def _capture(self):
        """Average screen color (saturation-boosted), or None if the capture failed."""
        try:
            sw = user32.GetSystemMetrics(SM_CXSCREEN)
            sh = user32.GetSystemMetrics(SM_CYSCREEN)
            if sw <= 0 or sh <= 0:
                return None

            hdc_screen = user32.GetDC(0)
            hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
            hbm = gdi32.CreateCompatibleBitmap(hdc_screen, self._w, self._h)
            old = gdi32.SelectObject(hdc_mem, hbm)
            gdi32.SetStretchBltMode(hdc_mem, HALFTONE)
            gdi32.StretchBlt(hdc_mem, 0, 0, self._w, self._h, hdc_screen, 0, 0, sw, sh, SRCCOPY)
            gdi32.GetDIBits(hdc_mem, hbm, 0, self._h, self._buf, ctypes.byref(self._bmi), DIB_RGB_COLORS)
            gdi32.SelectObject(hdc_mem, old)
            gdi32.DeleteObject(hbm)
            gdi32.DeleteDC(hdc_mem)
            user32.ReleaseDC(0, hdc_screen)

            raw = bytes(self._buf)
            r_sum = g_sum = b_sum = 0
            pixels = self._w * self._h
            for i in range(0, len(raw), 4):
                b_sum += raw[i]
                g_sum += raw[i + 1]
                r_sum += raw[i + 2]

            r_avg = r_sum / pixels
            g_avg = g_sum / pixels
            b_avg = b_sum / pixels

            # Boost saturation slightly so Ambilight looks vivid on fans
            h, s, v = colorsys.rgb_to_hsv(r_avg / 255.0, g_avg / 255.0, b_avg / 255.0)
            s = min(1.0, s * 1.35)
            v = min(1.0, v * 1.15)
            tr, tg, tb = colorsys.hsv_to_rgb(h, s, v)
            return (tr * 255.0, tg * 255.0, tb * 255.0)
        except Exception:
            return None


class EffectRenderer:
    def __init__(self):
        self._ambilight = ScreenColorSampler()

    def is_per_led(self, effect: str) -> bool:
        return effect in ("rainbow_wave", "aurora", "dual_wave", "fire")

    def render_uniform(
        self, effect: str, t: float, primary: RGB, secondary: RGB, brightness: float, speed: float
    ) -> RGB:
        spd = 0.15 + (speed / 100.0) * 1.65
        if effect == "off":
            return (0, 0, 0)
        if effect == "static":
            return scale_rgb(primary, brightness)
        if effect == "breathing":
            # Smooth breathing curve. The floor stays above the darkest levels, where
            # 8-bit color steps are large and the fade looked choppy / "frozen".
            raw = 0.5 - 0.5 * math.cos(t * spd * 1.55)
            wave = 0.12 + 0.88 * (raw ** 1.5)
            return scale_rgb(primary, brightness * wave)
        if effect == "spectrum":
            hue = (t * spd * 0.08) % 1.0
            return hsv_to_rgb255(hue, 1.0, brightness)
        if effect == "ambilight":
            return scale_rgb(self._ambilight.sample(), brightness)
        return scale_rgb(primary, brightness)

    def render_per_led(
        self, effect: str, count: int, t: float, primary: RGB, secondary: RGB, brightness: float, speed: float
    ) -> List[RGB]:
        spd = 0.15 + (speed / 100.0) * 1.65
        out: List[RGB] = []
        # Repeat pattern cleanly across fan strips (~24 LEDs per spatial cycle)
        cycle = 24.0

        if effect == "rainbow_wave":
            phase = t * spd * 0.28
            for i in range(count):
                hue = ((i / cycle) - phase) % 1.0
                out.append(hsv_to_rgb255(hue, 1.0, brightness))
            return out

        if effect == "aurora":
            c1 = (0, 255, 160)   # aurora green/cyan
            c2 = (0, 170, 255)   # arctic blue
            c3 = (155, 45, 255)  # violet
            for i in range(count):
                w1 = perceptual_scale(0.5 + 0.5 * math.sin(i * 0.22 - t * spd * 1.05))
                w2 = perceptual_scale(0.5 + 0.5 * math.sin(i * 0.12 + t * spd * 0.65 + 1.5))
                col = lerp_rgb(lerp_rgb(c1, c2, w1), c3, w2 * 0.65)
                out.append(scale_rgb(col, brightness))
            return out

        if effect == "dual_wave":
            for i in range(count):
                w = perceptual_scale(0.5 + 0.5 * math.sin((i / cycle) * math.tau - t * spd * 1.75))
                out.append(scale_rgb(lerp_rgb(primary, secondary, w), brightness))
            return out

        if effect == "fire":
            for i in range(count):
                flicker = (
                    0.58
                    + 0.24 * math.sin(i * 0.65 + t * spd * 3.2)
                    + 0.18 * math.sin(i * 1.15 - t * spd * 5.1)
                )
                flicker = max(0.18, min(1.0, flicker))
                r = int(round(255 * flicker * brightness))
                g = int(round((95 * (flicker ** 1.7)) * brightness))
                b = int(round((12 * (flicker ** 3.0)) * brightness))
                out.append((r, g, b))
            return out

        # Fallback uniform fill
        u = self.render_uniform(effect, t, primary, secondary, brightness, speed)
        return [u] * count
