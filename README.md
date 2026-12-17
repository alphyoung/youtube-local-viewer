# Local YouTube Viewer

**Version 1.3.0**

A local page for watching YouTube videos sentence by sentence. Pick a video, open the captions, then shadow it with your own recording or type it out as dictation. The video plays in YouTube's own iframe; a small Python server (standard library only) fetches channel lists and captions and keeps the playlist, favorites and recordings.

![Local YouTube Viewer with the sentence playback panel open](docs/screenshot.jpg)

## Using it

Paste links or 11-character video IDs into the Playlist, one per line. `link | My title` sets a custom title. Only `youtube.com`, `youtu.be`, `m.youtube.com` and `music.youtube.com` links are accepted.

The Channels tab takes a channel URL, `@handle` or `UC...` ID; Load channel (or Enter) saves it and lists its videos, and Load more videos pages through the full upload history. The ☆ star on any video saves it to Favorites. Playlist, favorites, saved channels and the current video live in `viewer-state.json` and sync across tabs and browsers.

The headphone button at the right of the control bar (or `C`) opens sentence mode. Captions are merged into whole sentences. ◀ / ▶ or a sentence number moves between them; the play button replays the current one. Esc closes the panel.

**Recording** plays the sentence and pauses so you can repeat it. Record starts a 3-second countdown, then saves a take; up to 10 takes per sentence, shown as Rec1, Rec2, ... chips. Click a chip or Compare to hear it with the original — the original's volume drops, playback runs at 1x, and both stop at the end of the sentence. ✕ on a chip deletes it. Use ▶ / Next when you're ready to move on.

**Dictation** plays one sentence at a time; type what you heard and Check answer shows the original with matches in green, misses in red, and a percentage. Show original reveals the text without scoring. Both tabs share the same captions, sentence splitting and navigation. Non-speech caption marks (`[laughter]`, `>>`, music notes) are ignored when checking.

The ⚙ button next to Compare opens five sliders: original-video volume during compare, your-recording volume during compare, your recording played alone, *Speech starts early by* and *Speech ends early by* (0–800 ms, 300 ms each by default). The first unmutes slightly before the caption timestamp because automatic captions lag the speech; the second stops slightly before the caption end, where the next one normally begins. Short captions ease the tail off when there's a gap after them, so a one-word line isn't cut short. Both apply to Play sentence and Dictation, take effect immediately, and are saved as local preferences; Reset to defaults restores the balance.

The control bar also has playback speed (0.25x–2x), −10s / +10s (`J` / `L`), shuffle and repeat, and fullscreen. A jump tears down any sentence-scoped playback first, so its pause timers don't fire at the old position, and is clamped to the ends of the video. Speed and the interface language (English, 简体中文, 繁體中文) are remembered in this browser.

The sidebar toggle next to the title collapses the list. On narrow windows the sidebar shrinks; on phone-sized screens it stacks above the player. Keyboard shortcuts: Space play/pause, ←/→ previous/next video, `C` sentence mode, `F` fullscreen, `Esc` close the panel. Shortcuts are ignored while typing or while an overlay is open.

## Requirements

Python 3.8+, a browser with `MediaRecorder` (Chrome or Edge; recent Safari works and its MP4 recordings are detected), and a working connection to YouTube. Windows, macOS and Linux are supported; launcher scripts are included. No `pip install`.

## Install

Windows: double-click `start-youtube-viewer.bat` (or `Start YouTube Viewer.vbs`). It opens a standalone Chrome/Edge app window with no address bar, no tabs and no console, and stops the server when you close it. For a desktop shortcut, right-click `make-desktop-shortcut.ps1` and choose Run with PowerShell; if PowerShell blocks it, run `powershell -ExecutionPolicy Bypass -File make-desktop-shortcut.ps1`.

macOS / Linux: open `start-youtube-viewer.command`. It finds `python3` on `PATH`, starts the server and opens the page. If Finder refuses on first run, right-click and choose Open, or run `chmod +x start-youtube-viewer.command` once. Install Python 3 from python.org or `brew install python` if it's missing.

Any OS, from a terminal:

```bash
cd path/to/youtube-local-viewer
python3 yt_server.py   # Windows: python yt_server.py
```

Then open <http://127.0.0.1:8765/youtube-local-viewer.html>. Stop the server with `Ctrl+C`; in app mode, just close the window.

The page has to be opened through `http://127.0.0.1:8765/`. Opening the HTML as a `file://` URL won't work — the browser blocks the script API and the local endpoints. Port 8765 must be free.

### Taskbar icon (Windows)

The launcher tags the app window with its own AppUserModelID (`YouTubeViewer.App`), a relaunch icon, display name and command, and keeps re-applying them. On every launch it also creates a per-user Start menu shortcut (`YouTube Viewer.lnk`) with the same AUMID and the Y icon: Windows 11 takes a running app's taskbar icon from that shortcut, so without it the icon falls back to Chrome's. If a pinned tile still shows a Chrome icon, unpin it, then right-click the running app's taskbar button and pin again; if it still doesn't refresh, restart Explorer (`taskkill /f /im explorer.exe` then `start explorer.exe`). The desktop shortcut is optional and independent of this.

## Network

Two paths, both using the system proxy: the browser plays the video through the YouTube iframe, and the server lists channel videos and fetches captions. `yt_server.py` reads the system proxy with `urllib.request.getproxies()` every 15 seconds, so changes take effect without restarting. This project has no proxy setting of its own — configure a proxy or VPN at the system or browser level.

The badge in the bottom status bar reports the browser path: green for "Connected to YouTube", red for "YouTube connection error". Click it to recheck. Its tooltip also reports the server path as "Server reachable directly" or "Server reachable via proxy". If Python can't discover your proxy configuration, set the standard `HTTPS_PROXY` / `HTTP_PROXY` environment variables. Ad blockers can block the iframe; disable them for `127.0.0.1` if you see "blocked content".

| Symptom | Cause |
| --- | --- |
| Badge red, video won't load | Browser can't reach YouTube. Check the system/browser proxy. |
| Badge green, "Load failed" in the sidebar | Server can't reach YouTube. Check the system proxy. |
| "Fetch failed" in the sentence panel | Captions couldn't be downloaded for that video. |
| "Video unavailable" in the player | The video is restricted, or the browser path is blocked. |

When YouTube is unreachable, a translucent panel in the center of the page reports the error and blocks the controls underneath until the connection is retried.

## Files

| File | Purpose |
| --- | --- |
| `youtube-local-viewer.html` | The whole UI and client-side logic |
| `yt_server.py` | Local HTTP server and YouTube data proxy |
| `start-youtube-viewer.command` | macOS / Linux launcher |
| `start-youtube-viewer.bat` | Windows launcher, standalone app mode |
| `app-launcher.pyw` | Starts the server + Chrome/Edge app window, stops it on close |
| `win_aumid.py` | Windows AppUserModelID + icon/shortcut helper |
| `make-desktop-shortcut.pyw` | Python backend for the shortcut creator |
| `Start YouTube Viewer.vbs` | Double-click entry, no console window |
| `make-desktop-shortcut.ps1` | One-time desktop shortcut helper |
| `app-icon-y.ico` | App icon |
| `viewer-state.json` | Playlist, favorites, saved channels, current video |
| `recordings/` | Recorded audio (`.webm`) |

`viewer-state.json`, `recordings/` and `__pycache__/` are personal data; add them to `.gitignore` before publishing a fork.

## Limitations

Video isn't downloaded or cached, and captions depend on the video — only tracks with a caption track show a transcript, and automatic captions can be wrong. Comparison playback starts the original and your recording within tens of milliseconds but isn't frame-accurate mixing, and the two tracks aren't merged into an exported file. Up to 10 takes per sentence; re-recording adds a take instead of overwriting. The server serves only the page and its icon, and state-changing requests are accepted only from this page's own origin.

## Disclaimer

A personal, educational project, not affiliated with or endorsed by YouTube. Use it in accordance with YouTube's Terms of Service.
