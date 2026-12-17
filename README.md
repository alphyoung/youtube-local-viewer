# Local YouTube Viewer

**Version 1.3.0**

A small local web app for watching YouTube videos with a playlist, a channel browser, interactive sentence playback, and a sentence-by-sentence shadowing recorder.

![Local YouTube Viewer with the sentence playback panel open](docs/screenshot.jpg)

> **Milestone - subtitle and recording features complete (v1.2.0).** The sentence-level shadowing recorder, take comparison, and playback-speed controls are finished and stable. v1.3.0 added the dictation practice mode and reworked the Recording tab into a step-by-step shadowing flow (play → record → next).

Playback uses the **official YouTube iframe player**. A tiny Python standard-library server handles everything else: channel browsing, caption fetching, shared state, and audio recording storage.

---

## Features

- **Playlist** - paste YouTube links or 11-character video IDs, with optional custom titles. Only official YouTube links (`youtube.com`, `youtu.be`, `m.youtube.com`, `music.youtube.com`) and plain video IDs are accepted; links from other sites are rejected.
- **Channel browser** - paste a channel URL, `@handle`, or `UC...` ID and click *Load channel* to browse that channel's videos. The full upload history is loaded with "Load more videos". The currently playing video is highlighted in all three sidebar tabs.
- **Favorites** - a third tab for videos you want to rewatch. Click the ☆ star on any playlist or channel video to save it here. Favorites are saved to `viewer-state.json` and synced across browsers.
- **Shared state** - playlist, favorites, and saved channels are stored in `viewer-state.json` and synced across browsers and tabs.
- **Sentence-by-sentence shadowing (Recording tab)** - the Recording tab is a step-by-step practice flow: it plays the current sentence, pauses at the end, you record your repetition, and the take stays on screen so you can replay or compare it. You advance to the next sentence yourself with ▶ / Next. Captions are merged into complete sentences (ending at `.`, `?`, `!`, or an ellipsis) so you shadow a whole thought instead of a fragment. Use ◀ / ▶ or type a sentence number to navigate; *Play sentence* replays the current sentence.
- **Dictation practice** - a *Dictation* tab next to *Recording* in the sentence playback panel. It plays one sentence at a time and pauses at the end; type what you heard, then *Check answer* to see the original with matched words in green, missing words in red, and a match percentage. Non-speech caption marks (`[laughter]`, `>>`, music notes) are ignored when checking. The ◀ / ▶ / number-jump navigation row is shared with the Recording tab and behaves the same in both: selecting a sentence renders it and auto-plays it. *Show original* reveals the text without scoring. Dictation uses the same captions and sentence splitting as the Recording tab, and works with playback speed.
- **Shadowing recorder** - record your voice for a sentence, take as many takes as you like (Rec1, Rec2, ...), and play any take alongside the original audio. Click the ✕ on a take chip to delete it.
- **Comparison playback** - seeks the original video to the sentence start, lowers its volume, and plays your recording at the same time. It temporarily switches to 1x so your naturally-paced recording stays in sync, and pauses as soon as that sentence ends.
- **Recording volume settings** - the ⚙ button next to *Compare* on the Recording tab opens five sliders: original-video volume during compare, your-recording volume during compare, your-recording volume when played alone, *Speech starts early by* (0–800 ms, default 300 ms), and *Speech ends early by* (0–800 ms, default 300 ms). *Speech starts early by* makes *Play sentence* and Dictation unmute slightly before the caption timestamp, because auto-generated captions lag the real speech — without it the first word (e.g. "What") gets clipped; raise it if the beginning of a sentence is still cut off, lower it if you hear the previous sentence's tail. *Speech ends early by* stops the sentence slightly before the caption end — a caption normally ends exactly where the next one begins, so without this the next sentence's opening bleeds into the current one; raise it if you hear the next sentence starting before the current one stops, lower it if the current sentence's last word gets cut off. Short captions automatically ease this value off (when the following sentence leaves a gap) so a one-word line like "Exactly." is not cut short. Both apply to *Play sentence* and Dictation (not to recording Compare), take effect immediately, and are saved as local preferences (like playback speed); *Reset to defaults* restores the original balance.
- **Playlist shuffle / repeat** - the *🔀 Shuffle playlist* and *🔁 Repeat playlist* buttons in the control bar shuffle or repeat the whole playlist; they affect the whole playlist rather than one sentence.
- ~~**Segment loop**~~ - removed. The Recording tab is now the step-by-step shadowing flow (play → record → next); use ◀ / ▶ to revisit sentences.
- **Playback speed** - slow down or speed up from 0.25x to 2x with the speed dropdown in the control bar. The choice is remembered in this browser.
- **±10 second jump** - the *−10s* / *+10s* buttons (or `J` / `L`) jump the video back or forward 10 seconds. Jumping ends any sentence-scoped playback so its pause timers do not fire at the old position.
- **Fullscreen mode** - hides browser chrome for distraction-free practice.
- **Three interface languages** - English, Simplified Chinese, and Traditional Chinese. Use the language dropdown in the header; English is the default and your choice is remembered in this browser.
- **Light startup** - a thumbnail placeholder is shown first; the YouTube iframe API is downloaded only when you click the thumbnail or press Play. The embed also sends a strict referrer and `origin` to avoid YouTube Error 153.
- **Connection badge** - shows whether *your browser* can actually reach YouTube. It sits in the bottom status bar, whose four areas (connection state, architecture note, shortcuts, version) are separated by thin rules.
- **Offline overlay** - when YouTube is unreachable, a translucent panel in the center of the page reports the error. It dims nothing but still blocks all underlying controls until the connection is retried.
- **System proxy** - proxy settings are owned by the operating system, not by this project. The server reads and uses the system proxy automatically; there is no project-local proxy setting or settings dialog.
- **Keyboard shortcuts** - Space play/pause, ←/→ previous/next video, J/L back/forward 10 seconds, C toggle sentence mode, F toggle fullscreen, Esc close the sentence playback panel. Shortcuts are ignored while typing or while an overlay is open.
- **Responsive layout** - on narrow windows the sidebar shrinks, and on phone-sized screens it stacks above the player. The sidebar toggle beside the title (‹ / › with list lines) collapses or restores the playlist; it stays in the same place so the list is always one click away.

---

## Requirements

- **Python 3.8 or newer**. No third-party packages are required - the server uses only the standard library.
- **A modern browser** with `MediaRecorder` support. Chrome or Edge is recommended; recent Safari versions also work and their MP4 recordings are detected automatically.
- **Internet access to YouTube**. See [Network requirements](#network-requirements) - this is the most common source of confusion.
- **Windows, macOS, or Linux**. Launcher scripts are included for Windows (`.bat`) and macOS/Linux (`.command`).

---

## Installation

1. Download or clone this repository into a folder of your choice.

2. No `pip install` is needed.

3. Start the viewer, using one of the options below.

   **Option A - Windows, standalone app mode (recommended)**

   Double-click `start-youtube-viewer.bat` (or `Start YouTube Viewer.vbs`). The viewer opens in Chrome/Edge **app mode**: a standalone window with no address bar or browser tabs, its own taskbar icon, and no console window. The local server runs invisibly in the background and stops automatically when you close the app window. Requires Chrome or Edge.

   Optional: right-click `make-desktop-shortcut.ps1` and choose **Run with PowerShell** to put a `YouTube Viewer` shortcut with the app icon on your desktop. If PowerShell blocks the script, run `powershell -ExecutionPolicy Bypass -File make-desktop-shortcut.ps1` from a terminal.

   **Taskbar icon / pinning:** the launcher tags the Chrome/Edge app window with our own AppUserModelID (`YouTubeViewer.App`) **and** a relaunch icon, display name and command, then keeps re-applying them. On every launch it also creates a per-user **Start menu** shortcut (`YouTube Viewer.lnk`) carrying the same AUMID and the Y icon — Windows 11 takes a running app's taskbar icon from the Start menu shortcut with that AUMID, so without this it falls back to Chrome's icon even though clicking the button correctly opens the app. If a pinned tile still shows a Chrome icon, unpin it, then right-click the running app's taskbar button and pin it again; if the icon still doesn't refresh, restart Explorer (`taskkill /f /im explorer.exe` then `start explorer.exe`). The desktop shortcut created by `make-desktop-shortcut.ps1` is optional and independent of this.

   **Option B - macOS, using the launcher script**

   Open `start-youtube-viewer.command`. It finds `python3` on your `PATH`, starts the server, and opens the page in your default browser. If Finder refuses to run it the first time, right-click the file and choose **Open**, or run this once in Terminal:

   ```bash
   chmod +x start-youtube-viewer.command
   ```

   If Python is missing, install Python 3 from [python.org](https://www.python.org/downloads/macos/) or with `brew install python`.

   **Option C - any operating system, from the command line**

   ```bash
   cd path/to/youtube-local-viewer
   python3 yt_server.py   # Windows: python yt_server.py
   ```

   Then open <http://127.0.0.1:8765/youtube-local-viewer.html> in your browser.

4. In standalone app mode (Option A), just close the app window - the server stops with it. In the other options, stop the server with `Ctrl+C` in the terminal running `start-youtube-viewer.command` (macOS/Linux) or `yt_server.py`.

> The page must be opened through `http://127.0.0.1:8765/`. Opening `youtube-local-viewer.html` directly as a `file://` URL will not work: the browser blocks the script API and the local endpoints.

> Port `8765` must be free. If another process is using it, stop that process before starting the server.

---

## Network requirements

The app has **two independent network paths**:

| Path | What it does | Controlled by |
| --- | --- | --- |
| **Browser** | Plays the actual video through the YouTube iframe | Your browser and the system proxy |
| **Local server** | Lists channel videos, fetches captions | The same system proxy, read by Python's standard library |

**Proxy configuration is a system concern.** This project does not own a proxy setting. It only checks the connection, reads whatever proxy the system exposes, and uses it. If no proxy is configured, both paths connect directly.

### Browser path

Video playback happens inside your browser, not in Python. Your browser must be able to reach `youtube.com` on its own.

- If YouTube is blocked or slow in your region, configure a proxy or VPN **at the system or browser level**.
- Ad blockers and privacy extensions can block the YouTube iframe. If you see a "blocked content" message, disable them for `127.0.0.1`.
- The **connection badge** in the bottom status bar reflects this path only. Click it to recheck:
  - Green - "Connected to YouTube": your browser can reach YouTube.
  - Red - "YouTube connection error": your browser cannot reach YouTube, even if the server can.

### Server path

`yt_server.py` uses `urllib.request.getproxies()` from the Python standard library. This reads the system proxy configuration and the usual `HTTPS_PROXY` / `HTTP_PROXY` environment variables in a platform-independent way. The setting is re-read every 15 seconds, so changing the system proxy takes effect without restarting the app.

The badge tooltip also reports the server path as **Server reachable directly** or **Server reachable via proxy**. If your environment uses a proxy configuration that Python cannot discover, set the standard proxy environment variables at the system or shell level.

### Reading the error messages

| Symptom | Likely cause |
| --- | --- |
| Badge is red, video will not load | Browser cannot reach YouTube. Check the system/browser proxy. |
| Badge is green, but "Load failed" in the sidebar | Server cannot reach YouTube. Check the system proxy configuration. |
| "Fetch failed" in the sentence playback panel | Server could not download captions for that video. |
| "Video unavailable" inside the player | The video itself is restricted, or the browser path is blocked. |

---

## Usage

- **Add videos:** paste one link or ID per line and click *Add to list*. Optionally append a custom title with `link | My title`.
- **Browse a channel:** open the *Channels* tab, paste a channel URL, `@handle` or `UC...` ID, then click *Load channel* (or press Enter) to save it and list its videos. Click a video to play it. Click *Load more videos* to page through the channel's full upload history.
- **Save a favorite:** click the ☆ star next to any playlist or channel video (it turns ★). Saved videos appear in the *Favorites* tab. Click a favorite to play it; click its ★ again to remove it from favorites.
- **Sentence mode (the core feature):** click the headphone icon — the prominent red button at the right of the control bar — and choose a caption language. The Recording tab opens in step-by-step shadowing mode; click *Play sentence* when you are ready to listen. Caption requests are retried automatically on transient failures. Press `C` to toggle it, or `Esc` to close the panel.
- **Shadow sentence by sentence:** the current sentence plays and pauses at its end. Click *Record*, wait for the 3-second countdown (button shows 3, 2, 1; click to cancel), say the whole sentence, then click *Stop*. The take is saved and stays on the current sentence — use ▶ / Next when you're ready for the next one. Up to 10 takes can be saved per sentence, shown as Rec1, Rec2, ... chips. Click a chip (or *Compare*) to play that take with the original; click the ✕ on a chip to delete it. Use ◀ / ▶ or type a sentence number to move between sentences; the shared play button in the navigation row replays the current sentence and turns into pause while it plays.
- **Dictation tab:** switch to *Dictation* to type each sentence instead of recording it.
- **Change speed:** pick a rate from the speed dropdown in the control bar (0.25x-2x). It is remembered in this browser; during comparison playback it temporarily returns to 1x.
- **Jump 10 seconds:** click *−10s* / *+10s* in the control bar, or press `J` / `L`. The jump is clamped to the start and end of the video.
- **Fullscreen:** click *Fullscreen* in the top bar. Press `Esc` or click *Exit fullscreen* to return.

---

## Files

| File | Purpose |
| --- | --- |
| `youtube-local-viewer.html` | The entire user interface and client-side logic |
| `yt_server.py` | Local HTTP server and YouTube data proxy |
| `start-youtube-viewer.command` | macOS / Linux launcher (double-clickable on macOS) |
| `start-youtube-viewer.bat` | Windows launcher - standalone app mode |
| `app-launcher.pyw` | Headless launcher: starts the server + Chrome/Edge app window, stops server on close |
| `win_aumid.py` | Windows helper: tags the window/shortcut with our AppUserModelID + relaunch icon/name/command and keeps the window icon refreshed so the taskbar shows our icon |
| `make-desktop-shortcut.pyw` | Python backend for the shortcut creator (icon + AppUserModelID) |
| `Start YouTube Viewer.vbs` | Double-click entry that runs the launcher with no console window |
| `make-desktop-shortcut.ps1` | One-time helper to create a desktop shortcut with the app icon |
| `app-icon-y.ico` | App icon used by the app window and desktop shortcut |
| `viewer-state.json` | Playlist, favorites, saved channels, and current video (shared across browsers) |
| `recordings/` | Recorded audio files (`.webm`) |

Before publishing to GitHub, consider adding `viewer-state.json`, `recordings/`, and `__pycache__/` to `.gitignore` so personal playlists and voice recordings are not committed.

---

## Limitations

- An internet connection to YouTube is required. The app does not download or cache video files.
- Caption availability depends on the video. Only videos with a caption track can show a transcript; automatic captions may be inaccurate.
- Comparison playback starts the original and your recording within tens of milliseconds, but it is not frame-accurate mixing.
- The original audio and your recording are played together; they are not merged into a single exported audio file.
- Up to 10 takes can be kept per sentence. Re-recording adds a new take instead of overwriting an earlier one.
- The local server serves only the page and its icon; other files in the folder (state, logs, browser profile) are not reachable over HTTP, and state-changing requests are accepted only from this page's own origin.

---

## Disclaimer

This is a personal, educational project and is not affiliated with or endorsed by YouTube. Use it in accordance with YouTube's Terms of Service.
