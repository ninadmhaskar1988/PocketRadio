import gc
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from urllib.parse import urlparse
import requests
import webview

# Windows Auto-Ducking (pycaw) optional import so app stays stable if missing
try:
    import comtypes
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
    PYCAW_AVAILABLE = True
except Exception:
    PYCAW_AVAILABLE = False


RADIO_API_MIRRORS = [
    "https://de1.api.radio-browser.info",
    "https://nl1.api.radio-browser.info",
    "https://at1.api.radio-browser.info",
    "https://all.api.radio-browser.info",
]

ALLOWED_STATE_KEYS = {"volume", "auto_duck", "favorites", "custom_stations", "last_station"}
VALID_BANDS = {"FM", "AM", "WEB"}
MAX_RECORDING_BYTES = 500 * 1024 * 1024  # 500 MB safety cap per recording
DEFAULT_WINDOW_SIZE = [1080, 720]

# City / keyword hints to auto-fill blank Indian state fields (word-boundary matched)
INDIAN_STATE_HINTS = [
    ("Maharashtra", [
        "maharashtra", "mumbai", "bombay", "pune", "nagpur", "nashik", "nasik",
        "kolhapur", "satara", "sangli", "solapur", "ratnagiri", "sindhudurg",
        "jalgaon", "dhule", "akola", "amravati", "aurangabad", "sambhajinagar",
        "chhatrapati sambhajinagar", "parbhani", "nanded", "beed", "latur",
        "osmanabad", "dharashiv", "ahmednagar", "ahilyanagar", "chandrapur",
        "thane", "navi mumbai", "wardha", "yavatmal", "buldhana", "konkan",
        "marathi", "asmita vahini",
    ]),
    ("Delhi", ["delhi", "new delhi", "indraprastha", "ncr"]),
    ("Karnataka", ["karnataka", "bengaluru", "bangalore", "mysuru", "mysore", "mangalore", "mangaluru", "hubli", "dharwad", "belgaum", "kannada"]),
    ("Tamil Nadu", ["tamil nadu", "tamilnadu", "chennai", "madras", "coimbatore", "madurai", "trichy", "tiruchirappalli", "salem", "tirunelveli", "puducherry", "tamil"]),
    ("Kerala", ["kerala", "kochi", "cochin", "trivandrum", "thiruvananthapuram", "kozhikode", "calicut", "thrissur", "kannur", "kollam", "malayalam"]),
    ("Telangana", ["telangana", "hyderabad", "warangal", "nizamabad", "karimnagar"]),
    ("Andhra Pradesh", ["andhra", "vijayawada", "visakhapatnam", "vizag", "tirupati", "guntur", "kurnool", "nellore", "rajahmundry"]),
    ("Gujarat", ["gujarat", "ahmedabad", "surat", "vadodara", "baroda", "rajkot", "bhavnagar", "jamnagar", "bhuj", "gujarati"]),
    ("West Bengal", ["west bengal", "kolkata", "calcutta", "siliguri", "durgapur", "asansol", "howrah", "darjeeling", "bengali", "bangla"]),
    ("Punjab", ["punjab", "amritsar", "ludhiana", "jalandhar", "patiala", "bathinda", "chandigarh", "punjabi", "gurbani", "harmandir"]),
    ("Uttar Pradesh", ["uttar pradesh", "lucknow", "kanpur", "varanasi", "banaras", "agra", "prayagraj", "allahabad", "noida", "ghaziabad", "meerut", "gorakhpur", "bareilly", "mathura"]),
    ("Rajasthan", ["rajasthan", "jaipur", "jodhpur", "udaipur", "kota", "ajmer", "bikaner", "rajasthani"]),
    ("Madhya Pradesh", ["madhya pradesh", "bhopal", "indore", "gwalior", "jabalpur", "ujjain", "rewa"]),
    ("Bihar", ["bihar", "patna", "gaya", "bhagalpur", "muzaffarpur", "darbhanga", "bhojpuri", "maithili"]),
    ("Odisha", ["odisha", "orissa", "bhubaneswar", "cuttack", "puri", "rourkela", "sambalpur", "odia", "oriya"]),
    ("Assam", ["assam", "guwahati", "dibrugarh", "silchar", "jorhat", "tezpur", "assamese"]),
    ("Goa", ["goa", "panaji", "panjim", "margao", "konkani"]),
    ("Haryana", ["haryana", "gurugram", "gurgaon", "faridabad", "rohtak", "hisar", "ambala", "haryanvi"]),
    ("Jammu & Kashmir", ["jammu", "kashmir", "srinagar", "leh", "ladakh", "kashmiri", "dogri"]),
    ("Himachal Pradesh", ["himachal", "shimla", "dharamshala", "manali", "mandi", "kangra"]),
    ("Uttarakhand", ["uttarakhand", "dehradun", "haridwar", "nainital", "almora", "haldwani", "garhwali", "kumaoni"]),
    ("Jharkhand", ["jharkhand", "ranchi", "jamshedpur", "dhanbad", "bokaro"]),
    ("Chhattisgarh", ["chhattisgarh", "raipur", "bilaspur", "jagdalpur", "durg"]),
    ("North East", ["manipur", "imphal", "shillong", "meghalaya", "aizawl", "mizoram", "kohima", "nagaland", "agartala", "tripura", "gangtok", "sikkim", "itanagar", "arunachal"]),
]

INDIAN_LANG_HINTS = [
    ("Marathi", ["marathi", "asmita", "abhang", "lavani", "maayboli"]),
    ("Hindi", ["hindi", "bollywood", "vividh bharati", "bhajan", "ghazal", "kishore", "lata", "rafi", "mirchi", "ishq"]),
    ("Tamil", ["tamil", "kollywood", "ilayaraja", "arr", "chennai"]),
    ("Telugu", ["telugu", "tollywood", "hyderabad"]),
    ("Malayalam", ["malayalam", "mollywood", "kochi", "kerala"]),
    ("Kannada", ["kannada", "sandalwood", "bengaluru"]),
    ("Punjabi", ["punjabi", "gurbani", "kirtan", "bhangra"]),
    ("Gujarati", ["gujarati", "garba", "ahmedabad", "surat"]),
    ("Bengali", ["bengali", "bangla", "rabindra", "kolkata"]),
    ("English", ["english", "radio one", "indie", "rock", "jazz", "western"]),
    ("Urdu", ["urdu", "qawwali"]),
    ("Odia", ["odia", "oriya"]),
    ("Assamese", ["assamese"]),
    ("Bhojpuri", ["bhojpuri"]),
    ("Konkani", ["konkani"]),
    ("Sanskrit", ["sanskrit", "veda", "mantra"]),
]

# Precompiled word-boundary regexes prevent false substring matches (e.g. "gaya" in "gayatri")
_STATE_PATTERNS = [
    (
        canonical,
        re.compile(r"\b(?:" + "|".join(re.escape(k.strip()) for k in keywords) + r")\b", re.IGNORECASE),
    )
    for canonical, keywords in INDIAN_STATE_HINTS
]

_LANG_PATTERNS = [
    (
        lang_name,
        re.compile(r"\b(?:" + "|".join(re.escape(k.strip()) for k in keywords) + r")\b", re.IGNORECASE),
    )
    for lang_name, keywords in INDIAN_LANG_HINTS
]


def is_valid_http_url(url):
    if not isinstance(url, str):
        return False
    u = url.strip()
    if not u or len(u) > 2048:
        return False
    try:
        parsed = urlparse(u)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def safe_bitrate(val):
    try:
        b = int(val)
        return b if 0 <= b <= 10000 else 128
    except Exception:
        return 128


def get_app_data_dir():
    """Store state.json and station cache safely next to exe or script."""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(base, "data")
    os.makedirs(data_dir, exist_ok=True)
    return data_dir


def get_default_recordings_dir():
    """Prefer D:\\RadioRecordings if D: drive exists, else user Music folder."""
    if os.path.exists("D:\\"):
        path = r"D:\RadioRecordings"
    else:
        path = os.path.join(os.path.expanduser("~"), "Music", "PocketRadioRecordings")
    os.makedirs(path, exist_ok=True)
    return path


def extract_band_and_freq(name, tags):
    """Extract AM/FM band and MHz/kHz frequency from Indian station name and tags."""
    text = f"{name or ''} {tags or ''}"
    lower = text.lower()

    m_fm_dec = re.search(r"\b(8[7-9]|9\d|10[0-8])\.(\d)\b", lower)
    if m_fm_dec:
        val = float(f"{m_fm_dec.group(1)}.{m_fm_dec.group(2)}")
        if 87.5 <= val <= 108.0:
            return "FM", f"{val:.1f} MHz", val

    m_fm_int = re.search(r"\b(8[8-9]|9\d|10[0-8])\s*(?:mhz|fm)\b", lower)
    if m_fm_int:
        val = float(m_fm_int.group(1))
        return "FM", f"{val:.1f} MHz", val

    m_am_1 = re.search(r"\b(5[2-9]\d|[6-9]\d\d|1[0-7]\d\d)\s*(?:khz|am|mw)\b", lower)
    if m_am_1:
        return "AM", f"{m_am_1.group(1)} kHz", None

    m_am_2 = re.search(r"\b(?:am|mw)\s*(5[2-9]\d|[6-9]\d\d|1[0-7]\d\d)\b", lower)
    if m_am_2:
        return "AM", f"{m_am_2.group(1)} kHz", None

    if re.search(r"\bfm\b", lower):
        return "FM", "FM BAND", None

    if re.search(r"\b(am|medium\s*wave|shortwave|mw|sw|akashvani|all india radio)\b", lower):
        return "AM", "AM / AIR", None

    return "WEB", "ONLINE", None


def normalize_indian_state(raw_state, name, tags):
    cleaned = (raw_state or "").strip()
    search_blob = f"{cleaned} {name or ''} {tags or ''}"

    for canonical, pattern in _STATE_PATTERNS:
        if pattern.search(search_blob):
            return canonical

    if cleaned and len(cleaned) <= 32:
        return cleaned.title()
    return "All India"


def normalize_indian_languages(raw_lang, name, tags):
    found = []
    if raw_lang:
        for part in re.split(r"[,;/|]+", raw_lang):
            p = part.strip().title()
            if p and p not in found:
                found.append(p)

    if not found:
        blob = f"{name or ''} {tags or ''}"
        for lang_name, pattern in _LANG_PATTERNS:
            if pattern.search(blob):
                found.append(lang_name)
                if len(found) >= 2:
                    break

    if not found:
        return "Hindi / Multi"
    return ", ".join(found[:3])


class LiveRecorder:
    def __init__(self, save_dir):
        self.save_dir = save_dir
        self.is_recording = False
        self.current_file = ""
        self._thread = None
        self._lock = threading.Lock()
        self._active_resp = None
        self.bytes_written = 0
        self.last_error = ""

    def start(self, stream_url, station_name):
        with self._lock:
            if self.is_recording:
                return {"ok": False, "error": "Recording already running", "path": self.current_file}

            if not is_valid_http_url(stream_url):
                return {"ok": False, "error": "Invalid stream URL (http/https required).", "path": ""}

            lower_url = stream_url.strip().lower()
            if ".m3u8" in lower_url:
                return {
                    "ok": False,
                    "error": "HLS (.m3u8) streams direct MP3 madhe record hot nahit. Direct MP3/AAC station try kara.",
                    "path": "",
                }

            try:
                os.makedirs(self.save_dir, exist_ok=True)
            except Exception as exc:
                return {"ok": False, "error": f"Folder error: {exc}", "path": ""}

            safe_name = re.sub(r"[^A-Za-z0-9 _-]+", "", station_name or "Radio").strip()
            safe_name = re.sub(r"\s+", "_", safe_name)[:36] or "Radio"
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = os.path.join(self.save_dir, f"{safe_name}_{ts}.mp3")

            self.is_recording = True
            self.current_file = filepath
            self.bytes_written = 0
            self.last_error = ""
            self._active_resp = None

            self._thread = threading.Thread(
                target=self._record_loop,
                args=(stream_url.strip(), filepath),
                daemon=True,
            )
            self._thread.start()
            return {"ok": True, "path": filepath}

    def _record_loop(self, stream_url, filepath):
        headers = {
            "User-Agent": "PocketRadioIndia/2.2",
            "Icy-MetaData": "0",
        }
        resp = None
        try:
            resp = requests.get(stream_url, headers=headers, stream=True, timeout=12)
            with self._lock:
                self._active_resp = resp
            resp.raise_for_status()

            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" in ctype:
                raise ValueError("Server returned webpage instead of audio stream.")

            with open(filepath, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    if not self.is_recording:
                        break
                    if chunk:
                        if self.bytes_written + len(chunk) > MAX_RECORDING_BYTES:
                            self.last_error = "500 MB recording cap reached — auto saved."
                            break
                        f.write(chunk)
                        self.bytes_written += len(chunk)
        except Exception as exc:
            # Ignore socket-closed errors triggered intentionally by stop()
            if self.is_recording:
                self.last_error = str(exc)
        finally:
            with self._lock:
                self.is_recording = False
                self._active_resp = None
            if resp is not None:
                try:
                    resp.close()
                except Exception:
                    pass
            # Clean up empty 0-byte file if recording failed immediately
            if self.bytes_written == 0 and filepath and os.path.exists(filepath):
                try:
                    os.remove(filepath)
                except Exception:
                    pass

    def stop(self):
        with self._lock:
            was_recording = self.is_recording
            self.is_recording = False
            resp = self._active_resp
            self._active_resp = None

        # Close active stream outside lock so _record_loop unblocks immediately
        if resp is not None:
            try:
                resp.close()
            except Exception:
                pass

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)

        return {
            "ok": True,
            "was_recording": was_recording,
            "path": self.current_file,
            "size_kb": round(self.bytes_written / 1024, 1),
            "error": self.last_error,
        }


class PocketRadioAPI:
    def __init__(self):
        self._window = None
        self._stop_event = threading.Event()
        self._shutdown_lock = threading.Lock()
        self._shutdown_done = False

        self._data_dir = get_app_data_dir()
        self._state_path = os.path.join(self._data_dir, "state.json")
        self._india_cache_path = os.path.join(self._data_dir, "india_stations_cache.json")
        self.state = self._load_state()
        self.recorder = LiveRecorder(self.state["recordings_dir"])
        self._auto_duck_enabled = bool(self.state.get("auto_duck", True))
        self._playback_active = False
        self._is_mini = False
        self._is_maximized = False
        self._normal_size = list(DEFAULT_WINDOW_SIZE)
        self._duck_thread = None

        # Non-blocking window worker to prevent WinForms/WebView2 deadlocks
        self._win_lock = threading.Lock()
        self._win_event = threading.Event()
        self._pending_resize = None
        self._pending_mode = None
        self._pending_action = None
        self._win_thread = None

    def set_initial_normal_size(self, width, height):
        self._normal_size = [int(width), int(height)]

    def attach_window(self, window):
        self._window = window
        if self._win_thread is None:
            self._win_thread = threading.Thread(target=self._window_worker, daemon=True)
            self._win_thread.start()
        if PYCAW_AVAILABLE and self._duck_thread is None:
            self._duck_thread = threading.Thread(target=self._auto_duck_loop, daemon=True)
            self._duck_thread.start()

    def shutdown(self):
        with self._shutdown_lock:
            if self._shutdown_done:
                return
            self._shutdown_done = True

        self._stop_event.set()
        self._win_event.set()
        if self.recorder.is_recording:
            self.recorder.stop()
        self.state["window_size"] = [int(self._normal_size[0]), int(self._normal_size[1])]
        self._save_state_to_disk()

    def _notify_js(self, js_code):
        if self._window and not self._stop_event.is_set():
            try:
                self._window.evaluate_js(js_code)
            except Exception:
                pass

    # ---------- Async Window Worker ----------
    def _window_worker(self):
        while not self._stop_event.is_set():
            self._win_event.wait(timeout=0.5)
            self._win_event.clear()

            while not self._stop_event.is_set():
                with self._win_lock:
                    action = self._pending_action
                    self._pending_action = None
                    mode = self._pending_mode
                    self._pending_mode = None
                    resize_target = self._pending_resize
                    self._pending_resize = None

                if action is None and mode is None and resize_target is None:
                    break

                if not self._window:
                    continue

                time.sleep(0.025)

                try:
                    if action == "close":
                        self.shutdown()
                        self._window.destroy()
                        return

                    if action == "minimize":
                        self._window.minimize()
                        continue

                    if action == "toggle_max":
                        if self._is_mini:
                            continue
                        if self._is_maximized:
                            self._window.restore()
                            self._is_maximized = False
                            time.sleep(0.04)
                            w, h = self._normal_size
                            self._window.resize(int(w), int(h))
                        else:
                            try:
                                cur_w, cur_h = int(self._window.width), int(self._window.height)
                                if cur_w >= 680 and cur_h >= 520:
                                    self._normal_size = [cur_w, cur_h]
                            except Exception:
                                pass
                            self._window.maximize()
                            self._is_maximized = True
                        self._notify_js(
                            f"window.onMaximizeChange && window.onMaximizeChange({'true' if self._is_maximized else 'false'})"
                        )
                        continue

                    if mode is not None:
                        if mode is True:
                            if self._is_maximized:
                                self._window.restore()
                                self._is_maximized = False
                                self._notify_js("window.onMaximizeChange && window.onMaximizeChange(false)")
                                time.sleep(0.05)
                            self._window.resize(420, 84)
                            time.sleep(0.05)
                            self._window.on_top = True
                        else:
                            self._window.on_top = False
                            time.sleep(0.06)
                            w, h = self._normal_size
                            w = max(680, int(w))
                            h = max(520, int(h))
                            self._window.resize(w, h)
                        continue

                    if resize_target is not None and not self._is_mini and not self._is_maximized:
                        w, h = resize_target
                        self._window.resize(int(w), int(h))
                except Exception:
                    continue

    # ---------- Persistence (Allowlisted) ----------
    def _default_state(self):
        return {
            "volume": 0.78,
            "auto_duck": True,
            "recordings_dir": get_default_recordings_dir(),
            "favorites": [],
            "custom_stations": [],
            "last_station": None,
            "window_size": list(DEFAULT_WINDOW_SIZE),
        }

    def _load_state(self):
        default = self._default_state()
        if not os.path.exists(self._state_path):
            return default
        try:
            with open(self._state_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                default.update(loaded)
            if not default.get("recordings_dir"):
                default["recordings_dir"] = get_default_recordings_dir()
            return default
        except Exception:
            return default

    def _save_state_to_disk(self):
        try:
            with open(self._state_path, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def get_initial_state(self):
        return {
            "state": self.state,
            "pycaw_available": PYCAW_AVAILABLE,
            "window_size": self._normal_size,
        }

    def _sanitize_station_list(self, items, limit=500):
        if not isinstance(items, list):
            return []
        cleaned = []
        for item in items[:limit]:
            if not isinstance(item, dict):
                continue
            url = (item.get("url") or "").strip()
            if not is_valid_http_url(url):
                continue
            band = str(item.get("band") or "WEB").upper()
            if band not in VALID_BANDS:
                band = "WEB"
            cleaned.append({
                "id": str(item.get("id") or url)[:128],
                "name": str(item.get("name") or "Indian Radio")[:120],
                "url": url,
                "band": band,
                "frequency": str(item.get("frequency") or "ONLINE")[:32],
                "freq_mhz": item.get("freq_mhz") if isinstance(item.get("freq_mhz"), (int, float)) else None,
                "country": "IN",
                "country_name": "India",
                "state": str(item.get("state") or "All India")[:64],
                "language": str(item.get("language") or "Hindi / Multi")[:64],
                "tags": str(item.get("tags") or "")[:200],
                "bitrate": safe_bitrate(item.get("bitrate")),
                "codec": str(item.get("codec") or "MP3").upper()[:16],
                "is_custom": bool(item.get("is_custom", False)),
            })
        return cleaned

    def save_state(self, partial_state):
        if not isinstance(partial_state, dict):
            return {"ok": False}

        for key, val in partial_state.items():
            if key not in ALLOWED_STATE_KEYS:
                continue
            if key == "volume":
                try:
                    self.state["volume"] = max(0.0, min(1.0, float(val)))
                except Exception:
                    continue
            elif key == "auto_duck":
                self._auto_duck_enabled = bool(val)
                self.state["auto_duck"] = self._auto_duck_enabled
            elif key == "favorites":
                self.state["favorites"] = self._sanitize_station_list(val)
            elif key == "custom_stations":
                self.state["custom_stations"] = self._sanitize_station_list(val)
            elif key == "last_station":
                if val is None:
                    self.state["last_station"] = None
                else:
                    san = self._sanitize_station_list([val], limit=1)
                    self.state["last_station"] = san[0] if san else None

        self._save_state_to_disk()
        return {"ok": True}

    # ---------- ALL INDIA STATIONS LOADER (Pooled Session) ----------
    def _read_india_cache(self):
        if not os.path.exists(self._india_cache_path):
            return None
        try:
            with open(self._india_cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and len(data) > 0:
                return data
        except Exception:
            pass
        return None

    def _write_india_cache(self, stations):
        try:
            with open(self._india_cache_path, "w", encoding="utf-8") as f:
                json.dump(stations, f, ensure_ascii=False)
        except Exception:
            pass

    def fetch_all_india_stations(self, force_refresh=False):
        """
        Auto-refreshes from Radio-Browser every 12 hours, or immediately when
        the user clicks REFRESH (force_refresh=True).
        """
        headers = {"User-Agent": "PocketRadioIndia/2.2"}
        last_error = ""

        if not force_refresh and os.path.exists(self._india_cache_path):
            try:
                age_sec = time.time() - os.path.getmtime(self._india_cache_path)
                if age_sec < 12 * 3600:
                    cached = self._read_india_cache()
                    if cached:
                        return {
                            "ok": True,
                            "stations": cached,
                            "total": len(cached),
                            "source": "cache",
                        }
            except Exception:
                pass

        with requests.Session() as sess:
            sess.headers.update(headers)
            for mirror in RADIO_API_MIRRORS:
                try:
                    all_cleaned = []
                    seen_urls = set()
                    offset = 0
                    batch_size = 500
                    max_fetch = 2500

                    while offset < max_fetch:
                        params = {
                            "countrycode": "IN",
                            "hidebroken": "true",
                            "order": "clickcount",
                            "reverse": "true",
                            "limit": batch_size,
                            "offset": offset,
                        }
                        url = f"{mirror}/json/stations/search"
                        res = sess.get(url, params=params, timeout=14)
                        res.raise_for_status()
                        raw_batch = res.json()

                        if not isinstance(raw_batch, list) or len(raw_batch) == 0:
                            break

                        for s in raw_batch:
                            stream_url = (s.get("url_resolved") or s.get("url") or "").strip()
                            if not is_valid_http_url(stream_url) or stream_url in seen_urls:
                                continue
                            seen_urls.add(stream_url)

                            st_name = (s.get("name") or "Indian Radio Station").strip()
                            st_tags = (s.get("tags") or "").strip()
                            st_band, st_freq, st_freq_mhz = extract_band_and_freq(st_name, st_tags)
                            st_state = normalize_indian_state(s.get("state") or "", st_name, st_tags)
                            st_lang = normalize_indian_languages(s.get("language") or "", st_name, st_tags)

                            all_cleaned.append({
                                "id": str(s.get("stationuuid") or stream_url),
                                "name": st_name,
                                "url": stream_url,
                                "band": st_band if st_band in VALID_BANDS else "WEB",
                                "frequency": st_freq,
                                "freq_mhz": st_freq_mhz,
                                "country": "IN",
                                "country_name": "India",
                                "state": st_state,
                                "language": st_lang,
                                "tags": st_tags,
                                "bitrate": safe_bitrate(s.get("bitrate")),
                                "codec": str(s.get("codec") or "MP3").upper()[:16],
                                "clicks": int(s.get("clickcount") or 0),
                                "is_custom": False,
                            })

                        if len(raw_batch) < batch_size:
                            break
                        offset += batch_size

                    if all_cleaned:
                        self._write_india_cache(all_cleaned)
                        return {
                            "ok": True,
                            "stations": all_cleaned,
                            "total": len(all_cleaned),
                            "source": "live",
                        }
                except Exception as exc:
                    last_error = str(exc)
                    continue

        cached = self._read_india_cache()
        if cached:
            return {
                "ok": True,
                "stations": cached,
                "total": len(cached),
                "source": "cache_fallback",
                "warning": last_error,
            }

        return {
            "ok": False,
            "stations": [],
            "total": 0,
            "error": last_error or "Radio-Browser India API unreachable",
        }

    # ---------- Recording + Choose Folder ----------
    def choose_recordings_folder(self):
        """Open native Windows folder picker so user can choose or create any folder."""
        if self.recorder.is_recording:
            return {
                "ok": False,
                "error": "Recording chalu aahe! Aadhi STOP kara, mag folder badla.",
                "folder": self.recorder.save_dir,
            }
        if not self._window:
            return {"ok": False, "error": "Window ready nahi", "folder": self.recorder.save_dir}

        try:
            file_dialog_enum = getattr(webview, "FileDialog", None)
            dialog_mode = file_dialog_enum.FOLDER if file_dialog_enum else webview.FOLDER_DIALOG

            start_dir = self.recorder.save_dir if os.path.isdir(self.recorder.save_dir) else ""
            result = self._window.create_file_dialog(dialog_mode, directory=start_dir)

            if result and len(result) > 0:
                selected = str(result[0]).strip()
                if selected:
                    os.makedirs(selected, exist_ok=True)
                    self.recorder.save_dir = selected
                    self.state["recordings_dir"] = selected
                    self._save_state_to_disk()
                    return {"ok": True, "folder": selected}

            return {"ok": False, "cancelled": True, "folder": self.recorder.save_dir}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "folder": self.recorder.save_dir}

    def start_recording(self, stream_url, station_name):
        return self.recorder.start(stream_url, station_name)

    def stop_recording(self):
        return self.recorder.stop()

    def get_recording_status(self):
        return {
            "is_recording": self.recorder.is_recording,
            "path": self.recorder.current_file,
            "size_kb": round(self.recorder.bytes_written / 1024, 1),
            "error": self.recorder.last_error,
        }

    def open_recordings_folder(self):
        folder = self.recorder.save_dir
        os.makedirs(folder, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(folder)
            else:
                subprocess.Popen(["xdg-open", folder])
            return {"ok": True, "folder": folder}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    # ---------- Auto-Ducking (Active-Only Polling + COM Cleanup) ----------
    def set_playback_active(self, active):
        self._playback_active = bool(active)
        return {"ok": True}

    def set_auto_duck_enabled(self, enabled):
        self._auto_duck_enabled = bool(enabled)
        self.state["auto_duck"] = self._auto_duck_enabled
        self._save_state_to_disk()
        if not self._auto_duck_enabled:
            self._notify_js("window.onAutoDuckChange && window.onAutoDuckChange(false)")
        return {"ok": True, "enabled": self._auto_duck_enabled}

    def _auto_duck_loop(self):
        comtypes.CoInitialize()
        ducked = False
        quiet_ticks = 0
        poll_count = 0
        try:
            while not self._stop_event.wait(timeout=1.4):
                # Skip COM queries completely when paused or auto-duck disabled
                if not self._auto_duck_enabled or not self._playback_active or not self._window:
                    if ducked:
                        ducked = False
                        self._notify_js("window.onAutoDuckChange && window.onAutoDuckChange(false)")
                    continue

                other_audio_active = False
                sessions = None
                try:
                    sessions = AudioUtilities.GetAllSessions()
                    for session in sessions:
                        proc_obj = getattr(session, "Process", None)
                        if not proc_obj:
                            continue
                        proc = proc_obj.name().lower()
                        if any(k in proc for k in ("pocketradio", "python", "msedgewebview2")):
                            continue
                        meter = None
                        try:
                            meter = session._ctl.QueryInterface(IAudioMeterInformation)
                            if meter.GetPeakValue() > 0.025:
                                other_audio_active = True
                                break
                        except Exception:
                            continue
                        finally:
                            del meter
                except Exception:
                    continue
                finally:
                    del sessions
                    poll_count += 1
                    if poll_count >= 30:
                        poll_count = 0
                        gc.collect()

                if other_audio_active:
                    quiet_ticks = 0
                    if not ducked:
                        ducked = True
                        self._notify_js("window.onAutoDuckChange && window.onAutoDuckChange(true)")
                else:
                    if ducked:
                        quiet_ticks += 1
                        if quiet_ticks >= 2:
                            ducked = False
                            self._notify_js("window.onAutoDuckChange && window.onAutoDuckChange(false)")
        finally:
            comtypes.CoUninitialize()

    # ---------- Non-Blocking Window Controls ----------
    def get_window_size(self):
        if self._window and not self._is_mini and not self._is_maximized:
            try:
                w = int(self._window.width)
                h = int(self._window.height)
                if w >= 680 and h >= 520:
                    return {"width": w, "height": h, "maximized": False}
            except Exception:
                pass
        return {
            "width": int(self._normal_size[0]),
            "height": int(self._normal_size[1]),
            "maximized": self._is_maximized,
        }

    def resize_window(self, width, height, persist=False):
        if self._is_mini or self._is_maximized:
            return {"ok": False}
        w = max(680, min(2560, int(width)))
        h = max(520, min(1440, int(height)))
        self._normal_size = [w, h]
        with self._win_lock:
            self._pending_resize = (w, h)
        self._win_event.set()
        if persist:
            self.state["window_size"] = [w, h]
            self._save_state_to_disk()
        return {"ok": True, "width": w, "height": h}

    def set_mini_mode(self, enabled):
        target_mini = bool(enabled)
        if target_mini == self._is_mini:
            return {"ok": True, "mini": self._is_mini}

        if target_mini and self._window and not self._is_maximized:
            try:
                cur_w, cur_h = int(self._window.width), int(self._window.height)
                if cur_w >= 680 and cur_h >= 520:
                    self._normal_size = [cur_w, cur_h]
            except Exception:
                pass

        self._is_mini = target_mini
        with self._win_lock:
            self._pending_resize = None
            self._pending_mode = target_mini
        self._win_event.set()
        return {
            "ok": True,
            "mini": self._is_mini,
            "width": self._normal_size[0],
            "height": self._normal_size[1],
        }

    def toggle_maximize(self):
        if self._is_mini:
            return {"ok": False}
        with self._win_lock:
            self._pending_action = "toggle_max"
        self._win_event.set()
        return {"ok": True}

    def minimize_window(self):
        with self._win_lock:
            self._pending_action = "minimize"
        self._win_event.set()
        return {"ok": True}

    def close_window(self):
        with self._win_lock:
            self._pending_action = "close"
        self._win_event.set()
        return {"ok": True}