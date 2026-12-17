"""Local server for youtube-local-viewer.html: serves the page and proxies YouTube channel data."""
import http.server, socketserver, urllib.request, urllib.parse, json, re, os, sys, time, threading, html, hashlib, base64, xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = 8765

# ---- proxy: use the system-wide configuration exposed by Python's standard library ----
# Proxy setup is a system concern. This project only reads and uses it; it never
# hardcodes an address, and it has no project-local proxy setting of its own.
_proxy_state = {'proxy': None, 'ts': 0}
PROXY_TTL = 15  # re-read the system setting periodically so on/off changes are followed

def current_proxy():
    """Return the system proxy as seen by urllib, or None for a direct connection."""
    now = time.time()
    if now - _proxy_state['ts'] >= PROXY_TTL:
        proxies = urllib.request.getproxies()
        p = proxies.get('https') or proxies.get('http') or ''
        if p and '://' not in p:
            p = 'http://' + p
        _proxy_state.update(proxy=p or None, ts=now)
    return _proxy_state['proxy']

print(f'[yt-server] proxy: {current_proxy() or "none (direct)"} (system setting, reread every {PROXY_TTL}s)')

def opener():
    p = current_proxy()
    h = {'http': p, 'https': p} if p else {}
    return urllib.request.build_opener(urllib.request.ProxyHandler(h))

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

_cache = {'key': None, 'ver': None, 'ts': 0}
def _grab(pattern, text, label):
    """Pull one capture group out of a page, with a diagnosable error instead of
    a bare AttributeError when YouTube serves a consent wall / captcha / new layout."""
    m = re.search(pattern, text)
    if not m:
        raise RuntimeError('Could not find %s on the YouTube homepage (consent wall, captcha, proxy block, or site change)' % label)
    return m.group(1)

def yt_config():
    if _cache['key'] and time.time() - _cache['ts'] < 3600:
        return _cache['key'], _cache['ver']
    page = opener().open(urllib.request.Request('https://www.youtube.com/', headers=UA), timeout=15).read().decode('utf-8', 'ignore')
    key = _grab(r'"INNERTUBE_API_KEY":"([^"]+)"', page, 'INNERTUBE_API_KEY')
    ver = _grab(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', page, 'INNERTUBE_CLIENT_VERSION')
    _cache.update(key=key, ver=ver, ts=time.time())
    return key, ver

_hc = {'ok': None, 'ts': 0, 'detail': ''}
def youtube_health(force=False):
    """Real connectivity check to YouTube, cached for 15s to avoid hammering it."""
    now = time.time()
    if force:
        _proxy_state['ts'] = 0  # re-detect proxy immediately on forced check
    if not force and _hc['ok'] is not None and now - _hc['ts'] < 15:
        return {'ok': _hc['ok'], 'proxy': bool(current_proxy()), 'detail': _hc['detail']}
    ok, detail = False, ''
    try:
        r = opener().open(urllib.request.Request('https://www.youtube.com/', headers=UA), timeout=8)
        ok = 200 <= r.status < 400
        detail = 'HTTP %d' % r.status
    except Exception as e:
        detail = str(e)
    _hc.update(ok=ok, ts=now, detail=detail)
    return {'ok': ok, 'proxy': bool(current_proxy()), 'detail': detail}

def yt_api(endpoint, body):
    key, ver = yt_config()
    ctx = {'client': {'clientName': 'WEB', 'clientVersion': ver, 'hl': 'en', 'gl': 'US'}}
    body = dict(body); body['context'] = ctx
    req = urllib.request.Request(
        f'https://www.youtube.com/youtubei/v1/{endpoint}?key={key}',
        data=json.dumps(body).encode('utf-8'),
        headers={**UA, 'Content-Type': 'application/json'})
    return json.loads(opener().open(req, timeout=25).read().decode('utf-8'))

def walk(o):
    """Yield every dict in a nested JSON structure."""
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o, list):
        for x in o: yield from walk(x)

def parse_lockup(l):
    cid = l.get('contentId', '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}', cid):
        return None
    if l.get('contentType') != 'LOCKUP_CONTENT_TYPE_VIDEO':
        return None
    meta = l.get('metadata', {}).get('lockupMetadataViewModel', {})
    title = meta.get('title', {}).get('content', '')
    if not title:
        parts = meta.get('metadata', {}).get('contentMetadataViewModel', {}).get('metadataRows', [])
        for row in parts:
            for p in row.get('metadataParts', []):
                t = p.get('text', {}).get('content')
                if t: title = t; break
    src = l.get('contentImage', {}).get('thumbnailViewModel', {}).get('image', {}).get('sources', [])
    thumb = src[0]['url'] if src else f'https://i.ytimg.com/vi/{cid}/mqdefault.jpg'
    dur = ''
    for ov in l.get('contentImage', {}).get('thumbnailViewModel', {}).get('overlays', []):
        for b in ov.get('thumbnailBottomOverlayViewModel', {}).get('badges', []):
            t = b.get('thumbnailBadgeViewModel', {}).get('text')
            if t and ':' in t: dur = t
    return {'id': cid, 'title': title, 'thumb': thumb, 'duration': dur}

def find_videos(data):
    out, seen = [], set()
    for d in walk(data):
        l = d.get('lockupViewModel')
        if l:
            v = parse_lockup(l)
            if v and v['id'] not in seen:
                seen.add(v['id']); out.append(v)
        # classic layout fallback (a separate dict, so check it independently
        # rather than skipping the whole node when lockupViewModel is absent)
        r = d.get('videoRenderer')
        if r and r.get('videoId'):
            vid = r['videoId']
            if vid not in seen:
                title = ''.join(x.get('text', '') for x in r.get('title', {}).get('runs', [])) or r.get('title', {}).get('simpleText', '')
                out.append({'id': vid, 'title': title,
                            'thumb': f'https://i.ytimg.com/vi/{vid}/mqdefault.jpg',
                            'duration': r.get('lengthText', {}).get('simpleText', '')})
                seen.add(vid)
    return out

_ch_meta_cache = {}  # resolved channel id -> display name

def channel_meta(raw):
    """Resolve a channel input to (id, display_name). The name comes from the
    channel page's og:title, so pasting a link shows a clean title instead of a URL."""
    raw = (raw or '').strip()
    m = re.search(r'(UC[A-Za-z0-9_-]{22})', raw)
    if m:
        cid = m.group(1)
        return cid, _ch_meta_cache.get(cid, '')
    # @handle / /c/ /user/ -> fetch the channel page and read its externalId
    url = None
    if raw.startswith('http'):
        url = raw
    elif raw.startswith('@') or raw.startswith('c/') or raw.startswith('user/'):
        url = 'https://www.youtube.com/' + raw.lstrip('/')
    if url:
        try:
            page = opener().open(urllib.request.Request(url, headers=UA), timeout=20).read().decode('utf-8', 'ignore')
            cid = None
            m = re.search(r'"externalId":"(UC[A-Za-z0-9_-]{22})"', page)
            if m: cid = m.group(1)
            if not cid:
                m = re.search(r'"browseId":"(UC[A-Za-z0-9_-]{22})"', page)
                if m: cid = m.group(1)
            name = ''
            nm = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', page)
            if not nm:
                nm = re.search(r'<meta[^>]+content="([^"]*)"[^>]+property="og:title"', page)
            if nm:
                name = html.unescape(nm.group(1)).strip()
                name = re.sub(r'\s*-\s*YouTube\s*$', '', name).strip()
            if not name:
                tm = re.search(r'<title>([^<]*)</title>', page)
                if tm:
                    name = re.sub(r'\s*-\s*YouTube\s*$', '', html.unescape(tm.group(1))).strip()
            if cid and name:
                _ch_meta_cache[cid] = name
            return cid or raw, name
        except Exception as e:
            print(f'[yt-server] resolve channel failed: {str(e)}', flush=True)
    return raw, ''

def channel_id(raw):
    """Backwards-compatible id-only helper."""
    return channel_meta(raw)[0]

_ch_tokens = {}  # channel id -> continuation token for incremental "load more"

def channel_uploads_playlist(bid):
    """UC... channel id -> VLUU... uploads playlist browse id.
    A channel's Uploads playlist is paginated (100 videos/page), unlike the
    channel home grid, which no longer exposes usable continuation tokens.
    """
    if re.fullmatch(r'UC[A-Za-z0-9_-]{22}', bid or ''):
        return 'VLUU' + bid[2:]
    return bid  # already a playlist id or an unknown form - use as-is

def get_channel_videos(bid, pages=2, token=None):
    """Fetch up to `pages` batches from the channel's Uploads playlist.
    If `token` is given, continue from it. Returns (videos, next_token)."""
    plid = channel_uploads_playlist(bid)
    videos, seen = [], set()
    for i in range(pages):
        # A continuation request must NOT carry browseId, or YouTube returns the first page again.
        body = {'continuation': token} if token else {'browseId': plid}
        data = yt_api('browse', body)
        for v in find_videos(data):
            if v['id'] not in seen:
                seen.add(v['id']); videos.append(v)
        token = videos_page_token(data)
        if not token: break
    return videos, token

def videos_page_token(data):
    """Find the continuation token for the video list.
    Uploads playlists use the new ViewModel structure:
      continuationItemViewModel.continuationCommand.innertubeCommand.continuationCommand.token
    Older channel grids use:
      continuationItemRenderer.continuationEndpoint.continuationCommand.token
    """
    candidates = []
    def walk(o):
        if isinstance(o, dict):
            if 'continuationItemViewModel' in o:
                vm = o['continuationItemViewModel'] or {}
                inner = (vm.get('continuationCommand') or {}).get('innertubeCommand') or {}
                cc = inner.get('continuationCommand') or vm.get('continuationCommand') or {}
                if cc.get('token'): candidates.append(cc['token'])
            if 'continuationItemRenderer' in o:
                cir = o['continuationItemRenderer'] or {}
                ce = cir.get('continuationEndpoint') or {}
                cc = ce.get('continuationCommand') or cir.get('continuationCommand') or {}
                if cc.get('token'): candidates.append(cc['token'])
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(data)
    seen = set(); uniq = []
    for t in candidates:
        if t not in seen: seen.add(t); uniq.append(t)
    return uniq[-1] if uniq else None

_cap_cache = {}  # (videoId, lang) -> cues, avoids re-downloading

def player_info(vid):
    """Get video player data using the ANDROID client (carries caption tracks)."""
    key, _ = yt_config()
    ctx = {'client': {'clientName': 'ANDROID', 'clientVersion': '20.10.38', 'hl': 'en', 'gl': 'US'}}
    req = urllib.request.Request(
        f'https://www.youtube.com/youtubei/v1/player?key={key}',
        data=json.dumps({'context': ctx, 'videoId': vid}).encode('utf-8'),
        headers={**UA, 'Content-Type': 'application/json'})
    return json.loads(opener().open(req, timeout=25).read().decode('utf-8'))

def caption_tracks(vid):
    # The player response sometimes omits captionTracks on the first request.
    # Retry a few times before telling the browser the video has no captions.
    for attempt in range(3):
        if attempt: time.sleep(0.4 * attempt)
        try:
            d = player_info(vid)
        except Exception:
            continue
        tracks = d.get('captions', {}).get('playerCaptionsTracklistRenderer', {}).get('captionTracks', [])
        out, by_code = [], {}
        for t in tracks:
            code = t.get('languageCode', '')
            if not code: continue
            kind = t.get('kind', '')
            item = {'code': code, 'name': t.get('name', {}).get('simpleText') or _text(t.get('name')), 'auto': kind == 'asr', 'url': t.get('baseUrl', '')}
            if code not in by_code:
                by_code[code] = item; out.append(item)
            elif by_code[code]['auto'] and not item['auto']:
                i = out.index(by_code[code]); out[i] = item; by_code[code] = item
        if out: return out
    return []

def _ms(value):
    """Caption timestamps are milliseconds: tolerate missing/empty/non-numeric."""
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0

def parse_caption_xml(xml_text):
    root = ET.fromstring(xml_text)
    cues = []
    for p in root.iter('p'):
        t = _ms(p.get('t'))
        dur = _ms(p.get('d'))
        parts = []
        for s in p.iter('s'):
            parts.append(''.join(s.itertext()))
        if not parts and p.text: parts.append(p.text)
        txt = ''.join(parts).replace('\u200b', '').replace('\ufeff', '')
        txt = html.unescape(txt)
        txt = re.sub(r'\s+', ' ', txt).strip()
        if txt: cues.append({'t': t / 1000.0, 'd': dur / 1000.0, 'text': txt})
    # XML may repeat the same line as separate styled <p> nodes; keep one per (time, text)
    seen, out = set(), []
    for c in cues:
        k = (round(c['t'], 2), c['text'])
        if k in seen: continue
        seen.add(k); out.append(c)
    return out

def get_captions(vid, lang=None):
    tracks = caption_tracks(vid)
    if not tracks: return {'ok': False, 'error': 'no captions'}
    if not lang:
        return {'ok': True, 'langs': [{'code': x['code'], 'name': x['name'], 'auto': x['auto']} for x in tracks]}
    chosen = next((x for x in tracks if x['code'] == lang and not x['auto']), None) or next((x for x in tracks if x['code'] == lang), None)
    if not chosen: return {'ok': False, 'error': 'language not found'}
    ck = (vid, chosen['code'] + ('_asr' if chosen['auto'] else ''))
    if ck in _cap_cache: return {'ok': True, 'lang': chosen['code'], 'cues': _cap_cache[ck]}
    # Caption XML downloads can fail transiently; retry before surfacing an error.
    cues, last_exc = [], None
    for attempt in range(3):
        if attempt: time.sleep(0.4 * attempt)
        try:
            xml_text = opener().open(urllib.request.Request(chosen['url'], headers=UA), timeout=25).read().decode('utf-8', 'ignore')
            cues = parse_caption_xml(xml_text)
            break
        except Exception as e:
            last_exc = e
    if last_exc is not None and not cues: raise last_exc
    if len(_cap_cache) >= 100:  # keep memory bounded in long sessions
        try: _cap_cache.pop(next(iter(_cap_cache)))
        except Exception: pass
    _cap_cache[ck] = cues
    return {'ok': True, 'lang': chosen['code'], 'cues': cues}

def _text(obj):
    if not obj: return ''
    if 'simpleText' in obj: return obj['simpleText']
    if 'content' in obj: return obj['content']
    return ''.join(x.get('text', '') for x in obj.get('runs', []))

def search_channels(q):
    data = yt_api('search', {'query': q, 'maxResults': 12})
    out, seen = [], set()
    for d in walk(data):
        for key in ('channelRenderer', 'channelLockupViewModel'):
            c = d.get(key)
            if not c: continue
            if key == 'channelRenderer':
                cid = c.get('channelId')
                title = _text(c.get('title'))
                subs = _text(c.get('videoCountText')) or _text(c.get('subscriberCountText'))
                thumbs = c.get('thumbnail', {}).get('thumbnails', [])
                thumb = ('https:' + thumbs[-1]['url']) if thumbs and thumbs[-1].get('url', '').startswith('//') else (thumbs[-1].get('url') if thumbs else '')
            else:
                cid = c.get('contentId')
                title = _text(c.get('metadata', {}).get('lockupMetadataViewModel', {}).get('title'))
                subs = ''
                thumbs = c.get('contentImage', {}).get('thumbnailViewModel', {}).get('image', {}).get('sources', [])
                thumb = thumbs[0].get('url', '') if thumbs else ''
            if cid and cid.startswith('UC') and cid not in seen:
                seen.add(cid); out.append({'id': cid, 'name': title, 'subs': subs, 'thumb': thumb})
    return out

STATE_FILE = os.path.join(ROOT, 'viewer-state.json')
REC_DIR = os.path.join(ROOT, 'recordings')
os.makedirs(REC_DIR, exist_ok=True)

def rec_file(rec_id):
    """Map a recording id to a safe file path (id is a hash, no user input in path)."""
    if not re.fullmatch(r'[A-Za-z0-9_-]+', rec_id or ''):
        return None
    return os.path.join(REC_DIR, rec_id + '.webm')

def recording_mime(raw):
    """Detect the real container so Safari's MP4 recordings play back correctly."""
    if len(raw) >= 8 and raw[4:8] == b'ftyp':
        return 'audio/mp4'
    if len(raw) >= 4 and raw[:4] == b'\x1a\x45\xdf\xa3':
        return 'audio/webm'
    return 'audio/webm'

def load_state():
    try:
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except Exception as e:
        print(f'[yt-server] load state failed: {str(e)}', flush=True)
        return {}

_state_lock = threading.Lock()

def save_state(obj):
    # The server is threaded: two simultaneous POSTs used to share the same
    # .tmp file and could fail on os.replace.
    with _state_lock:
        tmp = STATE_FILE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        os.replace(tmp, STATE_FILE)

# --- local-only hardening -------------------------------------------------
# Nothing under ROOT other than the page and its icon should be reachable over
# HTTP. Without this, any web page the user visits could fetch viewer-state.json,
# launcher.log, or the browser profile directory from this loopback server.
STATIC_ALLOW = {'/youtube-local-viewer.html', '/app-icon-y.ico'}
ALLOWED_ORIGINS = {f'http://127.0.0.1:{PORT}', f'http://localhost:{PORT}'}
MAX_BODY = 15 * 1024 * 1024  # base64 audio uploads; generous but bounded

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def _origin_ok(self):
        """Reject state-changing requests from other origins (CSRF). Requests
        without an Origin header (curl, same-origin form) are allowed."""
        origin = self.headers.get('Origin')
        return not origin or origin.rstrip('/') in ALLOWED_ORIGINS

    def _body(self):
        """Read a bounded request body; None means invalid or oversized."""
        try:
            n = int(self.headers.get('Content-Length', '0'))
        except (ValueError, TypeError):
            return None
        if n < 0 or n > MAX_BODY:
            return None
        return self.rfile.read(n)

    def do_POST(self):
        if not self._origin_ok():
            self._json({'ok': False, 'error': 'forbidden origin'}, 403)
            return
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == '/api/state':
            raw = self._body()
            if raw is None:
                self._json({'ok': False, 'error': 'invalid or oversized payload'}, 413)
                return
            try:
                obj = json.loads(raw.decode('utf-8'))
                save_state(obj)
                self._json({'ok': True})
            except Exception as e:
                self._json({'ok': False, 'error': str(e)}, 500)
            return
        if parsed.path == '/api/recording':
            raw = self._body()
            if raw is None:
                self._json({'ok': False, 'error': 'invalid or oversized payload'}, 413)
                return
            try:
                obj = json.loads(raw.decode('utf-8'))
                rec_id = obj.get('id', '')
                data = obj.get('data', '')
                path = rec_file(rec_id)
                if not path:
                    self._json({'ok': False, 'error': 'invalid id'}, 400)
                    return
                if ',' in data:  # strip data URL prefix "data:audio/...;base64,..."
                    data = data.split(',', 1)[1]
                raw = base64.b64decode(data)
                if not raw:
                    self._json({'ok': False, 'error': 'empty audio'}, 400)
                    return
                tmp = path + '.tmp'
                with open(tmp, 'wb') as f:
                    f.write(raw)
                os.replace(tmp, path)
                self._json({'ok': True, 'size': len(raw)})
            except Exception as e:
                self._json({'ok': False, 'error': str(e)}, 500)
            return
        self._json({'ok': False, 'error': 'not found'}, 404)

    def do_DELETE(self):
        if not self._origin_ok():
            self._json({'ok': False, 'error': 'forbidden origin'}, 403)
            return
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == '/api/recording':
            params = urllib.parse.parse_qs(parsed.query)
            rec_id = params.get('id', [''])[0]
            path = rec_file(rec_id)
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except Exception as e:
                    self._json({'ok': False, 'error': str(e)}, 500)
                    return
            self._json({'ok': True})
            return
        self._json({'ok': False, 'error': 'not found'}, 404)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        if parsed.path == '/api/health':
            try:
                force = params.get('force', ['0'])[0] == '1'
                self._json(youtube_health(force))
            except Exception as e:
                self._json({'ok': False, 'detail': str(e)})
            return
        if parsed.path == '/api/videos':
            try:
                pages = min(max(int(params.get('pages', ['2'])[0]), 1), 20)
            except (TypeError, ValueError):
                self._json({'ok': False, 'error': 'invalid pages parameter'}, 400)
                return
            bid, chname = channel_meta(params.get('id', [''])[0])
            more = params.get('more', ['0'])[0] == '1'
            token = _ch_tokens.get(bid) if more else None
            try:
                vids, token = get_channel_videos(bid, pages, token)
                _ch_tokens[bid] = token  # None means no more pages
                self._json({'ok': True, 'channel': bid, 'channelName': chname, 'videos': vids, 'more': bool(token)})
            except Exception as e:
                self._json({'ok': False, 'error': str(e)}, 500)
            return
        if parsed.path == '/api/channelname':
            raw = params.get('id', [''])[0]
            try:
                cid, name = channel_meta(raw)
                self._json({'ok': True, 'channel': cid, 'channelName': name})
            except Exception as e:
                self._json({'ok': False, 'error': str(e)}, 500)
            return
        if parsed.path == '/api/search':
            q = params.get('q', [''])[0]
            try:
                self._json({'ok': True, 'channels': search_channels(q)})
            except Exception as e:
                self._json({'ok': False, 'error': str(e)}, 500)
            return
        if parsed.path == '/api/state':
            self._json({'ok': True, 'state': load_state()})
            return
        if parsed.path == '/api/captions':
            vid = params.get('v', [''])[0]
            lang = params.get('lang', [None])[0]
            try:
                self._json(get_captions(vid, lang))
            except Exception as e:
                self._json({'ok': False, 'error': str(e)}, 500)
            return
        if parsed.path == '/api/recording':
            rec_id = params.get('id', [''])[0]
            path = rec_file(rec_id)
            if not path or not os.path.exists(path):
                self._json({'ok': False, 'error': 'not found'}, 404)
                return
            try:
                with open(path, 'rb') as f:
                    raw = f.read()
                self.send_response(200)
                self.send_header('Content-Type', recording_mime(raw))
                self.send_header('Content-Length', str(len(raw)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(raw)
            except Exception as e:
                self._json({'ok': False, 'error': str(e)}, 500)
            return
        # Static files: only the page and its icon. Never serve state, logs,
        # recordings directory listings, or the .app-profile browser data.
        if parsed.path in ('/', '/index.html'):
            self.path = '/youtube-local-viewer.html'
            parsed = urllib.parse.urlparse(self.path)
        if parsed.path in STATIC_ALLOW:
            return super().do_GET()
        self.send_error(403, 'Forbidden')

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        first = str(args[0]) if args else ''
        if '/api/' in first and 'favicon.ico' not in first:
            super().log_message(fmt, *args)

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

def _process_alive(pid):
    """Check whether a process still exists. Unsafe to tell -> assume alive."""
    if os.name != 'nt':
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = ctypes.c_ulong(0)
            ok = k.GetExitCodeProcess(h, ctypes.byref(code))
            return bool(ok) and code.value == 259  # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    except Exception:
        return True


if __name__ == '__main__':
    # When started by app-launcher.pyw, exit together with the launcher. A
    # force-killed launcher would otherwise leave this server orphaned on port
    # 8765. Manual `python yt_server.py` runs pass no PID and are unaffected.
    launcher_pid = None
    if '--launcher-pid' in sys.argv:
        try:
            launcher_pid = int(sys.argv[sys.argv.index('--launcher-pid') + 1])
        except (ValueError, IndexError):
            launcher_pid = None
    if launcher_pid:
        def _watch_launcher():
            while True:
                time.sleep(1.5)
                if not _process_alive(launcher_pid):
                    os._exit(0)
        threading.Thread(target=_watch_launcher, daemon=True).start()
    with Server(('127.0.0.1', PORT), Handler) as httpd:
        print(f'[yt-server] serving http://127.0.0.1:{PORT}/youtube-local-viewer.html')
        httpd.serve_forever()
