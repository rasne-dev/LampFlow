"""Bilingual (Turkish / English) localization strings for LampFlow."""

import locale
from typing import Dict, List, Tuple


def detect_default_lang() -> str:
    try:
        loc = locale.getlocale()[0] or ""
        if loc.lower().startswith("tr"):
            return "tr"
    except Exception:
        pass
    return "en"


STRINGS: Dict[str, Dict[str, str]] = {
    "tr": {
        "window_title": "LampFlow — RGB Kontrolcü",
        "tray_tooltip": "LampFlow — RGB Kontrolcü",
        "scanning": "Cihaz taranıyor...",
        "refresh": "Yenile",
        "master_on": "● AÇIK",
        "master_off": "○ KAPALI",
        "sec_devices": "Desteklenen Cihazlar (HID LampArray)",
        "sec_effects": "Aydınlatma Efektleri",
        "sec_controls": "Renk, Parlaklık ve Hız",
        "sec_power": "Güç ve Ekran Kuralları",
        "sec_system": "Sistem Ayarları",
        "no_devices": "Desteklenen HID LampArray cihazı bulunamadı. 'Yenile' ile tekrar tarayabilirsin.",
        "primary_color": "Ana Renk",
        "secondary_color": "İkincil",
        "pick_primary": "Ana Renk Seç",
        "pick_secondary": "İkincil Renk Seç",
        "pick_disp_off": "Ekran Kapalı Rengi Seç",
        "brightness": "Parlaklık: %{v}",
        "speed": "Efekt Hızı: %{v}",
        "lbl_display_off": "Ekran kapandığında:",
        "lbl_sleep": "Uyku moduna geçince:",
        "lbl_lock": "Kilit ekranında (Win+L):",
        "btn_color": "Renk",
        "btn_test": "Test Et (3 sn)",
        "btn_testing": "Test ediliyor...",
        "err_autostart_title": "Otomatik başlatma",
        "err_autostart": "Otomatik başlatma ayarı değiştirilemedi. Windows kayıt defterine yazma izni engellenmiş olabilir; uygulamayı yeniden başlatıp tekrar deneyin.",
        "active_user": "Aktif Windows Kullanıcısı: {user}  (Ayarlar ve otomatik başlatma bu kullanıcıya özeldir)",
        "opt_autostart": "Windows başlangıcında otomatik başlat",
        "opt_tray_close": "Pencereyi kapatınca sistem tepsisine gizle",
        "opt_start_min": "Küçültülmüş (tepside) başlat",
        "tray_open": "LampFlow'u Aç",
        "tray_turn_off": "Işıkları Kapat",
        "tray_turn_on": "Işıkları Aç",
        "tray_exit": "Çıkış",
        "picker_prev_new": "Önceki / Yeni",
        "picker_r": "Kırmızı (R)",
        "picker_g": "Yeşil (G)",
        "picker_b": "Mavi (B)",
        "picker_apply": "Uygula",
        "picker_cancel": "İptal",
        "state_active": "Aktif",
        "state_display_off": "Ekran Kapalı",
        "state_sleep": "Uyku Modu",
        "state_lock": "Kilit Ekranı",
        "state_other_user": "Başka Kullanıcı Aktif",
        "status_none": "LampArray cihaz bulunamadı",
        "status_all_disabled": "{total} cihaz bulundu (tümü devre dışı) • {state}",
        "status_multi": "{active}/{total} cihaz aktif • {leds} LED • {state}",
        "disp_off": "Işıkları Kapat (Önerilen)",
        "disp_dim": "Parlaklığı Kıs (%10)",
        "disp_color": "Özel Sabit Renk",
        "disp_keep": "Değiştirme",
        "sleep_off": "Işıkları Kapat (Önerilen)",
        "sleep_keep": "Değiştirme",
        "lock_keep": "Değiştirme",
        "lock_off": "Işıkları Kapat",
        "lock_dim": "Parlaklığı Kıs (%15)",
        "fx_rainbow_wave_t": "Gökkuşağı Dalga",
        "fx_rainbow_wave_d": "Akıcı çok renkli dalga",
        "fx_aurora_t": "Kutup Işıkları",
        "fx_aurora_d": "Turkuaz, yeşil ve mor geçişler",
        "fx_dual_wave_t": "Çift Renk Dalga",
        "fx_dual_wave_d": "Ana ve ikincil renk dalgası",
        "fx_fire_t": "Ateş / Şömine",
        "fx_fire_d": "Sıcak titreyen alev efekti",
        "fx_breathing_t": "Nefes Alma",
        "fx_breathing_d": "Yumuşak parlayıp sönme",
        "fx_spectrum_t": "Renk Döngüsü",
        "fx_spectrum_d": "Tüm fanlarda yumuşak renk geçişi",
        "fx_static_t": "Sabit Renk",
        "fx_static_d": "Tek renk sabit aydınlatma",
        "fx_ambilight_t": "Ekran Rengi (Ambilight)",
        "fx_ambilight_d": "Ekrandaki hakim renge canlı uyum",
        "fx_off_t": "Kapalı",
        "fx_off_d": "Tüm LED'leri söndür",
    },
    "en": {
        "window_title": "LampFlow — RGB Controller",
        "tray_tooltip": "LampFlow — RGB Controller",
        "scanning": "Scanning devices...",
        "refresh": "Refresh",
        "master_on": "● ON",
        "master_off": "○ OFF",
        "sec_devices": "Supported Devices (HID LampArray)",
        "sec_effects": "Lighting Effects",
        "sec_controls": "Color, Brightness & Speed",
        "sec_power": "Power & Display Rules",
        "sec_system": "System Settings",
        "no_devices": "No HID LampArray devices found. Click 'Refresh' to scan again.",
        "primary_color": "Primary",
        "secondary_color": "Secondary",
        "pick_primary": "Pick Primary Color",
        "pick_secondary": "Pick Secondary Color",
        "pick_disp_off": "Pick Display-Off Color",
        "brightness": "Brightness: {v}%",
        "speed": "Effect Speed: {v}%",
        "lbl_display_off": "When display turns off:",
        "lbl_sleep": "When entering sleep:",
        "lbl_lock": "On lock screen (Win+L):",
        "btn_color": "Color",
        "btn_test": "Test (3s)",
        "btn_testing": "Testing...",
        "err_autostart_title": "Autostart",
        "err_autostart": "Could not change the autostart setting. Writing to the Windows registry may be blocked; restart the app and try again.",
        "active_user": "Active Windows User: {user}  (Settings & autostart are saved per user)",
        "opt_autostart": "Start automatically with Windows",
        "opt_tray_close": "Minimize to system tray on close",
        "opt_start_min": "Start minimized in system tray",
        "tray_open": "Open LampFlow",
        "tray_turn_off": "Turn Lights Off",
        "tray_turn_on": "Turn Lights On",
        "tray_exit": "Exit",
        "picker_prev_new": "Previous / New",
        "picker_r": "Red (R)",
        "picker_g": "Green (G)",
        "picker_b": "Blue (B)",
        "picker_apply": "Apply",
        "picker_cancel": "Cancel",
        "state_active": "Active",
        "state_display_off": "Display Off",
        "state_sleep": "Sleep",
        "state_lock": "Locked",
        "state_other_user": "Other User Active",
        "status_none": "No LampArray device found",
        "status_all_disabled": "{total} device(s) found (all disabled) • {state}",
        "status_multi": "{active}/{total} devices active • {leds} LEDs • {state}",
        "disp_off": "Turn Lights Off (Recommended)",
        "disp_dim": "Dim Brightness (10%)",
        "disp_color": "Custom Solid Color",
        "disp_keep": "Do Nothing",
        "sleep_off": "Turn Lights Off (Recommended)",
        "sleep_keep": "Do Nothing",
        "lock_keep": "Do Nothing",
        "lock_off": "Turn Lights Off",
        "lock_dim": "Dim Brightness (15%)",
        "fx_rainbow_wave_t": "Rainbow Wave",
        "fx_rainbow_wave_d": "Smooth multicolor wave",
        "fx_aurora_t": "Aurora",
        "fx_aurora_d": "Cyan, green & violet flow",
        "fx_dual_wave_t": "Dual-Color Wave",
        "fx_dual_wave_d": "Primary & secondary wave",
        "fx_fire_t": "Fire / Ember",
        "fx_fire_d": "Warm gentle flicker",
        "fx_breathing_t": "Breathing",
        "fx_breathing_d": "Soft fade in and out",
        "fx_spectrum_t": "Spectrum Cycle",
        "fx_spectrum_d": "Smooth full-color cycle",
        "fx_static_t": "Static Color",
        "fx_static_d": "Solid single color",
        "fx_ambilight_t": "Screen Ambilight",
        "fx_ambilight_d": "Live average screen color",
        "fx_off_t": "Off",
        "fx_off_d": "Turn all LEDs off",
    },
}


def tr(lang: str, key: str, **kwargs) -> str:
    table = STRINGS.get(lang, STRINGS["en"])
    text = table.get(key, STRINGS["en"].get(key, key))
    return text.format(**kwargs) if kwargs else text


def display_off_options(lang: str) -> List[Tuple[str, str]]:
    return [
        ("off", tr(lang, "disp_off")),
        ("dim", tr(lang, "disp_dim")),
        ("color", tr(lang, "disp_color")),
        ("keep", tr(lang, "disp_keep")),
    ]


def sleep_options(lang: str) -> List[Tuple[str, str]]:
    return [
        ("off", tr(lang, "sleep_off")),
        ("keep", tr(lang, "sleep_keep")),
    ]


def lock_options(lang: str) -> List[Tuple[str, str]]:
    return [
        ("keep", tr(lang, "lock_keep")),
        ("off", tr(lang, "lock_off")),
        ("dim", tr(lang, "lock_dim")),
    ]
