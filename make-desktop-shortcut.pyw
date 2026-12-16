"""Create the desktop shortcut with our icon and a custom AppUserModelID.

Run with python.exe (to see output) or double-click (pythonw, silent). The
AUMID must match what app-launcher.pyw tags the viewer window with, so pinning
this shortcut to the taskbar shows our Y icon instead of Chrome's.
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

import win_aumid

DESKTOP = os.path.join(os.path.expanduser('~'), 'Desktop')
LINK = os.path.join(DESKTOP, 'YouTube Viewer.lnk')
ICON = os.path.join(ROOT, 'app-icon-y.ico')
LAUNCHER = os.path.join(ROOT, 'app-launcher.pyw')


def find_pythonw():
    exe = sys.executable.lower()
    if exe.endswith('pythonw.exe'):
        return sys.executable
    sibling = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
    return sibling if os.path.isfile(sibling) else sys.executable


def main():
    pyw = find_pythonw()
    ok = win_aumid.create_shortcut(
        LINK,
        pyw,
        '"' + LAUNCHER + '"',
        ICON,
        'Local YouTube Viewer - standalone app',
    )
    registered = win_aumid.register_aumid(icon=ICON)
    if ok:
        print('Created: ' + LINK)
        print('AUMID:   ' + win_aumid.AUMID)
        print('Target:  ' + pyw)
        print('Registered AUMID icon: ' + str(registered))
        print('Pin this shortcut to the taskbar to keep the Y icon.')
        return 0
    print('Failed to create shortcut.')
    return 1


if __name__ == '__main__':
    code = main()
    sys.exit(code)
