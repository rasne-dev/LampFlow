"""Direct Windows HID LampArray (Usage Page 0x59) controller via Win32 ctypes.

Zero external dependencies — works directly with BIOSTAR MSFT 6K7732 and any
USB HID LampArray (Windows Dynamic Lighting compatible) RGB controller.
"""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import hashlib
import struct
import threading
import time
from typing import List, Optional, Tuple

setupapi = ctypes.windll.setupapi
hid = ctypes.windll.hid
kernel32 = ctypes.windll.kernel32

DIGCF_PRESENT = 0x02
DIGCF_DEVICEINTERFACE = 0x10
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x01
FILE_SHARE_WRITE = 0x02
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

HID_USAGE_PAGE_LIGHTING = 0x0059
HID_USAGE_LAMPARRAY = 0x0001

REPORT_ID_ATTRIBUTES = 1
REPORT_ID_MULTI_UPDATE = 4
REPORT_ID_RANGE_UPDATE = 5
REPORT_ID_CONTROL = 6

# Errors meaning the device is really gone: drop the handle at once, no retry.
ERROR_FILE_NOT_FOUND = 2
ERROR_INVALID_HANDLE = 6
ERROR_DEVICE_NOT_CONNECTED = 1167
DEVICE_GONE_ERRORS = (ERROR_FILE_NOT_FOUND, ERROR_INVALID_HANDLE, ERROR_DEVICE_NOT_CONNECTED)
SEND_RETRY_DELAY_S = 0.003


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wintypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("Size", wintypes.ULONG),
        ("VendorID", wintypes.USHORT),
        ("ProductID", wintypes.USHORT),
        ("VersionNumber", wintypes.USHORT),
    ]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", wintypes.USHORT),
        ("UsagePage", wintypes.USHORT),
        ("InputReportByteLength", wintypes.USHORT),
        ("OutputReportByteLength", wintypes.USHORT),
        ("FeatureReportByteLength", wintypes.USHORT),
        ("Reserved", wintypes.USHORT * 17),
        ("NumberLinkCollectionNodes", wintypes.USHORT),
        ("NumberInputButtonCaps", wintypes.USHORT),
        ("NumberInputValueCaps", wintypes.USHORT),
        ("NumberInputDataIndices", wintypes.USHORT),
        ("NumberOutputButtonCaps", wintypes.USHORT),
        ("NumberOutputValueCaps", wintypes.USHORT),
        ("NumberOutputDataIndices", wintypes.USHORT),
        ("NumberFeatureButtonCaps", wintypes.USHORT),
        ("NumberFeatureValueCaps", wintypes.USHORT),
        ("NumberFeatureDataIndices", wintypes.USHORT),
    ]


setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD]
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID), wintypes.DWORD, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)
]
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA), ctypes.c_void_p,
    wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p
]
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]

kernel32.CreateFileW.restype = ctypes.c_void_p
kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
    wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p
]
kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
hid.HidD_GetAttributes.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDD_ATTRIBUTES)]
hid.HidD_GetProductString.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.ULONG]
hid.HidD_GetManufacturerString.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.ULONG]
hid.HidD_GetSerialNumberString.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.ULONG]
hid.HidD_GetPreparsedData.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
hid.HidD_GetFeature.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.ULONG]
hid.HidD_SetFeature.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.ULONG]


@dataclass
class LampArrayInfo:
    path: str
    vendor_id: int
    product_id: int
    manufacturer: str
    product: str
    feature_report_len: int
    lamp_count: int
    min_update_interval_us: int
    serial: str = ""
    # Stable per-device id: the serial number, or a hash of the device path when the
    # serial is missing or shared by several identical devices (see discover_*).
    uid: str = ""


class HidLampArrayDevice:
    def __init__(self, info: LampArrayInfo):
        self.info = info
        self._handle: Optional[int] = None
        self._lock = threading.Lock()
        self.last_error = 0  # Win32 error of the last failed open / feature report (diagnostics)
        self.recovered_sends = 0  # feature reports that succeeded on the retry (diagnostics)
        self._buf = (ctypes.c_ubyte * max(info.feature_report_len, 51))()

    @property
    def is_open(self) -> bool:
        return self._handle is not None and self._handle != INVALID_HANDLE_VALUE

    def open(self) -> bool:
        with self._lock:
            if self.is_open:
                return True
            h = kernel32.CreateFileW(
                self.info.path,
                GENERIC_READ | GENERIC_WRITE,
                FILE_SHARE_READ | FILE_SHARE_WRITE,
                None,
                OPEN_EXISTING,
                0,
                None,
            )
            if h == INVALID_HANDLE_VALUE:
                self.last_error = kernel32.GetLastError()
                self._handle = None
                return False
            self._handle = h
            self._set_autonomous_unlocked(False)
            return True

    def close(self, restore_autonomous: bool = False) -> None:
        with self._lock:
            if self.is_open:
                if restore_autonomous:
                    self._set_autonomous_unlocked(True)
                kernel32.CloseHandle(self._handle)
                self._handle = None

    def _send_feature_unlocked(self, payload: bytes) -> bool:
        if not self.is_open:
            return False
        flen = self.info.feature_report_len
        ctypes.memset(self._buf, 0, flen)
        n = min(len(payload), flen)
        ctypes.memmove(self._buf, payload, n)
        ok = hid.HidD_SetFeature(self._handle, self._buf, flen)
        if not ok:
            self.last_error = kernel32.GetLastError()
            # A single failed report is often transient (e.g. Windows Dynamic Lighting
            # writing to the same controller). Retry once before dropping the handle,
            # which would leave the LEDs frozen until the 3 s reconnect.
            if self.last_error not in DEVICE_GONE_ERRORS:
                time.sleep(SEND_RETRY_DELAY_S)
                if hid.HidD_SetFeature(self._handle, self._buf, flen):
                    self.recovered_sends += 1
                    return True
                self.last_error = kernel32.GetLastError()
            kernel32.CloseHandle(self._handle)
            self._handle = None
            return False
        return True

    def _set_autonomous_unlocked(self, autonomous: bool) -> bool:
        return self._send_feature_unlocked(bytes([REPORT_ID_CONTROL, 1 if autonomous else 0]))

    def set_autonomous_mode(self, autonomous: bool) -> bool:
        with self._lock:
            return self._set_autonomous_unlocked(autonomous)

    def set_range_color(self, start_id: int, end_id: int, r: int, g: int, b: int, intensity: int = 255, commit: bool = True) -> bool:
        """Set a contiguous range of lamps to one RGB color in a single HID feature report."""
        flags = 0x01 if commit else 0x00
        payload = struct.pack(
            "<BBHHBBBB",
            REPORT_ID_RANGE_UPDATE,
            flags,
            start_id,
            end_id,
            r & 0xFF,
            g & 0xFF,
            b & 0xFF,
            intensity & 0xFF,
        )
        with self._lock:
            return self._send_feature_unlocked(payload)

    def set_all_color(self, r: int, g: int, b: int, intensity: int = 255) -> bool:
        if self.info.lamp_count <= 0:
            return False
        return self.set_range_color(0, self.info.lamp_count - 1, r, g, b, intensity, commit=True)

    def set_led_colors(self, colors: List[Tuple[int, int, int]], intensity: int = 255) -> bool:
        """Send per-LED colors in batches of 8 via LampMultiUpdateReport (Report ID 4)."""
        total = min(len(colors), self.info.lamp_count)
        if total <= 0:
            return False
        with self._lock:
            if not self.is_open:
                return False
            for start in range(0, total, 8):
                end = min(start + 8, total)
                count = end - start
                is_last = end >= total
                flags = 0x01 if is_last else 0x00

                ids = [0] * 8
                rgba = bytearray(32)
                for i in range(count):
                    ids[i] = start + i
                    r, g, b = colors[start + i]
                    off = i * 4
                    rgba[off] = r & 0xFF
                    rgba[off + 1] = g & 0xFF
                    rgba[off + 2] = b & 0xFF
                    rgba[off + 3] = intensity & 0xFF

                payload = struct.pack("<BBB8H", REPORT_ID_MULTI_UPDATE, count, flags, *ids) + bytes(rgba)
                if not self._send_feature_unlocked(payload):
                    return False
            return True


def discover_lamparray_devices() -> List[LampArrayInfo]:
    """Enumerate all connected HID LampArray (Usage Page 0x59, Usage 0x01) devices."""
    devices: List[LampArrayInfo] = []
    guid = GUID()
    hid.HidD_GetHidGuid(ctypes.byref(guid))
    dev_info = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
    )
    if not dev_info or dev_info == INVALID_HANDLE_VALUE:
        return devices

    try:
        idx = 0
        while True:
            iface = SP_DEVICE_INTERFACE_DATA()
            iface.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
            if not setupapi.SetupDiEnumDeviceInterfaces(dev_info, None, ctypes.byref(guid), idx, ctypes.byref(iface)):
                break
            idx += 1

            req = wintypes.DWORD(0)
            setupapi.SetupDiGetDeviceInterfaceDetailW(dev_info, ctypes.byref(iface), None, 0, ctypes.byref(req), None)
            if req.value == 0:
                continue
            buf = ctypes.create_string_buffer(req.value)
            ctypes.cast(buf, ctypes.POINTER(wintypes.DWORD))[0] = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if not setupapi.SetupDiGetDeviceInterfaceDetailW(dev_info, ctypes.byref(iface), buf, req.value, None, None):
                continue
            path = ctypes.wstring_at(ctypes.addressof(buf) + 4)

            h = kernel32.CreateFileW(path, 0, FILE_SHARE_READ | FILE_SHARE_WRITE, None, OPEN_EXISTING, 0, None)
            if h == INVALID_HANDLE_VALUE:
                continue

            try:
                ppd = ctypes.c_void_p()
                if not hid.HidD_GetPreparsedData(h, ctypes.byref(ppd)):
                    continue
                try:
                    caps = HIDP_CAPS()
                    hid.HidP_GetCaps(ppd, ctypes.byref(caps))
                    if caps.UsagePage != HID_USAGE_PAGE_LIGHTING or caps.Usage != HID_USAGE_LAMPARRAY:
                        continue

                    attrs = HIDD_ATTRIBUTES()
                    attrs.Size = ctypes.sizeof(HIDD_ATTRIBUTES)
                    hid.HidD_GetAttributes(h, ctypes.byref(attrs))

                    m_buf = ctypes.create_unicode_buffer(128)
                    p_buf = ctypes.create_unicode_buffer(128)
                    s_buf = ctypes.create_unicode_buffer(128)
                    hid.HidD_GetManufacturerString(h, m_buf, 256)
                    hid.HidD_GetProductString(h, p_buf, 256)
                    if not hid.HidD_GetSerialNumberString(h, s_buf, 256):
                        s_buf.value = ""

                    lamp_count = 0
                    min_interval = 33000
                    h_rw = kernel32.CreateFileW(
                        path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                        None, OPEN_EXISTING, 0, None
                    )
                    if h_rw != INVALID_HANDLE_VALUE:
                        try:
                            flen = max(caps.FeatureReportByteLength, 23)
                            fbuf = (ctypes.c_ubyte * flen)()
                            fbuf[0] = REPORT_ID_ATTRIBUTES
                            if hid.HidD_GetFeature(h_rw, fbuf, flen):
                                lamp_count = fbuf[1] | (fbuf[2] << 8)
                                min_interval = struct.unpack_from("<I", bytes(fbuf), 19)[0]
                        finally:
                            kernel32.CloseHandle(h_rw)

                    if lamp_count > 0:
                        devices.append(
                            LampArrayInfo(
                                path=path,
                                vendor_id=attrs.VendorID,
                                product_id=attrs.ProductID,
                                manufacturer=m_buf.value.strip() or "HID",
                                product=p_buf.value.strip() or f"LampArray {attrs.VendorID:04X}:{attrs.ProductID:04X}",
                                feature_report_len=caps.FeatureReportByteLength,
                                lamp_count=lamp_count,
                                min_update_interval_us=min_interval,
                                serial=s_buf.value.strip(),
                            )
                        )
                finally:
                    hid.HidD_FreePreparsedData(ppd)
            finally:
                kernel32.CloseHandle(h)
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(dev_info)

    _assign_uids(devices)
    return devices


def _assign_uids(devices: List[LampArrayInfo]) -> None:
    """Give every device an id that stays unique even for two identical models."""
    seen = {}
    for d in devices:
        if d.serial:
            k = (d.vendor_id, d.product_id, d.serial)
            seen[k] = seen.get(k, 0) + 1
    for d in devices:
        if d.serial and seen.get((d.vendor_id, d.product_id, d.serial)) == 1:
            d.uid = d.serial
        else:
            d.uid = "p" + hashlib.sha1(d.path.lower().encode("utf-8")).hexdigest()[:10]
