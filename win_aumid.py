"""Windows taskbar identity helpers for the viewer.

Chrome/Edge ``--app`` windows belong to the browser process, so Windows 11
groups and pins them as Chrome by default. Giving the window an explicit
AppUserModelID alone is not enough: per Microsoft's docs, if a window has an
explicit AUMID but no RelaunchIconResource, the shell looks for a shortcut
with that AUMID and -- when none is found -- falls back to the owning
executable (chrome.exe). That is exactly why pinning the running window showed
the Chrome icon. We therefore set the full relaunch set on the window itself:
command, display name, icon, and the ID last (the shell reads the others when
the ID is written).

The browser also resets the window icon after the page loads, so watch_window()
keeps an eye on WM_GETICON and re-applies our icon when Chrome overwrites it.

On non-Windows platforms every call is a no-op.
"""
import os
import sys
import time

# Shared by the window and the desktop shortcut. Single source of truth.
AUMID = 'YouTubeViewer.App'
APP_TITLE = 'Local YouTube Viewer'
ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app-icon-y.ico')

IS_WINDOWS = sys.platform == 'win32'

if IS_WINDOWS:
    import ctypes
    import uuid
    from ctypes import wintypes

    HRESULT = ctypes.c_long

    class GUID(ctypes.Structure):
        _fields_ = [('Data1', wintypes.DWORD), ('Data2', wintypes.WORD),
                    ('Data3', wintypes.WORD), ('Data4', ctypes.c_ubyte * 8)]

        def __init__(self, s='00000000-0000-0000-0000-000000000000'):
            u = uuid.UUID(s)
            self.Data1 = u.time_low
            self.Data2 = u.time_mid
            self.Data3 = u.time_hi_version
            for i, b in enumerate(u.bytes[8:]):
                self.Data4[i] = b

    class PROPERTYKEY(ctypes.Structure):
        _fields_ = [('fmtid', GUID), ('pid', wintypes.DWORD)]

    class PROPVARIANT(ctypes.Structure):
        # vt + 3 reserved words (8 bytes) + a 16-byte union.
        _fields_ = [('vt', wintypes.WORD), ('r1', wintypes.WORD),
                    ('r2', wintypes.WORD), ('r3', wintypes.WORD),
                    ('ptr', ctypes.c_void_p), ('pad', ctypes.c_uint64)]

    # The AppUserModel property family. 9F4C4195-... is NOT the FMTID the
    # shell reads for these properties; this one is.
    FMTID_APPUSERMODEL = GUID('9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3')
    PID_RELAUNCH_COMMAND = 2
    PID_RELAUNCH_ICON = 3
    PID_RELAUNCH_NAME = 4
    PID_ID = 5

    CLSID_ShellLink = GUID('00021401-0000-0000-C000-000000000046')
    IID_IShellLinkW = GUID('000214F9-0000-0000-C000-000000000046')
    IID_IPersistFile = GUID('0000010B-0000-0000-C000-000000000046')
    IID_IPropertyStore = GUID('886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99')
    VT_LPWSTR = 31


def _pk(pid):
    return PROPERTYKEY(FMTID_APPUSERMODEL, pid)


def _vt_of(ptr):
    return ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents


def _qi(ptr, iid):
    fn = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, ctypes.POINTER(GUID),
                            ctypes.POINTER(ctypes.c_void_p))(_vt_of(ptr)[0])
    out = ctypes.c_void_p()
    fn(ptr, ctypes.byref(iid), ctypes.byref(out))
    return out


def _release(ptr):
    if ptr and ptr.value:
        ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)(_vt_of(ptr)[2])(ptr)


def _lpwstr_variant(text):
    """PROPVARIANT holding text; the returned buffer must outlive the call."""
    buf = ctypes.create_unicode_buffer(text)
    pv = PROPVARIANT()
    pv.vt = VT_LPWSTR
    ctypes.memmove(ctypes.byref(pv, 8),
                   ctypes.byref(ctypes.c_void_p(ctypes.addressof(buf))), 8)
    return pv, buf


def _set_string(store, pid, text):
    pv, _buf = _lpwstr_variant(text)  # keep _buf alive through the call
    pk = _pk(pid)
    fn = ctypes.WINFUNCTYPE(
        HRESULT, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY),
        ctypes.POINTER(PROPVARIANT))(_vt_of(store)[6])
    return fn(store, ctypes.byref(pk), ctypes.byref(pv)) == 0


def _get_string(store, pid):
    pk = _pk(pid)
    pv = PROPVARIANT()
    fn = ctypes.WINFUNCTYPE(
        HRESULT, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY),
        ctypes.POINTER(PROPVARIANT))(_vt_of(store)[5])
    if fn(store, ctypes.byref(pk), ctypes.byref(pv)) != 0:
        return ''
    try:
        return ctypes.wstring_at(pv.ptr) if pv.vt == VT_LPWSTR and pv.ptr else ''
    finally:
        ctypes.windll.ole32.PropVariantClear(ctypes.byref(pv))


def _commit(store):
    return ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p)(_vt_of(store)[7])(store) == 0


def find_viewer_window(title=APP_TITLE):
    """First visible top-level window whose title contains `title`."""
    if not IS_WINDOWS:
        return None
    user32 = ctypes.windll.user32
    found = []
    CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n > 0:
                b = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, b, n + 1)
                if title in b.value:
                    found.append(hwnd)
                    return False
        return True

    user32.EnumWindows(CB(cb), 0)
    return found[0] if found else None


def _default_command():
    """The command a taskbar pin of this window should launch."""
    pyw = sys.executable
    if not pyw.lower().endswith('pythonw.exe'):
        sibling = os.path.join(os.path.dirname(pyw), 'pythonw.exe')
        if os.path.isfile(sibling):
            pyw = sibling
    launcher = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            'app-launcher.pyw')
    return '"%s" "%s"' % (pyw, launcher)


def _window_property_store(hwnd):
    ole32 = ctypes.windll.ole32
    shell32 = ctypes.windll.shell32
    ole32.CoInitialize(None)
    ps = ctypes.c_void_p()
    hr = shell32.SHGetPropertyStoreForWindow(
        wintypes.HWND(hwnd), ctypes.byref(IID_IPropertyStore), ctypes.byref(ps))
    if hr != 0 or not ps.value:
        ole32.CoUninitialize()
        return None
    return ps, ole32


def set_window_relaunch(hwnd, aumid=AUMID, command=None, name=APP_TITLE, icon=None):
    """Tag the browser window as our own taskbar app, with its own pin icon.

    Relaunch properties are written BEFORE the ID: the shell reads them when
    the ID is set, and without RelaunchIconResource a pin falls back to the
    owning executable (chrome.exe).
    """
    if not IS_WINDOWS or not hwnd:
        return False
    command = command or _default_command()
    icon = (icon or ICON) + ',0'
    got = _window_property_store(hwnd)
    if not got:
        return False
    ps, ole32 = got
    try:
        ok = True
        ok &= _set_string(ps, PID_RELAUNCH_COMMAND, command)
        ok &= _set_string(ps, PID_RELAUNCH_NAME, name)
        ok &= _set_string(ps, PID_RELAUNCH_ICON, icon)
        ok &= _set_string(ps, PID_ID, aumid)
        ok &= _commit(ps)
        return bool(ok)
    finally:
        _release(ps)
        ole32.CoUninitialize()


def read_window_aumid(hwnd):
    """Read back the AUMID using the property the shell actually reads."""
    if not IS_WINDOWS or not hwnd:
        return ''
    got = _window_property_store(hwnd)
    if not got:
        return ''
    ps, ole32 = got
    try:
        return _get_string(ps, PID_ID)
    finally:
        _release(ps)
        ole32.CoUninitialize()


_ICON_HANDLES = None


def _load_icon_handles(ico=None):
    """Load (and cache) the big/small HICONs used by WM_SETICON."""
    global _ICON_HANDLES
    ico = ico or ICON
    if _ICON_HANDLES and _ICON_HANDLES[0] == ico:
        return _ICON_HANDLES[1]
    dll = ctypes.WinDLL('user32', use_last_error=True)
    IMAGE_ICON = 1
    LR_LOADFROMFILE = 0x0010
    LR_DEFAULTSIZE = 0x0040
    SM_CXICON, SM_CXSMICON = 11, 49
    # restype MUST be pointer-sized or the 64-bit handle gets truncated.
    dll.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR,
                               wintypes.UINT, ctypes.c_int, ctypes.c_int,
                               wintypes.UINT]
    dll.LoadImageW.restype = wintypes.HANDLE
    big = int(dll.GetSystemMetrics(SM_CXICON) or 0)
    small = int(dll.GetSystemMetrics(SM_CXSMICON) or 0)
    if big:
        big_h = dll.LoadImageW(None, ico, IMAGE_ICON, big, big, LR_LOADFROMFILE)
    else:
        big_h = dll.LoadImageW(None, ico, IMAGE_ICON, 0, 0,
                               LR_LOADFROMFILE | LR_DEFAULTSIZE)
    small_h = (dll.LoadImageW(None, ico, IMAGE_ICON, small, small, LR_LOADFROMFILE)
               if small else big_h)
    pair = (int(big_h or 0), int(small_h or big_h or 0))
    if pair[0] or pair[1]:
        _ICON_HANDLES = (ico, pair)
    return pair


def _send_message(hwnd, msg, wparam, lparam):
    """SendMessageTimeoutW so a busy browser cannot hang the watchdog."""
    dll = ctypes.WinDLL('user32', use_last_error=True)
    SMTO_ABORTIFHUNG = 0x0002
    dll.SendMessageTimeoutW.argtypes = [
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
        wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
    dll.SendMessageTimeoutW.restype = ctypes.c_ssize_t
    result = ctypes.c_size_t(0)
    ok = bool(dll.SendMessageTimeoutW(hwnd, msg, wparam, lparam,
                                      SMTO_ABORTIFHUNG, 200,
                                      ctypes.byref(result)))
    return ok, int(result.value)


def apply_window_icon(hwnd, ico=None):
    """Force our icon onto the browser window (taskbar button + pin)."""
    if not IS_WINDOWS or not hwnd:
        return False
    big, small = _load_icon_handles(ico)
    if not (big or small):
        return False
    WM_SETICON = 0x0080
    ICON_SMALL, ICON_BIG = 0, 1
    if big:
        _send_message(hwnd, WM_SETICON, ICON_BIG, big)
    _send_message(hwnd, WM_SETICON, ICON_SMALL, small or big)
    return True


def _icon_needs_refresh(hwnd):
    big, small = _load_icon_handles()
    if not (big or small):
        return False
    WM_GETICON = 0x007F
    ok, cur = _send_message(hwnd, WM_GETICON, 1, 0)  # ICON_BIG
    if ok and big and cur != big:
        return True
    ok, cur = _send_message(hwnd, WM_GETICON, 0, 0)  # ICON_SMALL
    return bool(ok and small and cur != small)


def _window_alive(hwnd):
    u = ctypes.windll.user32
    return bool(u.IsWindow(hwnd)) and bool(u.IsWindowVisible(hwnd))


def apply_aumid(title=APP_TITLE, aumid=AUMID, hwnd=None):
    """Tag the viewer window with the full relaunch identity + our icon."""
    hwnd = hwnd or find_viewer_window(title)
    if not hwnd:
        return False
    ok = set_window_relaunch(hwnd, aumid=aumid)
    apply_window_icon(hwnd)
    return ok


def watch_window(title=APP_TITLE, timeout=30.0, stop=None):
    """Keep the window's identity and icon ours; browsers reset both on load."""
    if not IS_WINDOWS:
        return
    deadline = time.monotonic() + timeout
    hwnd = 0
    next_icon_check = 0.0
    while True:
        if stop is not None and stop.is_set():
            return
        if not hwnd or not _window_alive(hwnd):
            hwnd = find_viewer_window(title) or 0
            if hwnd:
                apply_aumid(hwnd=hwnd)
                next_icon_check = time.monotonic() + 1.0
            elif time.monotonic() > deadline:
                return
        elif time.monotonic() >= next_icon_check:
            next_icon_check = time.monotonic() + 1.0
            if _icon_needs_refresh(hwnd):
                apply_window_icon(hwnd)
                set_window_relaunch(hwnd)  # Chrome may rewrite identity too
        time.sleep(0.5)


def register_aumid(name=APP_TITLE, icon=None, aumid=AUMID):
    """Register the AUMID in the registry for Start menu / Jump List display.

    The pinned taskbar icon comes from the window's RelaunchIconResource
    (set_window_relaunch), not from this key; keeping the key in sync still
    helps the shell resolve the app's name and icon.
    """
    if not IS_WINDOWS:
        return False
    import winreg
    icon = icon or ICON
    try:
        key = winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            'Software\\Classes\\AppUserModelId\\' + aumid,
            0, winreg.KEY_SET_VALUE)
        with key:
            winreg.SetValueEx(key, 'DisplayName', 0, winreg.REG_SZ, name)
            winreg.SetValueEx(key, 'IconUri', 0, winreg.REG_SZ, icon)
        return True
    except Exception:
        return False


def ensure_start_menu_shortcut():
    """Create a Start-menu .lnk carrying our AUMID and icon.

    This is the icon source Windows 11 actually uses for a running window that
    has an explicit AppUserModelID: pinning such a window reads the icon of the
    Start-menu shortcut with that ID. Without one, the shell falls back to the
    owning executable (chrome.exe), so the taskbar button shows Chrome's icon
    even though clicking it still launches our app via the relaunch command.
    Creating it every launch is idempotent and self-healing.
    """
    if not IS_WINDOWS:
        return False
    try:
        # Per-user Start menu "Programs" folder; no admin needed.
        programs = os.path.join(os.environ['APPDATA'],
                                'Microsoft', 'Windows', 'Start Menu', 'Programs')
        os.makedirs(programs, exist_ok=True)
        link = os.path.join(programs, 'YouTube Viewer.lnk')
        pyw = sys.executable
        if not pyw.lower().endswith('pythonw.exe'):
            sibling = os.path.join(os.path.dirname(pyw), 'pythonw.exe')
            if os.path.isfile(sibling):
                pyw = sibling
        launcher = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                'app-launcher.pyw')
        ok = create_shortcut(link, pyw, '"' + launcher + '"', ICON,
                             'Local YouTube Viewer - standalone app')
        if ok:
            # Tell the shell to refresh so a live taskbar button picks it up.
            try:
                ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x1000, None, None)
            except Exception:
                pass
        return ok
    except Exception:
        return False


def create_shortcut(path, target, arguments, icon, description, aumid=AUMID):
    """Create a .lnk with the correct AUMID and icon. Returns bool."""
    if not IS_WINDOWS:
        return False
    ole32 = ctypes.windll.ole32
    ole32.CoInitialize(None)
    try:
        sl = ctypes.c_void_p()
        hr = ole32.CoCreateInstance(
            ctypes.byref(CLSID_ShellLink), None, 4,  # CLSCTX_LOCAL_SERVER
            ctypes.byref(IID_IShellLinkW), ctypes.byref(sl))
        if hr != 0:
            return False
        vt = _vt_of(sl)
        # IShellLinkW vtable: 7 SetDescription, 11 SetArguments,
        # 17 SetIconLocation, 20 SetPath.
        ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, ctypes.c_wchar_p)(
            vt[20])(sl, target)
        ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, ctypes.c_wchar_p)(
            vt[11])(sl, arguments)
        ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int)(
            vt[17])(sl, icon, 0)
        ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, ctypes.c_wchar_p)(
            vt[7])(sl, description)

        pf = _qi(sl, IID_IPersistFile)
        save = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, ctypes.c_wchar_p,
                                  wintypes.BOOL)(_vt_of(pf)[6])
        if save(pf, path, 1) != 0:
            return False

        ps = _qi(sl, IID_IPropertyStore)
        ok = _set_string(ps, PID_ID, aumid) and _commit(ps)
        if not ok:
            return False
        save(pf, path, 1)  # persist the property store
        return True
    finally:
        ole32.CoUninitialize()
