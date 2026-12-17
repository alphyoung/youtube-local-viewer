"""Standalone-app launcher for YouTube Local Viewer.

Run this file with pythonw.exe (the .vbs / .lnk do that for you).
It starts the local server if needed, opens the viewer in Chrome/Edge app mode
(no address bar, no tabs, its own taskbar icon), and stops the server when the
app window is closed. No console window is shown at any point.
"""
import os
import socket
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import win_aumid
except Exception:
    win_aumid = None

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8765
URL = 'http://127.0.0.1:%d/youtube-local-viewer.html' % PORT
PROFILE = os.path.join(ROOT, '.app-profile')
LOG = os.path.join(ROOT, 'launcher.log')


def log(msg):
    try:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(time.strftime('[%H:%M:%S] ') + str(msg) + '\n')
    except Exception:
        pass


def port_open():
    try:
        with socket.create_connection(('127.0.0.1', PORT), 0.4):
            return True
    except OSError:
        return False


def find_browser():
    pf = os.environ.get('ProgramFiles', r'C:\Program Files')
    pf86 = os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')
    local = os.environ.get('LOCALAPPDATA', '')
    candidates = [
        os.path.join(pf, 'Google', 'Chrome', 'Application', 'chrome.exe'),
        os.path.join(pf86, 'Google', 'Chrome', 'Application', 'chrome.exe'),
        os.path.join(local, 'Google', 'Chrome', 'Application', 'chrome.exe'),
        os.path.join(pf86, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
        os.path.join(pf, 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return None


def pythonw():
    exe = sys.executable
    if exe.lower().endswith('pythonw.exe'):
        return exe
    sibling = os.path.join(os.path.dirname(exe), 'pythonw.exe')
    return sibling if os.path.isfile(sibling) else exe


def main():
    log('launch')
    own_server = False
    server = None
    try:
        if not port_open():
            server = subprocess.Popen(
                [pythonw(), os.path.join(ROOT, 'yt_server.py'),
                 '--launcher-pid', str(os.getpid())],
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            own_server = True
            for _ in range(60):
                if port_open():
                    break
                time.sleep(0.15)
            log('server started' if port_open() else 'server did not come up')

        browser = find_browser()
        if not browser:
            log('no Chrome/Edge found')
            return

        flags = [
            '--app=' + URL,
            '--user-data-dir=' + PROFILE,
            '--no-first-run',
            '--no-default-browser-check',
            '--disable-session-crashed-bubble',
            '--window-size=1280,900',
            '--window-position=80,60',
        ]
        log('browser: ' + browser)
        app = subprocess.Popen([browser] + flags, cwd=ROOT)

        # Tag the Chrome app window as our own taskbar app (AUMID + relaunch
        # icon/command/name) and keep it tagged: Chrome resets the window icon
        # after the page loads, so a one-shot tag loses the custom pin icon.
        if win_aumid:
            win_aumid.register_aumid()
            # Windows 11 takes a running app's taskbar icon from the Start-menu
            # .lnk carrying our AUMID. Without it, pinning shows Chrome's icon.
            sm_ok = win_aumid.ensure_start_menu_shortcut()
            log('start-menu shortcut ready: ' + str(sm_ok))
            threading.Thread(target=win_aumid.watch_window, daemon=True).start()
            log('window identity watchdog started')

        app.wait()
        log('app window closed')
    except Exception as e:
        log('error: ' + str(e))
    finally:
        if own_server and server is not None and server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
            log('server stopped')


if __name__ == '__main__':
    main()
