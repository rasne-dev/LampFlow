# LampFlow

Open-source, zero-dependency Windows RGB controller built directly on the **USB HID LampArray (Usage Page `0x59`)** standard.

Designed to work cleanly with Windows Dynamic Lighting compatible motherboards and controllers — including **BIOSTAR B850 / AM5 (`BIOSTAR MSFT 6K7732`)** — without needing OpenRGB, SignalRGB, or vendor bloatware.

## Features
- **Direct HID LampArray control:** Talks straight to `hid.dll` / `setupapi.dll` (zero external dependencies, no admin rights required).
- **Power & Display Automation:**
  - **Display Off (`GUID_CONSOLE_DISPLAY_STATE`):** Turn LEDs off, dim to 10%, switch to a custom night color, or keep as-is — and automatically restore when the screen wakes.
  - **System Sleep (`PBT_APMSUSPEND`):** Turn off LEDs before sleep and reconnect cleanly on resume.
  - **Lock Screen (`Win+L`):** Optional turn-off or dim while locked.
  - **3-second Test Button:** Test your display-off rule immediately.
- **Smooth Built-in Effects:** Rainbow Wave, Aurora, Dual-Color Wave, Fire, Breathing, Spectrum Cycle, Static Color, **Live Screen Ambilight**, and Off.
- **System Tray & Autostart:** Minimizes silently to the Windows notification area and can launch automatically at Windows login.

## Running
Requires **Python 3.10+** on Windows (uses only Python's standard library):

```powershell
pythonw LampFlow.pyw
```
Or with console output for debugging:
```powershell
python main.py
```

> **Note for Windows 11:** If Windows Dynamic Lighting overrides LampFlow's colors, disable **Settings → Personalization → Dynamic Lighting → Use Dynamic Lighting on my devices**.

## License
MIT License
