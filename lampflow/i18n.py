"""Bilingual (Turkish / English) localization strings for LampFlow."""

import locale
from typing import Dict, List, Tuple


LANG_TURKISH = 0x1F


def detect_default_lang() -> str:
    try:
        import ctypes
        # Windows UI language; locale.getlocale() returns names like "Turkish_Türkiye"
        if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == LANG_TURKISH:
            return "tr"
    except Exception:
        pass
    try:
        loc = (locale.getlocale()[0] or "").lower()
        if loc.startswith("tr") or loc.startswith("turkish"):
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
        "sec_devices": "Cihazlar",
        "sec_effects": "Aydınlatma Efektleri",
        "sec_controls": "Renk, Parlaklık ve Hız",
        "sec_power": "Güç ve Ekran Kuralları",
        "sec_profiles": "Renk Profilleri",
        "lbl_profile": "Kayıtlı profil:",
        "lbl_profile_new": "Yeni profil adı:",
        "profiles_empty": "Profil yok",
        "btn_profile_save": "Mevcut ayarları kaydet",
        "btn_profile_delete": "Sil",
        "profile_overwrite_title": "Profil zaten var",
        "profile_overwrite": "\"{name}\" adlı profil zaten var. Mevcut ayarlarla üzerine yazılsın mı?",
        "profile_delete_title": "Profili sil",
        "profile_delete": "\"{name}\" profili silinsin mi? Bu işlem geri alınamaz.",
        "profile_saved": "\"{name}\" kaydedildi. Listeden seçerek istediğin zaman uygulayabilirsin.",
        "profile_applied": "\"{name}\" uygulandı.",
        "profile_deleted": "\"{name}\" silindi.",
        "profile_hint": "Efekt, renkler, parlaklık ve hız profil olarak kaydedilir.",
        "sec_system": "Sistem Ayarları",
        "no_devices": "Uyumlu RGB cihazı bulunamadı. Cihazın Windows Ayarlar > Dinamik Aydınlatma'da göründüğünden emin olup 'Yenile'ye bas.",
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
        "err_autostart": "Otomatik başlatma ayarı değiştirilemedi. Uygulamayı yeniden başlatıp tekrar dene.",
        "active_user": "Aktif Windows Kullanıcısı: {user}  (Ayarlar ve otomatik başlatma bu kullanıcıya özeldir)",
        "opt_autostart": "Windows başlangıcında otomatik başlat",
        "opt_tray_close": "Pencereyi kapatınca sistem tepsisine gizle",
        "opt_start_min": "Küçültülmüş (tepside) başlat",
        "dl_warning": "Windows Dinamik Aydınlatma açık. Windows ışıkları zaman zaman LampFlow'dan geri alabilir. Işıklar ekran kapanınca sönmüyor ya da efektler takılıyorsa Ayarlar'dan \"Cihazlarımda Dinamik Aydınlatmayı kullan\" seçeneğini kapat.",
        "dl_open_settings": "Ayarları Aç",
        "opt_debug_log": "Tanılama kaydı tut (sorun bildirmek için)",
        "btn_open_log": "Kayıt Klasörünü Aç",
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
        "status_none": "Cihaz bulunamadı",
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
        "sec_devices": "Devices",
        "sec_effects": "Lighting Effects",
        "sec_controls": "Color, Brightness & Speed",
        "sec_power": "Power & Display Rules",
        "sec_profiles": "Color Profiles",
        "lbl_profile": "Saved profile:",
        "lbl_profile_new": "New profile name:",
        "profiles_empty": "No profiles",
        "btn_profile_save": "Save current settings",
        "btn_profile_delete": "Delete",
        "profile_overwrite_title": "Profile already exists",
        "profile_overwrite": "A profile named \"{name}\" already exists. Overwrite it with the current settings?",
        "profile_delete_title": "Delete profile",
        "profile_delete": "Delete the profile \"{name}\"? This cannot be undone.",
        "profile_saved": "\"{name}\" saved. Pick it from the list to apply it any time.",
        "profile_applied": "\"{name}\" applied.",
        "profile_deleted": "\"{name}\" deleted.",
        "profile_hint": "Effect, colors, brightness and speed are saved in a profile.",
        "sec_system": "System Settings",
        "no_devices": "No compatible RGB device found. Make sure it shows up in Windows Settings > Dynamic Lighting, then click 'Refresh'.",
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
        "err_autostart": "Could not change the autostart setting. Restart the app and try again.",
        "active_user": "Active Windows User: {user}  (Settings & autostart are saved per user)",
        "opt_autostart": "Start automatically with Windows",
        "opt_tray_close": "Minimize to system tray on close",
        "opt_start_min": "Start minimized in system tray",
        "dl_warning": "Windows Dynamic Lighting is on. Windows may take the lights back from LampFlow from time to time. If the lights stay on when the screen turns off or effects stutter, turn off \"Use Dynamic Lighting on my devices\" in Settings.",
        "dl_open_settings": "Open Settings",
        "opt_debug_log": "Keep a diagnostic log (for reporting problems)",
        "btn_open_log": "Open Log Folder",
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
        "status_none": "No device found",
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
