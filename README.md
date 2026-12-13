🇬🇧 **English** | [🇹🇷 Türkçe](README.tr.md)

# LampFlow

Open-source, zero-dependency Windows RGB controller built directly on the **USB HID LampArray (Usage Page `0x59`)** standard.

Designed to work cleanly with Windows Dynamic Lighting compatible motherboards and controllers — including **BIOSTAR B850 / AM5 (`BIOSTAR MSFT 6K7732`)** — without needing OpenRGB, SignalRGB, or vendor bloatware.

## Features
- **Direct HID LampArray control:** Talks straight to `hid.dll` / `setupapi.dll` (zero external runtime dependencies, no admin rights required).
- **Multi-Device Selection:** Lists all detected HID LampArray devices (motherboards, controllers, keyboards, mice) with per-device enable/disable checkboxes so you can control one or multiple devices in sync — even two identical models are told apart.
- **Power & Display Automation:**
  - **Display Off (`GUID_CONSOLE_DISPLAY_STATE`):** Turn LEDs off, dim to 10%, switch to a custom night color, or keep as-is — and automatically restore when the screen wakes.
  - **System Sleep (`PBT_APMSUSPEND`):** Turn off LEDs before sleep and reconnect cleanly on resume.
  - **Lock Screen (`Win+L`):** Optional turn-off or dim while locked.
  - **3-second Test Button:** Test your display-off rule immediately.
- **Smooth Effects (up to 50 FPS, paced to each device's update limit) & Custom Color Picker:** Rainbow Wave, Aurora, Dual-Color Wave, Fire, Breathing (with perceptual gamma curve), Spectrum Cycle, Static Color, **Live Screen Ambilight**, and Off — with an interactive 2D HSV/RGB/HEX color picker in addition to quick presets. Picking a color applies it right away.
- **Color Profiles:** Save the current effect, colors, brightness and speed under a name and switch between your favorites from a list.
- **Per-Windows-User Profiles & Fast User Switching:** Settings (`%APPDATA%\LampFlow\config.json`) and autostart are isolated per Windows user; switching users automatically hands off HID control so each user gets their own lighting profile. Your last settings are restored on every start, and a backup copy (`config.json.bak`) protects them if the PC loses power while saving.
- **Bilingual UI (EN / TR):** Auto-detects Windows language with an instant `TR / EN` toggle in the header.
- **System Tray & Autostart:** Minimizes silently to the Windows notification area and can launch automatically at Windows login. Launching LampFlow again brings the running window to the front.
- **Dynamic Lighting Warning:** If Windows Dynamic Lighting is on (it can take the lights back from LampFlow), a notice with a shortcut to the right Settings page appears.
- **Diagnostic Log:** Optional `debug.log` (in the settings folder) that records screen/sleep events and device connection problems — handy when reporting an issue.
- **Clean Exit:** When you exit LampFlow, lighting control is handed back to the device / Windows Dynamic Lighting instead of freezing on the last frame.

## Supported Hardware
LampFlow works with any device implementing the standard **USB HID LampArray** protocol (`UsagePage 0x0059`, `Usage 0x0001` — i.e., **Windows 11 Dynamic Lighting** compatible controllers).

### Verified (Hardware-Tested)
- **BIOSTAR B850MT2-E DJ** (`ENE / BIOSTAR MSFT 6K7732`, `VID_04FB:PID_A072`, 220 LEDs)

### Expected Compatible (Same Protocol — Community Testing Welcome)
- **BIOSTAR AMD 800 Series (AM5):** B850 / X870 motherboards with Windows Dynamic Lighting (`BIOSTAR MSFT` LampArray controller)
- **BIOSTAR Intel 800 Series (LGA 1851):** B860 / Z890 motherboards with Windows Dynamic Lighting (`BIOSTAR MSFT` LampArray controller)
- **Other Brands & Peripherals:** Any motherboard, ARGB controller, keyboard, or mouse that appears under **Windows Settings → Personalization → Dynamic Lighting**

> Older BIOSTAR boards (e.g., B550/B650/B660 without a HID LampArray controller) are not supported unless they expose a standard HID `UsagePage 0x59` device. If you test LampFlow on another model, feel free to open an issue or PR to add it to the verified list.

## Download (Ready-to-Run `.exe`)
Download the latest standalone **`LampFlow.exe`** from the [Releases](https://github.com/rasne-dev/LampFlow/releases) page — no Python installation required.

## Running from Source
Requires **Python 3.10+** on Windows (uses only Python's standard library):

```powershell
pythonw LampFlow.pyw
```
Or with console output for debugging:
```powershell
python main.py
```

## Building `LampFlow.exe`
```powershell
pip install pyinstaller
.\release.bat
```
The standalone executable is generated at `dist\LampFlow.exe`. Use `.\release.bat --dry-run` to validate without building.

> **Note for Windows 11:** If Windows Dynamic Lighting overrides LampFlow's colors, disable **Settings → Personalization → Dynamic Lighting → Use Dynamic Lighting on my devices**.

## License
MIT License
