import ctypes
import os
import sys
from ctypes import wintypes


class _MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("monitor", wintypes.RECT),
        ("work_area", wintypes.RECT),
        ("flags", wintypes.DWORD),
    ]


def _api(library, name, return_type, *argument_types):
    function = getattr(library, name)
    function.restype = return_type
    function.argtypes = argument_types
    return function


_WS_CAPTION = 0x00C00000
_GWL_STYLE = -16
_DWMWA_EXTENDED_FRAME_BOUNDS = 9
_D3D_FULLSCREEN = 3
_SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}

if sys.platform == "win32":
    _user32 = ctypes.WinDLL("user32")
    _dwmapi = ctypes.WinDLL("dwmapi")
    _shell32 = ctypes.WinDLL("shell32")

    _get_foreground = _api(_user32, "GetForegroundWindow", wintypes.HWND)
    _get_shell = _api(_user32, "GetShellWindow", wintypes.HWND)
    _is_visible = _api(_user32, "IsWindowVisible", wintypes.BOOL, wintypes.HWND)
    _is_minimized = _api(_user32, "IsIconic", wintypes.BOOL, wintypes.HWND)
    _is_maximized = _api(_user32, "IsZoomed", wintypes.BOOL, wintypes.HWND)
    _get_style = _api(_user32, "GetWindowLongW", wintypes.LONG, wintypes.HWND, ctypes.c_int)
    _get_owner = _api(
        _user32, "GetWindowThreadProcessId", wintypes.DWORD, wintypes.HWND, wintypes.LPDWORD
    )
    _get_class = _api(
        _user32, "GetClassNameW", ctypes.c_int, wintypes.HWND, wintypes.LPWSTR, ctypes.c_int
    )
    _monitor_from_window = _api(
        _user32, "MonitorFromWindow", wintypes.HMONITOR, wintypes.HWND, wintypes.DWORD
    )
    _get_monitor_info = _api(
        _user32, "GetMonitorInfoW", wintypes.BOOL, wintypes.HMONITOR, ctypes.POINTER(_MonitorInfo)
    )
    _get_window_rect = _api(
        _user32, "GetWindowRect", wintypes.BOOL, wintypes.HWND, wintypes.LPRECT
    )
    _get_dwm_attribute = _api(
        _dwmapi, "DwmGetWindowAttribute", wintypes.LONG,
        wintypes.HWND, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD
    )
    _query_notification_state = _api(
        _shell32, "SHQueryUserNotificationState", wintypes.LONG, ctypes.POINTER(ctypes.c_int)
    )


def is_foreground_fullscreen():
    if sys.platform != "win32":
        return False

    notification_state = ctypes.c_int()
    if _query_notification_state(ctypes.byref(notification_state)) == 0:
        if notification_state.value == _D3D_FULLSCREEN:
            return True

    window = _get_foreground()
    if not window or window == _get_shell() or not _is_visible(window) or _is_minimized(window):
        return False

    owner = wintypes.DWORD()
    if not _get_owner(window, ctypes.byref(owner)) or owner.value == os.getpid():
        return False

    class_name = ctypes.create_unicode_buffer(64)
    if _get_class(window, class_name, len(class_name)) and class_name.value in _SHELL_CLASSES:
        return False

    if _is_maximized(window) and (_get_style(window, _GWL_STYLE) & _WS_CAPTION) == _WS_CAPTION:
        return False

    monitor = _monitor_from_window(window, 0)
    info = _MonitorInfo()
    info.size = ctypes.sizeof(info)
    if not monitor or not _get_monitor_info(monitor, ctypes.byref(info)):
        return False

    frame = wintypes.RECT()
    result = _get_dwm_attribute(
        window, _DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(frame), ctypes.sizeof(frame)
    )
    if result != 0 and not _get_window_rect(window, ctypes.byref(frame)):
        return False

    bounds = info.monitor
    return (
        frame.left <= bounds.left + 1
        and frame.top <= bounds.top + 1
        and frame.right >= bounds.right - 1
        and frame.bottom >= bounds.bottom - 1
    )
