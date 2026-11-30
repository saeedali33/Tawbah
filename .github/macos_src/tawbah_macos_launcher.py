# -*- coding: utf-8 -*-
"""
Tawbah Unified macOS Desktop Engine (v1.4.0)
Full-featured native macOS edition matching Tawbah Android & Windows parity:
- Mutual process watchdog (Save Guard) & Cocoa Kiosk presentation options during Prayer Lock
- Dual-layer web shield: Delimited /etc/hosts blocker + IPv4 & IPv6 Family Clean DNS via networksetup
- /Applications & ~/Applications .app scanner + osascript native picker + killall enforcer
- Safari, Chrome, Brave, Arc & Edge URL/title Short-Form Video (Shorts/Reels/TikTok) & keyword closer
- Night Critical Hours Guard & Work-Rest / Eye-Care Dhikr Pomodoro system
- Native macOS media pause + afplay Adhan player with Fajr gentle volume ramp
- Persistent ~/Library/Application Support/Tawbah/ storage + LaunchAgents auto-start + HMAC Covenant Seal
"""

import base64
import datetime
import hashlib
import hmac
import http.server
import json
import math
import os
import plistlib
import random
import secrets
import shutil
import signal
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

try:
    import fcntl
except ImportError:
    fcntl = None

try:
    import webview
    HAS_WEBVIEW = True
except ImportError:
    HAS_WEBVIEW = False

try:
    import AppKit
    HAS_APPKIT = True
except ImportError:
    HAS_APPKIT = False

# =========================================================================
# Constants & Paths
# =========================================================================

APP_VERSION = "1.4.0"
ENGINE_BUILD_ID = "1.4.0-mac3"
PREFERRED_PORTS = [47831, 47832, 47833, 47834, 47835]
SERVER_PORT = PREFERRED_PORTS[0]
HOSTS_PATH = "/etc/hosts"
HOSTS_START_MARKER = "# >>> TAWBAH_DESKTOP_SHIELD_START <<<"
HOSTS_END_MARKER = "# <<< TAWBAH_DESKTOP_SHIELD_END <<<"
GUARD_BIN_NAME = "Save Guard"
LAUNCH_AGENT_LABEL = "com.saeedali.tawbah"

HOME_DIR = os.path.expanduser("~")
DATA_DIR = os.path.join(HOME_DIR, "Library", "Application Support", "Tawbah")
LAUNCH_AGENTS_DIR = os.path.join(HOME_DIR, "Library", "LaunchAgents")
LAUNCH_AGENT_PLIST = os.path.join(LAUNCH_AGENTS_DIR, f"{LAUNCH_AGENT_LABEL}.plist")
USER_PREF_SEAL = os.path.join(HOME_DIR, "Library", "Preferences", ".com.saeedali.tawbah.seal")
SYSTEM_SEAL = "/Library/Application Support/Tawbah/covenant.seal"
os.makedirs(DATA_DIR, exist_ok=True)

CONFIG_FILE = os.path.join(DATA_DIR, "macos_config.json")
RECORDS_FILE = os.path.join(DATA_DIR, "prayer_records.json")
SCHEDULE_FILE = os.path.join(DATA_DIR, "prayer_schedule.json")
LOCAL_STORAGE_FILE = os.path.join(DATA_DIR, "flutter_local_storage.json")
PORT_LOCK_FILE = os.path.join(DATA_DIR, "active_server_port.txt")
INSTANCE_LOCK_FILE = os.path.join(DATA_DIR, "tawbah_main.lock")
ENGINE_LOG_FILE = os.path.join(DATA_DIR, "macos_engine.log")


def log_engine_event(msg: str):
    try:
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(ENGINE_LOG_FILE, "a", encoding="utf-8") as lf:
            lf.write(f"[{ts}] {msg}\n")
    except Exception:
        pass

# Base64-encoded default family-safety blocklist so hosts protection works even offline alongside Family DNS
_FAMILY_FILTER_B64 = (
    "cG9ybmh1Yi5jb208eG54eC5jb208eHZpZGVvcy5jb208eGhhbXN0ZXIuY29tPHlvdXBvcm4uY29t"
    "PHJlZHR1YmUuY29tPGJyYXp6ZXJzLmNvbTxvbmx5ZmFucy5jb208Y2hhdHVyYmF0ZS5jb208c3RyaXBjaGF0LmNvbQ=="
)
PERMANENT_FAMILY_DOMAINS = []
for _base_dom in base64.b64decode(_FAMILY_FILTER_B64).decode("utf-8").split("|"):
    if _base_dom:
        PERMANENT_FAMILY_DOMAINS.append(_base_dom)
        PERMANENT_FAMILY_DOMAINS.append("www." + _base_dom)

SHORTS_DOMAINS = [
    "tiktok.com", "www.tiktok.com", "m.tiktok.com",
    "kwai.com", "www.kwai.com",
]

DEFAULT_DISTRACTIONS = [
    "facebook.com", "www.facebook.com", "twitter.com", "x.com",
    "instagram.com", "www.instagram.com", "tiktok.com", "www.tiktok.com",
    "snapchat.com", "www.snapchat.com", "reddit.com", "www.reddit.com",
    "discord.com", "www.discord.com", "twitch.tv", "www.twitch.tv",
    "netflix.com", "www.netflix.com",
]

NIGHT_GUARD_BROWSERS = [
    "Google Chrome", "Safari", "Brave Browser", "Firefox", "Arc", "Microsoft Edge", "Opera", "Vivaldi"
]

SAFE_MACOS_APPS = {
    "tawbah", "save guard", "finder", "system settings", "system preferences",
    "terminal", "loginwindow", "dock", "spotlight", "windowserver", "safari",
}

WORK_DHIKR_LIST = [
    "سُبْحَانَ اللَّهِ الْعَظِيمِ، سُبْحَانَ اللَّهِ وَبِحَمْدِهِ",
    "لَا إِلَهَ إِلَّا اللَّهُ وَحْدَهُ لَا شَرِيكَ لَهُ، لَهُ الْمُلْكُ وَلَهُ الْحَمْدُ وَهُوَ عَلَى كُلِّ شَيْءٍ قَدِيرٌ",
    "أَسْتَغْفِرُ اللَّهَ الْعَظِيمَ وَأَتُوبُ إِلَيْهِ",
    "اللَّهُمَّ صَلِّ وَسَلِّمْ وَبَارِكْ عَلَى نَبِيِّنَا مُحَمَّدٍ",
    "لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ الْعَلِيِّ الْعَظِيمِ",
]

TASBIH_PHRASES = [
    "سبحان الله وبحمده",
    "الحمد لله رب العالمين",
    "لا إله إلا الله وحده لا شريك له",
    "الله أكبر كبيراً",
    "أستغفر الله العظيم وأتوب إليه",
]

ARABIC_PRAYER_NAMES = {
    "Fajr": "صلاة الفجر",
    "Dhuhr": "صلاة الظهر",
    "Asr": "صلاة العصر",
    "Maghrib": "صلاة المغرب",
    "Isha": "صلاة العشاء",
}


def resource_path(relative_path: str) -> str:
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        cand = os.path.join(base, relative_path)
        if os.path.exists(cand):
            return cand
        # Check inside macOS .app Contents/Resources
        res_dir = os.path.abspath(os.path.join(os.path.dirname(sys.executable), "..", "Resources"))
        cand2 = os.path.join(res_dir, relative_path)
        if os.path.exists(cand2):
            return cand2
        return cand
    base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, relative_path)


def get_app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_launcher_cmd() -> list:
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, os.path.abspath(__file__)]


def is_admin() -> bool:
    try:
        return hasattr(os, "geteuid") and os.geteuid() == 0
    except Exception:
        return False


def run_osascript(script: str, timeout: float = 5.0) -> str:
    try:
        res = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return (res.stdout or "").strip()
    except Exception:
        return ""


def run_privileged_shell(shell_cmd: str) -> bool:
    """Runs a shell command directly if root, or via standard macOS Administrator Touch ID / password prompt."""
    try:
        if is_admin():
            res = subprocess.run(["/bin/sh", "-c", shell_cmd], capture_output=True, timeout=20)
            return res.returncode == 0
        escaped = shell_cmd.replace("\\", "\\\\").replace('"', '\\"')
        osa = f'do shell script "{escaped}" with administrator privileges'
        res = subprocess.run(["osascript", "-e", osa], capture_output=True, timeout=60)
        return res.returncode == 0
    except Exception:
        return False


# =========================================================================
# Persistent State & HMAC Covenant Seal
# =========================================================================

STATE_LOCK = threading.RLock()

DEFAULT_STATE = {
    "mode": 0,  # 0: Normal, 1: Hard, 2: Strict
    "language_code": "ar",
    "ramadan_override_mode": 0,
    "adult_shield_manual": False,
    "lock_start_before_minutes": 0,
    "lock_duration_minutes": 15,
    "selected_athan": "adhan_makkah",
    "fajr_gentle_wake": True,
    "sharia_excuse_until_ms": 0,
    "jam_skipped_prayers": "",
    "qadaa_plan_active": False,
    "qadaa_ratio": 1,
    "calc_params": {
        "lat": 30.0444,
        "lng": 31.2357,
        "tz": 2.0,
        "fajrAngle": 19.5,
        "ishaAngle": 17.5,
        "ishaIntervalMinutes": 0,
        "hanafiAsr": False,
        "userGender": "male",
        "offsets": {"Fajr": 0, "Dhuhr": 0, "Asr": 0, "Maghrib": 0, "Isha": 0},
    },
    "blocked_packages": [],
    "blocked_domains": [],
    "blocked_keywords": [],
    "custom_permanent": False,
    "focus_until_epoch": 0.0,
    "pinned_contacts": [],
    "night_guard_enabled": False,
    "night_guard_start_min": 23 * 60 + 30,
    "night_guard_end_min": 5 * 60,
    "night_guard_until_fajr": True,
    "shorts_block_enabled": False,
    "shorts_block_permanent": False,
    "recovery_active": False,
    "recovery_start_epoch": 0.0,
    "best_streak_days": 0,
    "blocked_total": 0,
    "blocked_today": 0,
    "blocked_day_key": "",
    "tasbih_daily": 0,
    "tasbih_total": 0,
    "tasbih_index": 0,
    "tasbih_day_key": "",
    "khushu_badges_count": 0,
    "work_break_enabled": False,
    "work_minutes": 45,
    "break_minutes": 1,
    "clean_exit_allowed": False,
    "uninstall_in_progress": False,
}

STATE = json.loads(json.dumps(DEFAULT_STATE))

PRAYER_SCHEDULE = {
    "Fajr": "04:35",
    "Sunrise": "06:02",
    "Dhuhr": "11:40",
    "Asr": "14:49",
    "Maghrib": "17:18",
    "Isha": "18:36",
}

CURRENT_LOCK_PROCESS = None
CURRENT_INQUIRY_PROCESS = None
CURRENT_WORKBREAK_PROCESS = None
ACTIVE_LOCK_END_MONOTONIC = 0.0
ACTIVE_LOCK_IS_TEST = True
API_SECRET_TOKEN = secrets.token_hex(32)
PENDING_PRAYER_ANSWERS = []
PENDING_LAUNCH_ACTION = None
ACTIVE_WINDOW = None
TRIGGERED_TODAY = set()
PRE_NOTIFIED_TODAY = set()
NEXT_WORK_BREAK_TS = 0.0
SCANNED_APPS_CACHE = []
LAST_HOSTS_SIGNATURE = None


def get_machine_seal_key() -> bytes:
    uuid_str = "tawbah-macos-default-host"
    try:
        out = subprocess.check_output(
            ["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", errors="ignore")
        for line in out.splitlines():
            if "IOPlatformUUID" in line and "=" in line:
                uuid_str = line.split("=")[-1].strip().strip('"')
                break
    except Exception:
        pass
    return hashlib.sha256(f"{uuid_str}::TAWBAH_MACOS_COVENANT_V140".encode("utf-8")).digest()


def compute_covenant_hmac(mode: int, shorts_perm: bool, custom_perm: bool, focus_until: float, clean_exit: bool, uninst: bool) -> str:
    payload = f"{int(mode)}|{int(bool(shorts_perm))}|{int(bool(custom_perm))}|{int(focus_until)}|{int(bool(clean_exit))}|{int(bool(uninst))}"
    return hmac.new(get_machine_seal_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def read_secondary_covenant_floors() -> dict:
    floors = {"mode": 0, "shorts_perm": False, "custom_perm": False, "focus_until": 0.0}
    for seal_path in (USER_PREF_SEAL, SYSTEM_SEAL):
        try:
            if os.path.exists(seal_path):
                with open(seal_path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                if not isinstance(d, dict):
                    continue
                sig = compute_covenant_hmac(
                    d.get("mode", 0), d.get("shorts_perm", False), d.get("custom_perm", False),
                    d.get("focus_until", 0), d.get("clean_exit", False), d.get("uninst", False),
                )
                if hmac.compare_digest(sig, str(d.get("sig", ""))) and not d.get("uninst"):
                    floors["mode"] = max(floors["mode"], int(d.get("mode", 0)))
                    floors["shorts_perm"] = floors["shorts_perm"] or bool(d.get("shorts_perm", False))
                    floors["custom_perm"] = floors["custom_perm"] or bool(d.get("custom_perm", False))
                    floors["focus_until"] = max(floors["focus_until"], float(d.get("focus_until", 0.0)))
        except Exception:
            pass
    return floors


def write_secondary_covenant_seal():
    d = {
        "mode": int(STATE.get("mode", 0)),
        "shorts_perm": bool(STATE.get("shorts_block_permanent", False)),
        "custom_perm": bool(STATE.get("custom_permanent", False)),
        "focus_until": float(STATE.get("focus_until_epoch", 0.0)),
        "clean_exit": bool(STATE.get("clean_exit_allowed", False)),
        "uninst": bool(STATE.get("uninstall_in_progress", False)),
    }
    d["sig"] = compute_covenant_hmac(
        d["mode"], d["shorts_perm"], d["custom_perm"], d["focus_until"], d["clean_exit"], d["uninst"]
    )
    raw = json.dumps(d, ensure_ascii=False)
    for seal_path in (USER_PREF_SEAL, SYSTEM_SEAL):
        try:
            os.makedirs(os.path.dirname(seal_path), exist_ok=True)
            with open(seal_path, "w", encoding="utf-8") as f:
                f.write(raw)
        except Exception:
            pass


def load_state():
    global STATE, PRAYER_SCHEDULE, NEXT_WORK_BREAK_TS
    with STATE_LOCK:
        floors = read_secondary_covenant_floors()
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    expected_sig = compute_covenant_hmac(
                        loaded.get("mode", 0),
                        loaded.get("shorts_block_permanent", False),
                        loaded.get("custom_permanent", False),
                        loaded.get("focus_until_epoch", 0),
                        loaded.get("clean_exit_allowed", False),
                        loaded.get("uninstall_in_progress", False),
                    )
                    sig_ok = hmac.compare_digest(expected_sig, str(loaded.get("covenant_hmac", "")))
                    STATE.update(loaded)
                    if not sig_ok:
                        STATE["mode"] = max(floors["mode"], int(DEFAULT_STATE["mode"]))
                        STATE["shorts_block_permanent"] = floors["shorts_perm"]
                        STATE["custom_permanent"] = floors["custom_perm"]
                        STATE["focus_until_epoch"] = floors["focus_until"]

            STATE["mode"] = max(int(STATE.get("mode", 0)), floors["mode"])
            if floors["shorts_perm"] or STATE.get("shorts_block_permanent"):
                STATE["shorts_block_permanent"] = True
                STATE["shorts_block_enabled"] = True
            if floors["custom_perm"] and int(STATE.get("mode", 0)) in (1, 2):
                STATE["custom_permanent"] = True
            if floors["focus_until"] > time.time():
                STATE["focus_until_epoch"] = max(float(STATE.get("focus_until_epoch", 0)), floors["focus_until"])

            STATE["clean_exit_allowed"] = False
            STATE["uninstall_in_progress"] = False

            if os.path.exists(SCHEDULE_FILE):
                with open(SCHEDULE_FILE, "r", encoding="utf-8") as sf:
                    sched = json.load(sf)
                if isinstance(sched, dict):
                    PRAYER_SCHEDULE.update(sched)
            else:
                recompute_astronomical_schedule()
        except Exception as e:
            print("macOS state load error:", e)
        NEXT_WORK_BREAK_TS = time.time() + int(STATE.get("work_minutes", 45)) * 60
        save_state()


def save_state():
    with STATE_LOCK:
        try:
            STATE["updated_at"] = int(time.time())
            if STATE.get("shorts_block_permanent"):
                STATE["shorts_block_enabled"] = True
            STATE["covenant_hmac"] = compute_covenant_hmac(
                STATE.get("mode", 0),
                STATE.get("shorts_block_permanent", False),
                STATE.get("custom_permanent", False),
                STATE.get("focus_until_epoch", 0),
                STATE.get("clean_exit_allowed", False),
                STATE.get("uninstall_in_progress", False),
            )
            tmp_path = CONFIG_FILE + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(STATE, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, CONFIG_FILE)
            write_secondary_covenant_seal()
        except Exception as e:
            print("macOS state save error:", e)


def load_local_storage_mirror() -> dict:
    try:
        if os.path.exists(LOCAL_STORAGE_FILE):
            with open(LOCAL_STORAGE_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                return d
    except Exception:
        pass
    return {}


def save_local_storage_mirror(data: dict):
    if not isinstance(data, dict):
        return
    try:
        existing = load_local_storage_mirror()
        if existing.get("flutter.tawbah_shorts_block_permanent") == "true":
            data["flutter.tawbah_shorts_block_permanent"] = "true"
            data["flutter.tawbah_shorts_block_enabled"] = "true"
        tmp_path = LOCAL_STORAGE_FILE + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp_path, LOCAL_STORAGE_FILE)
    except Exception as e:
        print("LocalStorage mirror save error:", e)


# =========================================================================
# Multi-Method Astronomical Prayer Calculator
# =========================================================================

def calculate_astronomical_prayer_times(params: dict = None, date: datetime.date = None) -> dict:
    if date is None:
        date = datetime.date.today()
    p = params or STATE.get("calc_params") or {}
    lat = float(p.get("lat", 30.0444))
    lng = float(p.get("lng", 31.2357))
    default_tz = round(-time.timezone / 3600.0, 1) if time.daylight == 0 else round(-time.altzone / 3600.0, 1)
    tz = float(p.get("tz", default_tz))
    fajr_angle = float(p.get("fajrAngle", 19.5))
    isha_angle = float(p.get("ishaAngle", 17.5))
    isha_interval = int(p.get("ishaIntervalMinutes", 0))
    hanafi_asr = bool(p.get("hanafiAsr", p.get("isHanafi", False)))
    offsets = p.get("offsets") or {}

    y, m, d = date.year, date.month, date.day
    if m <= 2:
        y -= 1
        m += 12
    a = math.floor(y / 100)
    b = 2 - a + math.floor(a / 4)
    jd = math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d + b - 1524.5
    d_epoch = jd - 2451545.0
    g = (357.529 + 0.98560028 * d_epoch) % 360
    q = (280.459 + 0.98564736 * d_epoch) % 360
    L = (q + 1.915 * math.sin(math.radians(g)) + 0.020 * math.sin(math.radians(2 * g))) % 360
    e = 23.439 - 0.00000036 * d_epoch
    ra = math.degrees(math.atan2(math.cos(math.radians(e)) * math.sin(math.radians(L)), math.cos(math.radians(L)))) / 15.0
    eqt = q / 15.0 - (ra % 24)
    if eqt > 12:
        eqt -= 24
    if eqt < -12:
        eqt += 24
    decl = math.degrees(math.asin(math.sin(math.radians(e)) * math.sin(math.radians(L))))
    noon = 12 + tz - (lng / 15.0) - eqt

    def t_angle(ang):
        denom = math.cos(math.radians(lat)) * math.cos(math.radians(decl))
        if abs(denom) < 1e-9:
            return 0.0
        val = (-math.sin(math.radians(ang)) - math.sin(math.radians(lat)) * math.sin(math.radians(decl))) / denom
        val = max(-1.0, min(1.0, val))
        return math.degrees(math.acos(val)) / 15.0

    shadow_factor = 2.0 if hanafi_asr else 1.0
    asr_alt = math.degrees(math.atan(1.0 / (shadow_factor + math.tan(math.radians(abs(lat - decl))))))

    fajr = noon - t_angle(fajr_angle) + float(offsets.get("Fajr", 0)) / 60.0
    sunrise = noon - t_angle(0.833)
    dhuhr = noon + float(offsets.get("Dhuhr", 0)) / 60.0
    asr = noon + t_angle(-asr_alt) + float(offsets.get("Asr", 0)) / 60.0
    maghrib = noon + t_angle(0.833) + float(offsets.get("Maghrib", 0)) / 60.0
    if isha_interval > 0:
        isha = maghrib + (isha_interval / 60.0) + float(offsets.get("Isha", 0)) / 60.0
    else:
        isha = noon + t_angle(isha_angle) + float(offsets.get("Isha", 0)) / 60.0

    def fmt(h):
        total_mins = int(round((h % 24) * 60)) % 1440
        return f"{total_mins // 60:02d}:{total_mins % 60:02d}"

    return {
        "Fajr": fmt(fajr),
        "Sunrise": fmt(sunrise),
        "Dhuhr": fmt(dhuhr),
        "Asr": fmt(asr),
        "Maghrib": fmt(maghrib),
        "Isha": fmt(isha),
    }


def recompute_astronomical_schedule():
    global PRAYER_SCHEDULE
    try:
        computed = calculate_astronomical_prayer_times(STATE.get("calc_params"))
        PRAYER_SCHEDULE.update(computed)
        with open(SCHEDULE_FILE, "w", encoding="utf-8") as sf:
            json.dump(PRAYER_SCHEDULE, sf, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Schedule recompute error:", e)


# =========================================================================
# Native macOS Audio Player (afplay + osascript Media Stopper)
# =========================================================================

def stop_system_media_playback():
    """Pauses Apple Music, Spotify, VLC, and QuickTime before Adhan on macOS."""
    script = """
    try
        if application "Music" is running then tell application "Music" to pause
    end try
    try
        if application "Spotify" is running then tell application "Spotify" to pause
    end try
    try
        if application "VLC" is running then tell application "VLC" to pause
    end try
    """
    threading.Thread(target=run_osascript, args=(script, 3.0), daemon=True).start()


class MacOSAthanAudioEngine:
    def __init__(self):
        self._lock = threading.Lock()
        self._proc = None
        self._fade_thread = None
        self._saved_vol = None

    def _resolve_audio_path(self, key: str) -> str:
        clean = (key or "adhan_makkah").replace(".mp3", "").strip()
        candidates = [
            resource_path(os.path.join("assets", "audio", f"{clean}.mp3")),
            resource_path(os.path.join("assets", "audio", "adhan_makkah.mp3")),
            resource_path(os.path.join("assets", "audio", "adhan.mp3")),
        ]
        for c in candidates:
            if os.path.exists(c):
                return c
        return candidates[0]

    def play(self, athan_key: str, gentle_fade: bool = False):
        self.stop()
        mp3_path = self._resolve_audio_path(athan_key)
        if not os.path.exists(mp3_path):
            return
        with self._lock:
            try:
                if gentle_fade:
                    cur_vol = run_osascript("output volume of (get volume settings)", 2.0)
                    self._saved_vol = int(cur_vol) if cur_vol.isdigit() else 70
                    run_osascript("set volume output volume 15", 2.0)
                self._proc = subprocess.Popen(
                    ["afplay", mp3_path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if gentle_fade:
                    target_vol = max(55, self._saved_vol or 70)

                    def ramp():
                        for step in range(1, 8):
                            time.sleep(2.0)
                            if not self.is_playing:
                                break
                            v = int(15 + (target_vol - 15) * (step / 7.0))
                            run_osascript(f"set volume output volume {v}", 2.0)

                    self._fade_thread = threading.Thread(target=ramp, daemon=True)
                    self._fade_thread.start()
            except Exception:
                self._proc = None

    def stop(self):
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                try:
                    self._proc.terminate()
                except Exception:
                    pass
            self._proc = None
            if self._saved_vol is not None:
                try:
                    run_osascript(f"set volume output volume {self._saved_vol}", 2.0)
                except Exception:
                    pass
                self._saved_vol = None

    @property
    def is_playing(self) -> bool:
        p = self._proc
        return p is not None and p.poll() is None


ATHAN_ENGINE = MacOSAthanAudioEngine()


# =========================================================================
# Dual-Layer macOS Web Shield: /etc/hosts + networksetup Family DNS
# =========================================================================

def is_minute_in_window(now_min: int, start_min: int, end_min: int) -> bool:
    if start_min == end_min:
        return True
    if start_min > end_min:
        return now_min >= start_min or now_min < end_min
    return start_min <= now_min < end_min


def get_fajr_end_minute() -> int:
    try:
        f_str = PRAYER_SCHEDULE.get("Fajr", "05:00")
        h, m = map(int, f_str.split(":"))
        return (h * 60 + m + 25) % 1440
    except Exception:
        return 5 * 60 + 15


def is_night_guard_active_now() -> bool:
    if not STATE.get("night_guard_enabled"):
        return False
    now = datetime.datetime.now()
    now_min = now.hour * 60 + now.minute
    start_min = int(STATE.get("night_guard_start_min", 23 * 60 + 30))
    end_min = get_fajr_end_minute() if STATE.get("night_guard_until_fajr", True) else int(STATE.get("night_guard_end_min", 5 * 60))
    return is_minute_in_window(now_min, start_min, end_min)


def is_focus_active_now() -> bool:
    return float(STATE.get("focus_until_epoch", 0)) > time.time()


def is_prayer_lock_running() -> bool:
    return CURRENT_LOCK_PROCESS is not None and CURRENT_LOCK_PROCESS.poll() is None


def is_sharia_excuse_active() -> bool:
    return int(STATE.get("sharia_excuse_until_ms", 0)) > int(time.time() * 1000)


def compute_desired_hosts_domains() -> list:
    domains = set()
    mode = int(STATE.get("mode", 0))
    adult_on = (mode == 2) or bool(STATE.get("adult_shield_manual"))
    focus_on = is_focus_active_now()
    night_on = is_night_guard_active_now()
    prayer_on = is_prayer_lock_running()
    custom_perm = bool(STATE.get("custom_permanent"))
    shorts_on = bool(STATE.get("shorts_block_enabled")) or bool(STATE.get("shorts_block_permanent"))

    if adult_on:
        domains.update(PERMANENT_FAMILY_DOMAINS)

    if shorts_on:
        domains.update(SHORTS_DOMAINS)

    if custom_perm or focus_on or night_on or prayer_on:
        for d in STATE.get("blocked_domains", []):
            clean = d.strip().lower().replace("https://", "").replace("http://", "").split("/")[0]
            if clean:
                domains.add(clean)
                if not clean.startswith("www."):
                    domains.add("www." + clean)

    if focus_on or night_on:
        domains.update(DEFAULT_DISTRACTIONS)

    return sorted(domains)


def sync_hosts_rules(force: bool = False, interactive_prompt: bool = False) -> bool:
    global LAST_HOSTS_SIGNATURE
    desired = compute_desired_hosts_domains()
    sig = "|".join(desired)
    if not force and sig == LAST_HOSTS_SIGNATURE:
        return True

    if not os.path.exists(HOSTS_PATH):
        return False

    try:
        with open(HOSTS_PATH, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()

        cleaned = []
        inside_block = False
        for line in lines:
            stripped = line.strip()
            if stripped == HOSTS_START_MARKER:
                inside_block = True
                continue
            if stripped == HOSTS_END_MARKER:
                inside_block = False
                continue
            if not inside_block:
                cleaned.append(line)

        if desired:
            if cleaned and not cleaned[-1].endswith("\n"):
                cleaned.append("\n")
            cleaned.append(f"{HOSTS_START_MARKER}\n")
            for dom in desired:
                cleaned.append(f"127.0.0.1 {dom}\n")
            cleaned.append(f"{HOSTS_END_MARKER}\n")

        new_content = "".join(cleaned)
        if is_admin() or os.access(HOSTS_PATH, os.W_OK):
            with open(HOSTS_PATH, "w", encoding="utf-8") as f:
                f.write(new_content)
            subprocess.run(["dscacheutil", "-flushcache"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["killall", "-HUP", "mDNSResponder"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            LAST_HOSTS_SIGNATURE = sig
            return True
        elif interactive_prompt:
            tmp_hosts = os.path.join(DATA_DIR, "_hosts_staged.tmp")
            with open(tmp_hosts, "w", encoding="utf-8") as tf:
                tf.write(new_content)
            ok = run_privileged_shell(
                f'cp "{tmp_hosts}" /etc/hosts && dscacheutil -flushcache && killall -HUP mDNSResponder'
            )
            if ok:
                LAST_HOSTS_SIGNATURE = sig
            return ok
    except Exception:
        pass
    return False


def _list_macos_network_services() -> list:
    services = []
    try:
        out = subprocess.check_output(
            ["networksetup", "-listallnetworkservices"],
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", errors="ignore")
        for line in out.splitlines():
            s = line.strip()
            if not s or s.startswith("An asterisk") or s.startswith("*"):
                continue
            services.append(s)
    except Exception:
        pass
    return services


def is_clean_dns_active() -> bool:
    for svc in _list_macos_network_services():
        try:
            out = subprocess.check_output(
                ["networksetup", "-getdnsservers", svc],
                stderr=subprocess.DEVNULL,
            ).decode("utf-8", errors="ignore")
            if "94.140.14.15" in out or "1.1.1.3" in out:
                return True
        except Exception:
            pass
    return False


def enable_clean_dns() -> bool:
    services = _list_macos_network_services()
    if not services:
        return False
    cmds = []
    for svc in services:
        safe_svc = svc.replace('"', '\\"')
        cmds.append(
            f'networksetup -setdnsservers "{safe_svc}" 94.140.14.15 94.140.15.16 2a10:50c0::bad1:ff 2a10:50c0::bad2:ff'
        )
    cmds.append("dscacheutil -flushcache")
    cmds.append("killall -HUP mDNSResponder || true")
    ok = run_privileged_shell(" && ".join(cmds))
    if ok:
        with STATE_LOCK:
            STATE["adult_shield_manual"] = True
            save_state()
        sync_hosts_rules(force=True, interactive_prompt=True)
    return is_clean_dns_active() or ok


def disable_clean_dns() -> bool:
    if int(STATE.get("mode", 0)) == 2:
        return False
    services = _list_macos_network_services()
    cmds = []
    for svc in services:
        safe_svc = svc.replace('"', '\\"')
        cmds.append(f'networksetup -setdnsservers "{safe_svc}" Empty')
    cmds.append("dscacheutil -flushcache")
    cmds.append("killall -HUP mDNSResponder || true")
    ok = run_privileged_shell(" && ".join(cmds))
    with STATE_LOCK:
        STATE["adult_shield_manual"] = False
        save_state()
    sync_hosts_rules(force=True, interactive_prompt=False)
    return ok


# =========================================================================
# macOS Application Scanner & Process / Browser Shorts & Keyword Enforcer
# =========================================================================

def scan_macos_applications() -> list:
    global SCANNED_APPS_CACHE
    if SCANNED_APPS_CACHE:
        return SCANNED_APPS_CACHE

    found = {}
    app_dirs = ["/Applications", os.path.join(HOME_DIR, "Applications")]
    for d in app_dirs:
        if not os.path.isdir(d):
            continue
        try:
            for entry in os.listdir(d):
                if entry.lower().endswith(".app"):
                    app_name = entry[:-4].strip()
                    if app_name.lower() not in SAFE_MACOS_APPS:
                        found[app_name] = app_name
        except Exception:
            pass

    for pkg in STATE.get("blocked_packages", []):
        if pkg and pkg not in found:
            found[pkg] = pkg.replace(".app", "")

    SCANNED_APPS_CACHE = [
        {"packageName": pkg, "appName": label}
        for pkg, label in sorted(found.items(), key=lambda x: x[1].lower())
    ]
    return SCANNED_APPS_CACHE


def record_shield_block():
    today_key = datetime.date.today().isoformat()
    with STATE_LOCK:
        if STATE.get("blocked_day_key") != today_key:
            STATE["blocked_day_key"] = today_key
            STATE["blocked_today"] = 0
        STATE["blocked_today"] = int(STATE.get("blocked_today", 0)) + 1
        STATE["blocked_total"] = int(STATE.get("blocked_total", 0)) + 1
        save_state()


def enforce_apps_and_browser_rules():
    focus_on = is_focus_active_now()
    night_on = is_night_guard_active_now()
    prayer_on = is_prayer_lock_running()
    custom_perm = bool(STATE.get("custom_permanent"))
    shorts_on = bool(STATE.get("shorts_block_enabled")) or bool(STATE.get("shorts_block_permanent"))

    # 1. Enforce blocked macOS applications & Night Guard browsers
    targets = set()
    if custom_perm or focus_on or prayer_on or night_on:
        for app in STATE.get("blocked_packages", []):
            clean = app.replace(".app", "").strip()
            if clean and clean.lower() not in SAFE_MACOS_APPS:
                targets.add(clean)
    if night_on:
        targets.update(NIGHT_GUARD_BROWSERS)
    if prayer_on and not ACTIVE_LOCK_IS_TEST:
        targets.add("Activity Monitor")

    if targets:
        try:
            ps_out = subprocess.check_output(
                ["ps", "-ax", "-o", "comm="],
                stderr=subprocess.DEVNULL,
            ).decode("utf-8", errors="ignore").lower()
            for t in targets:
                if t.lower() in ps_out:
                    subprocess.run(["killall", "-9", t], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    record_shield_block()
        except Exception:
            pass

    # 2. Enforce Browser Tab Keywords & Short-Form Infinite Video on Safari / Chrome / Brave / Arc / Edge
    if shorts_on or custom_perm or focus_on or int(STATE.get("mode", 0)) == 2:
        front_app = run_osascript(
            'tell application "System Events" to get name of first application process whose frontmost is true',
            1.5,
        )
        url_title = ""
        close_script = ""
        if front_app == "Safari":
            url_title = run_osascript(
                'tell application "Safari" to if (count of windows) > 0 then return (URL of current tab of front window) & " " & (name of current tab of front window)',
                1.5,
            )
            close_script = 'tell application "Safari" to close current tab of front window'
        elif front_app in ("Google Chrome", "Brave Browser", "Microsoft Edge", "Arc", "Vivaldi"):
            url_title = run_osascript(
                f'tell application "{front_app}" to if (count of windows) > 0 then return (URL of active tab of front window) & " " & (title of active tab of front window)',
                1.5,
            )
            close_script = f'tell application "{front_app}" to close active tab of front window'

        if url_title:
            combined = url_title.lower()
            should_close = False
            if shorts_on:
                shorts_markers = (
                    "#shorts", "youtube shorts", "youtube.com/shorts/",
                    "instagram reels", "instagram.com/reel/", "instagram.com/reels/",
                    "facebook.com/reel/", "tiktok.com", "kwai.com",
                )
                if any(m in combined for m in shorts_markers):
                    should_close = True
            if not should_close and (custom_perm or focus_on or int(STATE.get("mode", 0)) == 2):
                for kw in STATE.get("blocked_keywords", []):
                    kw_clean = kw.strip().lower()
                    if len(kw_clean) >= 3 and kw_clean in combined:
                        should_close = True
                        break
            if should_close and close_script:
                run_osascript(close_script, 1.5)
                record_shield_block()


# =========================================================================
# Mutual Watchdog & LaunchAgents Auto-Start
# =========================================================================

def is_save_guard_running() -> bool:
    try:
        out = subprocess.check_output(["ps", "-ax", "-o", "command="], stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore")
        return ("Save Guard" in out) or ("Save_Guard_Mac.py" in out)
    except Exception:
        return False


def ensure_save_guard_running():
    if sys.platform != "darwin":
        return
    mode = int(STATE.get("mode", 0))
    if mode not in (1, 2) and not is_focus_active_now():
        return
    if is_save_guard_running():
        return
    guard_bin = os.path.join(get_app_dir(), GUARD_BIN_NAME)
    guard_py = os.path.join(get_app_dir(), "Save_Guard_Mac.py")
    try:
        if os.path.exists(guard_bin):
            subprocess.Popen([guard_bin], close_fds=True)
        elif not getattr(sys, "frozen", False) and os.path.exists(guard_py):
            subprocess.Popen([sys.executable, guard_py], close_fds=True)
    except Exception:
        pass


def is_autostart_task_scheduled() -> bool:
    return os.path.exists(LAUNCH_AGENT_PLIST)


def ensure_autostart_scheduled():
    try:
        os.makedirs(LAUNCH_AGENTS_DIR, exist_ok=True)
        installed_bin = "/Applications/Tawbah.app/Contents/MacOS/Tawbah"
        if getattr(sys, "frozen", False) and os.path.exists(installed_bin):
            prog_args = [installed_bin, "--startup"]
        else:
            prog_args = get_launcher_cmd() + ["--startup"]
        plist_data = {
            "Label": LAUNCH_AGENT_LABEL,
            "ProgramArguments": prog_args,
            "RunAtLoad": True,
            "KeepAlive": False,
            "ProcessType": "Interactive",
        }
        with open(LAUNCH_AGENT_PLIST, "wb") as pf:
            plistlib.dump(plist_data, pf)
    except Exception:
        pass


# =========================================================================
# Autonomous Background Daemon (Prayers, Notifications, Work Break, Watchdog)
# =========================================================================

def show_desktop_toast(message: str):
    safe_msg = message.replace("\\", "\\\\").replace('"', '\\"')
    script = f'display notification "{safe_msg}" with title "تطبيق تَوْبَة"'
    threading.Thread(target=run_osascript, args=(script, 3.0), daemon=True).start()


def background_daemon_loop():
    global CURRENT_LOCK_PROCESS, CURRENT_INQUIRY_PROCESS, CURRENT_WORKBREAK_PROCESS
    global NEXT_WORK_BREAK_TS, ACTIVE_LOCK_END_MONOTONIC, ACTIVE_LOCK_IS_TEST
    last_day = None

    while True:
        try:
            now = datetime.datetime.now()
            today_str = now.strftime("%Y-%m-%d")
            if last_day != today_str:
                TRIGGERED_TODAY.clear()
                PRE_NOTIFIED_TODAY.clear()
                recompute_astronomical_schedule()
                last_day = today_str

            ensure_save_guard_running()
            sync_hosts_rules(force=False, interactive_prompt=False)
            enforce_apps_and_browser_rules()

            excuse_active = is_sharia_excuse_active()
            jam_skipped = {
                s.strip() for s in str(STATE.get("jam_skipped_prayers", "")).split(",") if s.strip()
            }
            mode = int(STATE.get("mode", 0))
            before_mins = int(STATE.get("lock_start_before_minutes", 0))
            dur_mins = int(STATE.get("lock_duration_minutes", 15))
            is_female = str(STATE.get("calc_params", {}).get("userGender", "male")) == "female"

            if not excuse_active:
                for p_key, p_arabic in ARABIC_PRAYER_NAMES.items():
                    if p_key in jam_skipped or p_arabic in jam_skipped:
                        continue
                    p_time_str = PRAYER_SCHEDULE.get(p_key)
                    if not p_time_str:
                        continue

                    try:
                        p_hour, p_min = map(int, p_time_str.split(":"))
                        p_dt = now.replace(hour=p_hour, minute=p_min, second=0, microsecond=0)
                        effective_arabic = "صلاة الجمعة" if (p_key == "Dhuhr" and now.weekday() == 4 and not is_female) else p_arabic
                        lock_start_dt = p_dt - datetime.timedelta(minutes=before_mins)
                        inquiry_dt = p_dt + datetime.timedelta(minutes=dur_mins)
                    except Exception:
                        continue

                    secs_to_lock = (lock_start_dt - now).total_seconds()
                    pre_tag = f"{today_str}_{p_key}_pre5"
                    if 0 < secs_to_lock <= 300 and pre_tag not in PRE_NOTIFIED_TODAY:
                        PRE_NOTIFIED_TODAY.add(pre_tag)
                        mins_rem = max(1, int(math.ceil(secs_to_lock / 60.0)))
                        show_desktop_toast(f"🕌 باقي {mins_rem} دقائق على موعد {effective_arabic} — تهيّأ للقاء الله")

                    lock_tag = f"{today_str}_{p_key}_lock"
                    inquiry_tag = f"{today_str}_{p_key}_inquiry"

                    if lock_start_dt <= now < inquiry_dt:
                        first_trigger = lock_tag not in TRIGGERED_TODAY
                        if first_trigger:
                            TRIGGERED_TODAY.add(lock_tag)
                        if mode in (1, 2):
                            if not is_prayer_lock_running():
                                duration = max(15, int((inquiry_dt - now).total_seconds()))
                                ACTIVE_LOCK_END_MONOTONIC = time.monotonic() + duration
                                ACTIVE_LOCK_IS_TEST = False
                                if first_trigger:
                                    stop_system_media_playback()
                                    gentle = (p_key == "Fajr") and bool(STATE.get("fajr_gentle_wake", True))
                                    ATHAN_ENGINE.play(STATE.get("selected_athan", "adhan_makkah"), gentle_fade=gentle)
                                cmd = get_launcher_cmd() + ["--lock", effective_arabic, str(duration), "0", str(SERVER_PORT), API_SECRET_TOKEN]
                                CURRENT_LOCK_PROCESS = subprocess.Popen(cmd)
                                sync_hosts_rules(force=True, interactive_prompt=False)
                        elif first_trigger:
                            gentle = (p_key == "Fajr") and bool(STATE.get("fajr_gentle_wake", True))
                            ATHAN_ENGINE.play(STATE.get("selected_athan", "adhan_makkah"), gentle_fade=gentle)
                            show_desktop_toast(f"🕌 حان الآن موعد {effective_arabic}")

                    if inquiry_tag not in TRIGGERED_TODAY:
                        should_show_inquiry = False
                        if mode == 0 and now >= inquiry_dt and (now - inquiry_dt).total_seconds() < 120:
                            should_show_inquiry = True
                        elif mode in (1, 2) and (lock_tag in TRIGGERED_TODAY):
                            if not is_prayer_lock_running() and now >= inquiry_dt:
                                should_show_inquiry = True

                        if should_show_inquiry:
                            TRIGGERED_TODAY.add(inquiry_tag)
                            if CURRENT_INQUIRY_PROCESS is None or CURRENT_INQUIRY_PROCESS.poll() is not None:
                                cmd = get_launcher_cmd() + ["--inquiry", effective_arabic, str(SERVER_PORT), API_SECRET_TOKEN]
                                CURRENT_INQUIRY_PROCESS = subprocess.Popen(cmd)

            if STATE.get("work_break_enabled") and not is_prayer_lock_running():
                if NEXT_WORK_BREAK_TS <= 0:
                    NEXT_WORK_BREAK_TS = time.time() + int(STATE.get("work_minutes", 45)) * 60
                elif time.time() >= NEXT_WORK_BREAK_TS:
                    brk_sec = max(30, int(STATE.get("break_minutes", 1)) * 60)
                    NEXT_WORK_BREAK_TS = time.time() + brk_sec + int(STATE.get("work_minutes", 45)) * 60
                    if CURRENT_WORKBREAK_PROCESS is None or CURRENT_WORKBREAK_PROCESS.poll() is not None:
                        cmd = get_launcher_cmd() + ["--workbreak", str(brk_sec), str(SERVER_PORT), API_SECRET_TOKEN]
                        CURRENT_WORKBREAK_PROCESS = subprocess.Popen(cmd)

        except Exception as e:
            print("macOS daemon loop error:", e)

        time.sleep(3)


# =========================================================================
# HTML Templates: Strict Lock Screen, Work Break Screen & Floating Inquiry
# =========================================================================

def get_lock_screen_html(prayer_name: str, duration_seconds: int, is_test: bool, port: int, pinned_contacts: list, token: str = "") -> str:
    contacts_html = ""
    if pinned_contacts:
        chips = "".join(
            f'<span style="background:rgba(255,255,255,0.08);border:1px solid rgba(214,173,97,0.35);'
            f'border-radius:20px;padding:5px 14px;font-size:13px;color:#EED7A1;">'
            f'📞 {c.get("name","")}: {c.get("number","")}</span>'
            for c in pinned_contacts[:3]
        )
        contacts_html = f'<div style="display:flex;gap:10px;flex-wrap:wrap;justify-content:center;margin-bottom:22px;">{chips}</div>'

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>شاشة حظر الصلاة | تَوْبَة</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            background: radial-gradient(circle at center, #0F2E25 0%, #061713 100%);
            color: #FFFFFF;
            font-family: -apple-system, BlinkMacSystemFont, 'Cairo', sans-serif;
            height: 100vh; width: 100vw; overflow: hidden;
            display: flex; flex-direction: column; justify-content: center; align-items: center;
            user-select: none; -webkit-user-select: none;
        }}
        .top-bar {{ position: fixed; top: 24px; left: 28px; z-index: 10; }}
        .mute-btn {{
            background: rgba(255, 255, 255, 0.08); color: #E2E8F0;
            border: 1px solid rgba(255, 255, 255, 0.22);
            padding: 8px 18px; border-radius: 20px; font-size: 13px; font-weight: bold; cursor: pointer;
        }}
        .badge {{
            background: rgba(214, 173, 97, 0.15); border: 1px solid #D6AD61; color: #EED7A1;
            padding: 8px 24px; border-radius: 30px; font-size: 15px; font-weight: bold; margin-bottom: 22px;
        }}
        h1 {{ font-size: 40px; color: #FFFFFF; margin-bottom: 8px; font-weight: 800; text-align: center; }}
        .sub {{ color: #9DBBB3; font-size: 16px; margin-bottom: 32px; text-align: center; }}
        .timer-container {{
            position: relative; width: 240px; height: 240px;
            display: flex; justify-content: center; align-items: center; margin-bottom: 28px;
        }}
        .timer-svg {{ position: absolute; top: 0; left: 0; transform: rotate(-90deg); width: 240px; height: 240px; }}
        .circle-bg {{ fill: none; stroke: rgba(255, 255, 255, 0.08); stroke-width: 10; }}
        .circle-progress {{
            fill: none; stroke: #D6AD61; stroke-width: 10; stroke-linecap: round;
            stroke-dasharray: 691; stroke-dashoffset: 0; transition: stroke-dashoffset 1s linear;
        }}
        .timer-text {{ font-size: 46px; font-weight: 800; color: #FFFFFF; letter-spacing: 2px; z-index: 2; }}
        .verse-box {{
            background: rgba(0, 0, 0, 0.32); border: 1px solid rgba(214, 173, 97, 0.28);
            border-radius: 16px; padding: 16px 36px; max-width: 680px; text-align: center;
            font-size: 20px; color: #F3E5AB; line-height: 1.8; min-height: 80px;
            display: flex; align-items: center; justify-content: center; margin-bottom: 24px;
        }}
        .exit-btn {{
            background: #C62828; color: #FFFFFF; border: none; padding: 12px 32px;
            border-radius: 12px; font-size: 15px; font-weight: bold; cursor: pointer; margin-bottom: 20px;
        }}
        .signature {{ color: #8AB0A5; font-size: 13px; }}
    </style>
</head>
<body>
    <div class="top-bar">
        <button id="muteBtn" class="mute-btn" onclick="muteAthan()">🔇 كتم صوت الأذان</button>
    </div>
    <div class="badge">🕌 حان الآن موعد الوقوف بين يدي الله</div>
    <h1>حان الآن وقت {prayer_name}</h1>
    <div class="sub">تم قفل شاشة الماك بالكامل لأداء الفريضة • لا تنسونا من صالح دعائكم ❤️</div>
    <div class="timer-container">
        <svg class="timer-svg" viewBox="0 0 240 240">
            <circle class="circle-bg" cx="120" cy="120" r="110" />
            <circle id="progressRing" class="circle-progress" cx="120" cy="120" r="110" />
        </svg>
        <div id="timerDisplay" class="timer-text">15:00</div>
    </div>
    <div id="verseDisplay" class="verse-box">
        ﴿ رِجَالٌ لَّا تُلْهِيهِمْ تِجَارَةٌ وَلَا بَيْعٌ عَن ذِكْرِ اللَّهِ وَإِقَامِ الصَّلَاةِ ﴾
    </div>
    {contacts_html}
    {'<button class="exit-btn" onclick="finishLock()">إنهاء التجربة الفورية (وضع الاختبار فقط)</button>' if is_test else ''}
    <div class="signature">✨ مطور البرنامج: سعيد علي ✨</div>
    <script>
        const verses = [
            "﴿ رِجَالٌ لَّا تُلْهِيهِمْ تِجَارَةٌ وَلَا بَيْعٌ عَن ذِكْرِ اللَّهِ وَإِقَامِ الصَّلَاةِ ﴾",
            "﴿ إِنَّ الصَّلَاةَ كَانَتْ عَلَى الْمُؤْمِنِينَ كِتَابًا مَّوْقُوتًا ﴾",
            "﴿ حَافِظُوا عَلَى الصَّلَوَاتِ وَالصَّلَاةِ الْوُسْطَىٰ وَقُومُوا لِلَّهِ قَانِتِينَ ﴾",
            "﴿ وَأَقِمِ الصَّلَاةَ إِنَّ الصَّلَاةَ تَنْهَىٰ عَنِ الْفَحْشَاءِ وَالْمُنْكَرِ ﴾",
            "﴿ وَاسْتَعِينُوا بِالصَّبْرِ وَالصَّلَاةِ وَإِنَّهَا لَكَبِيرَةٌ إِلَّا عَلَى الْخَاشِعِينَ ﴾"
        ];
        let verseIndex = 0;
        let totalSeconds = {duration_seconds};
        let remainingSeconds = totalSeconds;
        const circumference = 2 * Math.PI * 110;
        const timerDisplay = document.getElementById('timerDisplay');
        const verseDisplay = document.getElementById('verseDisplay');
        const progressRing = document.getElementById('progressRing');
        progressRing.style.strokeDasharray = circumference;

        function muteAthan() {{
            fetch('http://127.0.0.1:{port}/api/athan', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json', 'X-Tawbah-Token': '{token}' }},
                body: JSON.stringify({{ action: 'stop' }})
            }}).catch(() => {{}});
            document.getElementById('muteBtn').innerText = '🔇 تم كتم الأذان';
        }}

        function updateUI() {{
            const m = Math.floor(remainingSeconds / 60);
            const s = remainingSeconds % 60;
            timerDisplay.innerText = (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
            const progress = (totalSeconds - remainingSeconds) / Math.max(1, totalSeconds);
            progressRing.style.strokeDashoffset = circumference * progress;
            if (remainingSeconds % 45 === 0 && remainingSeconds > 0) {{
                verseIndex = (verseIndex + 1) % verses.length;
                verseDisplay.innerText = verses[verseIndex];
            }}
        }}

        const timerInterval = setInterval(() => {{
            remainingSeconds--;
            if (remainingSeconds <= 0) {{
                clearInterval(timerInterval);
                finishLock();
            }} else {{
                updateUI();
            }}
        }}, 1000);

        window.addEventListener('contextmenu', e => {{ e.preventDefault(); return false; }}, true);
        window.addEventListener('keydown', e => {{ e.preventDefault(); e.stopPropagation(); return false; }}, true);

        function finishLock() {{
            fetch('http://127.0.0.1:{port}/api/stopPrayerLock', {{
                method: 'POST',
                headers: {{ 'X-Tawbah-Token': '{token}' }}
            }}).finally(() => {{ window.close(); }});
        }}
        updateUI();
    </script>
</body>
</html>"""


def get_work_break_html(duration_seconds: int) -> str:
    dhikr = random.choice(WORK_DHIKR_LIST)
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>استراحة عمل وذكر | تَوْبَة</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            background: radial-gradient(circle at center, #0E3A47 0%, #071A24 100%);
            color: #FFFFFF; font-family: -apple-system, BlinkMacSystemFont, 'Cairo', sans-serif;
            height: 100vh; width: 100vw; overflow: hidden;
            display: flex; flex-direction: column; justify-content: center; align-items: center;
            user-select: none; -webkit-user-select: none;
        }}
        .badge {{
            background: rgba(96, 165, 250, 0.16); border: 1px solid #60A5FA; color: #BFDBFE;
            padding: 8px 24px; border-radius: 30px; font-size: 15px; font-weight: bold; margin-bottom: 22px;
        }}
        h1 {{ font-size: 34px; color: #F8FAFC; margin-bottom: 14px; font-weight: 800; text-align: center; }}
        .dhikr {{
            background: rgba(255,255,255,0.06); border: 1px solid rgba(96, 165, 250, 0.35);
            border-radius: 20px; padding: 24px 40px; max-width: 760px;
            font-size: 28px; font-weight: bold; color: #93C5FD; text-align: center;
            line-height: 1.7; margin-bottom: 28px;
        }}
        .timer {{ font-size: 48px; font-weight: 800; color: #FFFFFF; margin-bottom: 16px; }}
        .sub {{ font-size: 14px; color: #94A3B8; }}
    </style>
</head>
<body>
    <div class="badge">🌿 استراحة قصيرة للعينين والقلب</div>
    <h1>قِفْ وَامْشِ قَلِيلاً وَأَرِحْ بَصَرَكَ مَعَ ذِكْرِ اللَّهِ</h1>
    <div class="dhikr">{dhikr}</div>
    <div id="t" class="timer">01:00</div>
    <div class="sub">تُفتح الشاشة تلقائياً فور انتهاء الثواني المعدودة</div>
    <script>
        let rem = {duration_seconds};
        const el = document.getElementById('t');
        function render() {{
            const m = Math.floor(rem / 60);
            const s = rem % 60;
            el.innerText = (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
        }}
        render();
        setInterval(() => {{
            rem--;
            if (rem <= 0) {{ window.close(); }}
            else {{ render(); }}
        }}, 1000);
    </script>
</body>
</html>"""


def get_inquiry_html(prayer_name: str, port: int, token: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>متابعة أداء الصلاة | تطبيق تَوْبَة</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            background: linear-gradient(145deg, #061713 0%, #0F2E25 100%);
            color: #FFFFFF; font-family: -apple-system, BlinkMacSystemFont, sans-serif;
            height: 100vh; width: 100vw;
            display: flex; flex-direction: column; justify-content: space-between; align-items: center;
            padding: 24px; user-select: none; overflow: hidden;
            border: 2px solid rgba(214, 173, 97, 0.45); border-radius: 18px;
        }}
        .header {{ text-align: center; }}
        .icon {{ font-size: 36px; margin-bottom: 6px; }}
        h2 {{ font-size: 21px; color: #F8FAFC; font-weight: 800; margin-bottom: 6px; }}
        .sub {{ font-size: 13px; color: #9DBBB3; line-height: 1.4; }}
        .btn-group {{ display: flex; flex-direction: column; gap: 10px; width: 100%; }}
        .btn {{
            width: 100%; padding: 12px 16px; border-radius: 14px; border: none;
            font-size: 14.5px; font-weight: bold; cursor: pointer;
        }}
        .btn-yes {{
            background: linear-gradient(135deg, #0B4D41 0%, #15803D 100%);
            color: #FFFFFF; border: 1px solid rgba(214, 173, 97, 0.45);
        }}
        .btn-no {{
            background: rgba(255, 255, 255, 0.08);
            color: #CBD5E1; border: 1px solid rgba(255, 255, 255, 0.15);
        }}
        .footer {{ text-align: center; font-size: 11px; color: #D6AD61; line-height: 1.5; }}
        #feedbackMsg {{ display: none; font-size: 16px; font-weight: bold; color: #4ADE80; padding: 20px; text-align: center; }}
    </style>
</head>
<body>
    <div id="mainContent" style="width:100%;display:flex;flex-direction:column;align-items:center;height:100%;justify-content:space-between;">
        <div class="header">
            <div class="icon">🤲</div>
            <h2>هل أدّيت {prayer_name}؟</h2>
            <div class="sub">سجّل طاعتك لتحديث جدول صلواتك وقضائك اليومي</div>
        </div>
        <div class="btn-group">
            <button class="btn btn-yes" onclick="submitAnswer('prayedOnTime')">✨ نعم، أدّيت الصلاة بحمد الله</button>
            <button class="btn btn-no" onclick="submitAnswer('missed')">❌ لم أتمكن بعد (تسجيل كفائتة للقضاء)</button>
        </div>
        <div class="footer">
            <div>⏳ تُغلق النافذة تلقائياً بعد 30 دقيقة في حال عدم التواجد أمام الجهاز</div>
        </div>
    </div>
    <div id="feedbackMsg">تقبل الله منا ومنكم صالح الأعمال 🤲</div>
    <script>
        const port = {port};
        const prayerName = "{prayer_name}";
        window.addEventListener('contextmenu', e => {{ e.preventDefault(); return false; }}, true);
        function submitAnswer(ans) {{
            document.getElementById('mainContent').style.display = 'none';
            document.getElementById('feedbackMsg').style.display = 'block';
            fetch(`http://127.0.0.1:${{port}}/api/submitPrayerAnswer`, {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json', 'X-Tawbah-Token': '{token}' }},
                body: JSON.stringify({{ answer: ans, prayerName: prayerName }})
            }}).finally(() => {{ setTimeout(() => {{ window.close(); }}, 1000); }});
        }}
        setTimeout(() => {{ submitAnswer('unanswered'); }}, 30 * 60 * 1000);
    </script>
</body>
</html>"""


# =========================================================================
# Subprocess Window Runners (Cocoa Kiosk Lock, WorkBreak, Inquiry, Pickers)
# =========================================================================

def _enable_macos_kiosk_presentation(enable: bool):
    """Applies macOS NSApplicationPresentationOptions to lock Cmd+Tab, Cmd+Opt+Esc, Dock & Menu Bar."""
    if not HAS_APPKIT:
        return
    try:
        app = AppKit.NSApplication.sharedApplication()
        if enable:
            opts = (
                AppKit.NSApplicationPresentationHideDock
                | AppKit.NSApplicationPresentationHideMenuBar
                | AppKit.NSApplicationPresentationDisableProcessSwitching
                | AppKit.NSApplicationPresentationDisableForceQuit
                | AppKit.NSApplicationPresentationDisableSessionTermination
            )
            app.setPresentationOptions_(opts)
        else:
            app.setPresentationOptions_(AppKit.NSApplicationPresentationDefault)
    except Exception:
        pass


def run_lock_screen(prayer_name: str, duration_seconds: int, is_test: bool, port: int, token: str = ""):
    load_state()
    pinned = STATE.get("pinned_contacts", [])
    win_title = f"شاشة حظر الصلاة | {prayer_name}"
    html = get_lock_screen_html(prayer_name, duration_seconds, is_test, port, pinned, token)
    can_close = [bool(is_test)]

    def allow_close_after_timer():
        if not is_test:
            time.sleep(0.6)
            _enable_macos_kiosk_presentation(True)
        time.sleep(max(1, duration_seconds - 1))
        can_close[0] = True
        _enable_macos_kiosk_presentation(False)

    threading.Thread(target=allow_close_after_timer, daemon=True).start()

    if not HAS_WEBVIEW:
        time.sleep(duration_seconds)
        ATHAN_ENGINE.stop()
        return

    window = webview.create_window(
        title=win_title,
        html=html,
        fullscreen=True,
        on_top=True,
        frameless=True,
        confirm_close=False,
    )
    window.events.closing += (lambda: can_close[0])
    try:
        webview.start(private_mode=False, debug=False)
    finally:
        _enable_macos_kiosk_presentation(False)
        ATHAN_ENGINE.stop()


def run_work_break_screen(duration_seconds: int):
    html = get_work_break_html(duration_seconds)
    can_close = [False]

    def allow_close_after():
        time.sleep(max(1, duration_seconds - 1))
        can_close[0] = True

    threading.Thread(target=allow_close_after, daemon=True).start()
    window = webview.create_window(
        title="استراحة عمل وذكر | تَوْبَة",
        html=html,
        fullscreen=True,
        on_top=True,
        frameless=True,
        confirm_close=False,
    )
    window.events.closing += (lambda: can_close[0])
    webview.start(private_mode=False, debug=False)


def run_inquiry_window(prayer_name: str, port: int, token: str = ""):
    html = get_inquiry_html(prayer_name, port, token)
    webview.create_window(
        title="متابعة أداء الصلاة | تطبيق تَوْبَة",
        html=html,
        width=450,
        height=320,
        resizable=False,
        on_top=True,
        frameless=True,
        confirm_close=False,
    )
    webview.start(private_mode=False, debug=False)


def run_picker_subprocess(mode: str):
    """Uses native macOS osascript Finder dialogs (zero Tcl/Tk dependency)."""
    result = {}
    try:
        if mode == "--pick-exe":
            chosen = run_osascript(
                'POSIX path of (choose file with prompt "اختر التطبيق المراد حجبه" default location "/Applications")',
                60.0,
            )
            if chosen:
                base = os.path.basename(chosen.rstrip("/")).replace(".app", "")
                if base and base.lower() not in SAFE_MACOS_APPS:
                    result["executables"] = [base]
        elif mode == "--pick-folder":
            folder = run_osascript('POSIX path of (choose folder with prompt "اختر مجلد البرامج أو الألعاب لفحصه")', 60.0)
            apps = []
            if folder and os.path.isdir(folder):
                for entry in os.listdir(folder):
                    if entry.lower().endswith(".app"):
                        name = entry[:-4].strip()
                        if name and name.lower() not in SAFE_MACOS_APPS and name not in apps:
                            apps.append(name)
            result["executables"] = apps[:30]
        elif mode == "--save-backup":
            default_name = sys.argv[2] if len(sys.argv) > 2 else "tawbah_backup.json"
            src_tmp = sys.argv[3] if len(sys.argv) > 3 else ""
            dest = run_osascript(
                f'POSIX path of (choose file name with prompt "حفظ النسخة الاحتياطية لتطبيق تَوْبَة" default name "{default_name}")',
                60.0,
            )
            if dest and src_tmp and os.path.exists(src_tmp):
                shutil.copyfile(src_tmp, dest)
                result["saved"] = True
        elif mode == "--open-backup":
            src = run_osascript(
                'POSIX path of (choose file with prompt "استعادة نسخة احتياطية لتطبيق تَوْبَة")',
                60.0,
            )
            if src and os.path.exists(src):
                with open(src, "r", encoding="utf-8") as sf:
                    result["content"] = sf.read()
                result["opened"] = True
    except Exception:
        pass
    sys.stdout.write(json.dumps(result, ensure_ascii=False))
    sys.stdout.flush()


def run_uninstall_cleanup():
    try:
        load_state()
        with STATE_LOCK:
            STATE["uninstall_in_progress"] = True
            STATE["clean_exit_allowed"] = True
            save_state()
        for p in (USER_PREF_SEAL, SYSTEM_SEAL, LAUNCH_AGENT_PLIST):
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
        subprocess.run(["killall", "-9", GUARD_BIN_NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        disable_clean_dns()
    except Exception:
        pass


# =========================================================================
# Helper Payload Builders
# =========================================================================

def build_blocker_config_payload() -> dict:
    rem = max(0, int(float(STATE.get("focus_until_epoch", 0)) - time.time()))
    return {
        "packages": STATE.get("blocked_packages", []),
        "domains": STATE.get("blocked_domains", []),
        "keywords": STATE.get("blocked_keywords", []),
        "permanent": bool(STATE.get("custom_permanent", False)),
        "focusActive": rem > 0,
        "focusRemainingSeconds": rem,
    }


def build_guards_payload() -> dict:
    eff_end = get_fajr_end_minute() if STATE.get("night_guard_until_fajr", True) else int(STATE.get("night_guard_end_min", 300))
    perm = bool(STATE.get("shorts_block_permanent", False))
    return {
        "nightGuardEnabled": bool(STATE.get("night_guard_enabled", False)),
        "nightGuardStartMin": int(STATE.get("night_guard_start_min", 23 * 60 + 30)),
        "nightGuardEndMin": int(STATE.get("night_guard_end_min", 5 * 60)),
        "nightGuardUntilFajr": bool(STATE.get("night_guard_until_fajr", True)),
        "nightGuardEffectiveEndMin": eff_end,
        "nightGuardActiveNow": is_night_guard_active_now(),
        "shortsBlockPermanent": perm,
        "shortsBlockEnabled": perm or bool(STATE.get("shorts_block_enabled", False)),
    }


def build_recovery_payload() -> dict:
    today_key = datetime.date.today().isoformat()
    if STATE.get("blocked_day_key") != today_key:
        STATE["blocked_day_key"] = today_key
        STATE["blocked_today"] = 0
    active = bool(STATE.get("recovery_active", False))
    start_ep = float(STATE.get("recovery_start_epoch", 0))
    elapsed_sec = max(0.0, time.time() - start_ep) if (active and start_ep > 0) else 0.0
    clean_days = int(elapsed_sec // 86400)
    clean_hours = int((elapsed_sec % 86400) // 3600)
    best = max(int(STATE.get("best_streak_days", 0)), clean_days)
    if best != STATE.get("best_streak_days"):
        STATE["best_streak_days"] = best
        save_state()
    return {
        "isActive": active,
        "cleanDays": clean_days,
        "cleanHours": clean_hours,
        "bestStreakDays": best,
        "blockedTotal": int(STATE.get("blocked_total", 0)),
        "blockedToday": int(STATE.get("blocked_today", 0)),
    }


def build_tasbih_payload() -> dict:
    today_key = datetime.date.today().isoformat()
    if STATE.get("tasbih_day_key") != today_key:
        STATE["tasbih_day_key"] = today_key
        STATE["tasbih_daily"] = 0
    idx = int(STATE.get("tasbih_index", 0)) % len(TASBIH_PHRASES)
    return {
        "khushuBadgesCount": int(STATE.get("khushu_badges_count", 0)),
        "khushuLastScore": 100,
        "khushuAverageScore": 100,
        "tasbihDaily": int(STATE.get("tasbih_daily", 0)),
        "tasbihTotal": int(STATE.get("tasbih_total", 0)),
        "tasbihIndex": idx,
        "tasbihPhrase": TASBIH_PHRASES[idx],
        "tasbihPhrases": TASBIH_PHRASES,
    }


# =========================================================================
# Threaded Local Web & API Server
# =========================================================================

class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


class TawbahMacServerHandler(http.server.SimpleHTTPRequestHandler):
    def end_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", f"http://127.0.0.1:{SERVER_PORT}")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Tawbah-Token")
        self.send_header("Cache-Control", "no-cache")

    def _is_authorized(self) -> bool:
        tok = self.headers.get("X-Tawbah-Token", "")
        return bool(tok) and hmac.compare_digest(tok, API_SECRET_TOKEN)

    def _send_json(self, payload: dict, status: int = 200):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_cors_headers()
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_cors_headers()
        self.end_headers()

    def do_POST(self):
        global CURRENT_LOCK_PROCESS, CURRENT_INQUIRY_PROCESS, CURRENT_WORKBREAK_PROCESS
        global NEXT_WORK_BREAK_TS, SCANNED_APPS_CACHE, ACTIVE_LOCK_END_MONOTONIC, ACTIVE_LOCK_IS_TEST

        parsed = urllib.parse.urlparse(self.path)
        if not parsed.path.startswith("/api/"):
            self.send_error(404, "Not Found")
            return

        p = parsed.path
        if p != "/api/showMainWindow" and not self._is_authorized():
            self._send_json({"success": False, "error": "unauthorized"}, status=403)
            return

        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else "{}"
        try:
            data = json.loads(body) if body else {}
        except Exception:
            data = {}

        resp = {"success": True}

        if p == "/api/localStorage":
            save_local_storage_mirror(data)

        elif p == "/api/showMainWindow":
            bring_main_window_to_front()
            resp["engineBuild"] = ENGINE_BUILD_ID
            resp["exePath"] = os.path.abspath(sys.executable)

        elif p == "/api/startPrayerLock":
            prayer_name = data.get("prayerName", "صلاة الظهر")
            duration_seconds = max(5, int(data.get("durationSeconds", 15 * 60)))
            is_test = bool(data.get("isTest", False))
            if is_prayer_lock_running() and not ACTIVE_LOCK_IS_TEST and time.monotonic() < ACTIVE_LOCK_END_MONOTONIC:
                self._send_json({"success": False, "error": "real_lock_active"}, status=403)
                return
            if CURRENT_LOCK_PROCESS and CURRENT_LOCK_PROCESS.poll() is None:
                try:
                    CURRENT_LOCK_PROCESS.terminate()
                except Exception:
                    pass
            ACTIVE_LOCK_IS_TEST = is_test
            ACTIVE_LOCK_END_MONOTONIC = time.monotonic() + duration_seconds
            stop_system_media_playback()
            ATHAN_ENGINE.play(STATE.get("selected_athan", "adhan_makkah"), gentle_fade=False)
            cmd = get_launcher_cmd() + ["--lock", prayer_name, str(duration_seconds), str(int(is_test)), str(SERVER_PORT), API_SECRET_TOKEN]
            CURRENT_LOCK_PROCESS = subprocess.Popen(cmd)
            sync_hosts_rules(force=True, interactive_prompt=False)

        elif p == "/api/stopPrayerLock":
            if not ACTIVE_LOCK_IS_TEST and time.monotonic() < (ACTIVE_LOCK_END_MONOTONIC - 1.5):
                self._send_json({"success": False, "error": "prayer_lock_protected"}, status=403)
                return
            ATHAN_ENGINE.stop()
            if CURRENT_LOCK_PROCESS and CURRENT_LOCK_PROCESS.poll() is None:
                try:
                    CURRENT_LOCK_PROCESS.terminate()
                except Exception:
                    pass
            CURRENT_LOCK_PROCESS = None
            sync_hosts_rules(force=True, interactive_prompt=False)

        elif p == "/api/showPrayerInquiry":
            prayer_name = data.get("prayerName", "صلاة الظهر")
            if CURRENT_INQUIRY_PROCESS and CURRENT_INQUIRY_PROCESS.poll() is None:
                try:
                    CURRENT_INQUIRY_PROCESS.terminate()
                except Exception:
                    pass
            cmd = get_launcher_cmd() + ["--inquiry", prayer_name, str(SERVER_PORT), API_SECRET_TOKEN]
            CURRENT_INQUIRY_PROCESS = subprocess.Popen(cmd)

        elif p == "/api/submitPrayerAnswer":
            ans = data.get("answer", "prayedOnTime")
            p_name = data.get("prayerName", "صلاة الظهر")
            record = {
                "answer": ans,
                "prayerName": p_name,
                "timestamp": int(time.time() * 1000),
            }
            PENDING_PRAYER_ANSWERS.append(record)
            try:
                all_records = []
                if os.path.exists(RECORDS_FILE):
                    with open(RECORDS_FILE, "r", encoding="utf-8") as rf:
                        all_records = json.load(rf)
                all_records.append(record)
                with open(RECORDS_FILE, "w", encoding="utf-8") as rf:
                    json.dump(all_records, rf, ensure_ascii=False, indent=2)
            except Exception:
                pass
            resp["record"] = record

        elif p == "/api/setAppMode":
            requested_mode = int(data.get("mode", 0))
            with STATE_LOCK:
                new_mode = max(int(STATE.get("mode", 0)), requested_mode)
                STATE["mode"] = new_mode
                STATE["clean_exit_allowed"] = False
                save_state()
            if new_mode == 2:
                enable_clean_dns()
            if new_mode in (1, 2):
                ensure_save_guard_running()
                ensure_autostart_scheduled()
            sync_hosts_rules(force=True, interactive_prompt=(new_mode == 2))
            resp["mode"] = new_mode
            resp["protectionActive"] = is_clean_dns_active()

        elif p == "/api/startProtection":
            ok = enable_clean_dns()
            resp["success"] = ok
            resp["protectionActive"] = ok

        elif p == "/api/stopProtection":
            disable_clean_dns()
            resp["protectionActive"] = is_clean_dns_active()

        elif p == "/api/syncPrayerSchedule":
            sched = data.get("prayerSchedule")
            if isinstance(sched, dict) and sched:
                PRAYER_SCHEDULE.update(sched)
                try:
                    with open(SCHEDULE_FILE, "w", encoding="utf-8") as sf:
                        json.dump(PRAYER_SCHEDULE, sf, ensure_ascii=False, indent=2)
                except Exception:
                    pass
            with STATE_LOCK:
                if "lockStartBeforeMinutes" in data:
                    STATE["lock_start_before_minutes"] = int(data["lockStartBeforeMinutes"])
                if "lockDurationMinutes" in data:
                    STATE["lock_duration_minutes"] = int(data["lockDurationMinutes"])
                save_state()
            resp["synced"] = True

        elif p == "/api/setAppLanguage":
            with STATE_LOCK:
                STATE["language_code"] = str(data.get("languageCode", "ar"))
                save_state()

        elif p == "/api/setRamadanOverrideMode":
            with STATE_LOCK:
                STATE["ramadan_override_mode"] = int(data.get("overrideMode", 0))
                save_state()

        elif p == "/api/athan":
            action = data.get("action", "")
            key = data.get("athanKey", STATE.get("selected_athan", "adhan_makkah"))
            if action == "select":
                with STATE_LOCK:
                    STATE["selected_athan"] = key
                    save_state()
            elif action == "preview":
                ATHAN_ENGINE.play(key, gentle_fade=False)
            elif action == "stop":
                ATHAN_ENGINE.stop()
            resp["selectedAthan"] = STATE.get("selected_athan", "adhan_makkah")
            resp["isPlaying"] = ATHAN_ENGINE.is_playing

        elif p == "/api/tasbih":
            act = data.get("action", "increment")
            with STATE_LOCK:
                today_key = datetime.date.today().isoformat()
                if STATE.get("tasbih_day_key") != today_key:
                    STATE["tasbih_day_key"] = today_key
                    STATE["tasbih_daily"] = 0
                if act == "increment":
                    STATE["tasbih_daily"] = int(STATE.get("tasbih_daily", 0)) + 1
                    STATE["tasbih_total"] = int(STATE.get("tasbih_total", 0)) + 1
                    if STATE["tasbih_daily"] % 33 == 0:
                        STATE["tasbih_index"] = (int(STATE.get("tasbih_index", 0)) + 1) % len(TASBIH_PHRASES)
                elif act == "switch":
                    STATE["tasbih_index"] = (int(STATE.get("tasbih_index", 0)) + 1) % len(TASBIH_PHRASES)
                save_state()
            resp.update(build_tasbih_payload())

        elif p == "/api/browseWindowsAppOrFolder":
            is_folder = bool(data.get("folder", False))
            flag = "--pick-folder" if is_folder else "--pick-exe"
            try:
                out = subprocess.check_output(get_launcher_cmd() + [flag]).decode("utf-8", errors="ignore")
                parsed_out = json.loads(out) if out.strip() else {}
                exes = parsed_out.get("executables", [])
                SCANNED_APPS_CACHE = []
                resp["executables"] = exes
            except Exception as e:
                resp["executables"] = []
                resp["error"] = str(e)

        elif p == "/api/customBlockConfig":
            with STATE_LOCK:
                focus_locked = is_focus_active_now()
                covenant = int(STATE.get("mode", 0)) in (1, 2)
                if not focus_locked:
                    STATE["blocked_packages"] = list(data.get("packages", []))
                    STATE["blocked_domains"] = list(data.get("domains", []))
                    STATE["blocked_keywords"] = list(data.get("keywords", []))
                    if not (covenant and STATE.get("custom_permanent")):
                        STATE["custom_permanent"] = bool(data.get("permanent", False))
                else:
                    for k_state, k_in in (("blocked_packages", "packages"), ("blocked_domains", "domains"), ("blocked_keywords", "keywords")):
                        cur = list(STATE.get(k_state, []))
                        for item in data.get(k_in, []):
                            if item not in cur:
                                cur.append(item)
                        STATE[k_state] = cur
                save_state()
            sync_hosts_rules(force=True, interactive_prompt=False)
            resp.update(build_blocker_config_payload())

        elif p == "/api/startFocusSession":
            mins = max(1, int(data.get("durationMinutes", 20)))
            with STATE_LOCK:
                new_until = time.time() + mins * 60
                STATE["focus_until_epoch"] = max(float(STATE.get("focus_until_epoch", 0)), new_until)
                save_state()
            ensure_save_guard_running()
            sync_hosts_rules(force=True, interactive_prompt=False)
            resp.update(build_blocker_config_payload())

        elif p == "/api/stopFocusSession":
            force_stop = bool(data.get("force", False))
            if int(STATE.get("mode", 0)) == 0 or force_stop:
                with STATE_LOCK:
                    STATE["focus_until_epoch"] = 0.0
                    save_state()
                sync_hosts_rules(force=True, interactive_prompt=False)
            resp.update(build_blocker_config_payload())

        elif p == "/api/pinnedContacts":
            contacts = data.get("contacts", [])
            if isinstance(contacts, list):
                with STATE_LOCK:
                    STATE["pinned_contacts"] = contacts[:3]
                    save_state()
            resp["contacts"] = STATE.get("pinned_contacts", [])

        elif p == "/api/recoveryStats":
            reset = bool(data.get("reset", False))
            with STATE_LOCK:
                if reset or not STATE.get("recovery_active") or float(STATE.get("recovery_start_epoch", 0)) <= 0:
                    STATE["recovery_active"] = True
                    STATE["recovery_start_epoch"] = time.time()
                save_state()
            resp.update(build_recovery_payload())

        elif p == "/api/syncExtraPrefs":
            with STATE_LOCK:
                if "shariaExcuseUntilMs" in data:
                    STATE["sharia_excuse_until_ms"] = int(data["shariaExcuseUntilMs"])
                if "jamSkippedPrayers" in data:
                    STATE["jam_skipped_prayers"] = str(data["jamSkippedPrayers"])
                if "fajrGentleWake" in data:
                    STATE["fajr_gentle_wake"] = bool(data["fajrGentleWake"])
                if "qadaaPlanActive" in data:
                    STATE["qadaa_plan_active"] = bool(data["qadaaPlanActive"])
                if "qadaaRatio" in data:
                    STATE["qadaa_ratio"] = int(data["qadaaRatio"])
                if "calcParamsJson" in data and data["calcParamsJson"]:
                    try:
                        cp = json.loads(data["calcParamsJson"])
                        if isinstance(cp, dict):
                            STATE["calc_params"].update(cp)
                            recompute_astronomical_schedule()
                    except Exception:
                        pass
                save_state()

        elif p == "/api/guardsConfig":
            with STATE_LOCK:
                if "nightGuardEnabled" in data:
                    STATE["night_guard_enabled"] = bool(data["nightGuardEnabled"])
                if "nightGuardStartMin" in data:
                    STATE["night_guard_start_min"] = int(data["nightGuardStartMin"])
                if "nightGuardEndMin" in data:
                    STATE["night_guard_end_min"] = int(data["nightGuardEndMin"])
                if "nightGuardUntilFajr" in data:
                    STATE["night_guard_until_fajr"] = bool(data["nightGuardUntilFajr"])
                perm = bool(STATE.get("shorts_block_permanent", False)) or bool(data.get("shortsBlockPermanent", False))
                STATE["shorts_block_permanent"] = perm
                if perm:
                    STATE["shorts_block_enabled"] = True
                elif "shortsBlockEnabled" in data:
                    STATE["shorts_block_enabled"] = bool(data["shortsBlockEnabled"])
                save_state()
            sync_hosts_rules(force=True, interactive_prompt=False)
            resp.update(build_guards_payload())

        elif p == "/api/nativeBackup":
            incoming = data.get("data")
            if isinstance(incoming, dict):
                with STATE_LOCK:
                    was_perm = bool(STATE.get("shorts_block_permanent", False))
                    for k in (
                        "blocked_packages", "blocked_domains", "blocked_keywords", "custom_permanent",
                        "pinned_contacts", "night_guard_enabled", "night_guard_start_min",
                        "night_guard_end_min", "night_guard_until_fajr", "shorts_block_enabled",
                        "shorts_block_permanent", "work_break_enabled", "work_minutes", "break_minutes",
                    ):
                        if k in incoming:
                            STATE[k] = incoming[k]
                    if incoming.get("shorts_permanent") is True or was_perm:
                        STATE["shorts_block_permanent"] = True
                        STATE["shorts_block_enabled"] = True
                    save_state()
                sync_hosts_rules(force=True, interactive_prompt=False)

        elif p == "/api/exportBackupFile":
            content = str(data.get("content", "{}"))
            fname = str(data.get("fileName", "tawbah_backup.json"))
            tmp_src = os.path.join(DATA_DIR, "_export_tmp.json")
            try:
                with open(tmp_src, "w", encoding="utf-8") as tf:
                    tf.write(content)
                out = subprocess.check_output(get_launcher_cmd() + ["--save-backup", fname, tmp_src]).decode("utf-8", errors="ignore")
                res_obj = json.loads(out) if out.strip() else {}
                resp["success"] = bool(res_obj.get("saved", False))
            except Exception:
                resp["success"] = False

        elif p == "/api/importBackupFile":
            try:
                out = subprocess.check_output(get_launcher_cmd() + ["--open-backup"]).decode("utf-8", errors="ignore")
                res_obj = json.loads(out) if out.strip() else {}
                if res_obj.get("opened") and "content" in res_obj:
                    resp["success"] = True
                    resp["content"] = res_obj["content"]
                else:
                    resp["success"] = False
            except Exception:
                resp["success"] = False

        elif p == "/api/openExternalUrl":
            url = str(data.get("url", "")).strip()
            if url.startswith(("http://", "https://")):
                subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                resp["success"] = False

        elif p == "/api/workBreak":
            if data.get("action") == "test":
                if CURRENT_WORKBREAK_PROCESS is None or CURRENT_WORKBREAK_PROCESS.poll() is not None:
                    cmd = get_launcher_cmd() + ["--workbreak", "15"]
                    CURRENT_WORKBREAK_PROCESS = subprocess.Popen(cmd)
            else:
                with STATE_LOCK:
                    if "enabled" in data:
                        STATE["work_break_enabled"] = bool(data["enabled"])
                    if "workMinutes" in data:
                        STATE["work_minutes"] = max(5, int(data["workMinutes"]))
                    if "breakMinutes" in data:
                        STATE["break_minutes"] = max(1, int(data["breakMinutes"]))
                    save_state()
                NEXT_WORK_BREAK_TS = time.time() + int(STATE.get("work_minutes", 45)) * 60
            resp["workBreakEnabled"] = bool(STATE.get("work_break_enabled", False))
            resp["workMinutes"] = int(STATE.get("work_minutes", 45))
            resp["breakMinutes"] = int(STATE.get("break_minutes", 1))

        self._send_json(resp)

    def do_GET(self):
        global PENDING_LAUNCH_ACTION
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            idx_file = os.path.join(self.directory, "index.html")
            if os.path.exists(idx_file):
                with open(idx_file, "r", encoding="utf-8") as f:
                    html_raw = f.read()
                injected = html_raw.replace(
                    "/*__TAWBAH_SESSION_TOKEN_INJECT__*/",
                    f'window.__TAWBAH_TOKEN__ = "{API_SECRET_TOKEN}";',
                )
                raw_bytes = injected.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw_bytes)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(raw_bytes)
                return

        if not parsed.path.startswith("/api/"):
            super().do_GET()
            return

        if not self._is_authorized():
            self._send_json({"error": "unauthorized"}, status=403)
            return

        p = parsed.path
        resp = {}

        if p == "/api/localStorage":
            resp = load_local_storage_mirror()
        elif p == "/api/isProtectionActive":
            resp["active"] = is_clean_dns_active() or bool(STATE.get("adult_shield_manual"))
        elif p == "/api/getPendingPrayerAnswer":
            if PENDING_PRAYER_ANSWERS:
                ans = PENDING_PRAYER_ANSWERS.pop(0)
                resp = {
                    "hasAnswer": True,
                    "answer": ans["answer"],
                    "prayerName": ans["prayerName"],
                    "timestamp": ans["timestamp"],
                }
            else:
                resp = {"hasAnswer": False}
        elif p == "/api/status":
            resp = {
                "isLockActive": is_prayer_lock_running(),
                "mode": int(STATE.get("mode", 0)),
                "protectionActive": is_clean_dns_active(),
                "prayerSchedule": PRAYER_SCHEDULE,
            }
        elif p == "/api/athan":
            resp = {
                "selectedAthan": STATE.get("selected_athan", "adhan_makkah"),
                "isPlaying": ATHAN_ENGINE.is_playing,
            }
        elif p == "/api/tasbih":
            resp = build_tasbih_payload()
        elif p == "/api/getLaunchableApps":
            resp = {"apps": scan_macos_applications()}
        elif p == "/api/customBlockConfig":
            resp = build_blocker_config_payload()
        elif p == "/api/pinnedContacts":
            resp = {"contacts": STATE.get("pinned_contacts", [])}
        elif p == "/api/recoveryStats":
            resp = build_recovery_payload()
        elif p == "/api/guardsConfig":
            resp = build_guards_payload()
        elif p == "/api/nativeBackup":
            resp = {
                k: STATE.get(k)
                for k in (
                    "blocked_packages", "blocked_domains", "blocked_keywords", "custom_permanent",
                    "pinned_contacts", "night_guard_enabled", "night_guard_start_min",
                    "night_guard_end_min", "night_guard_until_fajr", "shorts_block_enabled",
                    "shorts_block_permanent", "work_break_enabled", "work_minutes", "break_minutes",
                )
            }
        elif p == "/api/consumeLaunchAction":
            act = PENDING_LAUNCH_ACTION
            PENDING_LAUNCH_ACTION = None
            resp = {"action": act or ""}
        elif p == "/api/windowsStatus":
            resp = {
                "platform": "macos",
                "version": APP_VERSION,
                "engineBuild": ENGINE_BUILD_ID,
                "isAdmin": is_admin(),
                "saveGuardRunning": is_save_guard_running(),
                "autoStartScheduled": is_autostart_task_scheduled(),
                "workBreakEnabled": bool(STATE.get("work_break_enabled", False)),
                "workMinutes": int(STATE.get("work_minutes", 45)),
                "breakMinutes": int(STATE.get("break_minutes", 1)),
                "athanPlaying": ATHAN_ENGINE.is_playing,
                "selectedAthan": STATE.get("selected_athan", "adhan_makkah"),
            }

        self._send_json(resp)

    def log_message(self, format, *args):
        pass


# =========================================================================
# Single-Instance File Lock, Native Cocoa Reopen Lifecycle & Entry Point
# =========================================================================

MAIN_WINDOW_HIDDEN = False
_QUIT_REQUESTED = False
_BOOT_READY_MONOTONIC = 0.0
_COCOA_ACTIVATION_OBSERVER = None


def _do_bring_window_front_on_main_thread():
    global MAIN_WINDOW_HIDDEN
    MAIN_WINDOW_HIDDEN = False
    try:
        if ACTIVE_WINDOW is not None:
            try:
                ACTIVE_WINDOW.show()
            except Exception as e:
                log_engine_event(f"ACTIVE_WINDOW.show error: {e}")
            try:
                ACTIVE_WINDOW.restore()
            except Exception:
                pass
            if HAS_APPKIT:
                ns_win = getattr(ACTIVE_WINDOW, "native", None)
                if ns_win is not None:
                    try:
                        ns_win.deminiaturize_(None)
                    except Exception:
                        pass
                    try:
                        ns_win.makeKeyAndOrderFront_(None)
                        ns_win.orderFrontRegardless()
                    except Exception:
                        pass
        if HAS_APPKIT:
            ns_app = AppKit.NSApplication.sharedApplication()
            ns_app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyRegular)
            ns_app.unhide_(None)
            ns_app.activateIgnoringOtherApps_(True)
    except Exception as e:
        log_engine_event(f"_do_bring_window_front_on_main_thread error: {e}")


def bring_main_window_to_front():
    if not HAS_WEBVIEW or ACTIVE_WINDOW is None:
        url = f"http://127.0.0.1:{SERVER_PORT}/index.html"
        subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return
    try:
        from PyObjCTools import AppHelper
        AppHelper.callAfter(_do_bring_window_front_on_main_thread)
    except Exception:
        _do_bring_window_front_on_main_thread()


def _attach_cocoa_hooks_on_main_thread():
    global _COCOA_ACTIVATION_OBSERVER
    if not HAS_APPKIT:
        return
    try:
        import objc
        from Foundation import NSNotificationCenter, NSObject

        ns_app = AppKit.NSApplication.sharedApplication()
        delegate = ns_app.delegate()
        if delegate is not None:
            del_cls = type(delegate)

            def _reopen_handler(self, sender, has_visible_windows):
                _do_bring_window_front_on_main_thread()
                return True

            def _terminate_after_last_closed(self, sender):
                return False

            def _should_terminate(self, sender):
                global _QUIT_REQUESTED, MAIN_WINDOW_HIDDEN
                mode = int(STATE.get("mode", 0))
                if mode in (1, 2) or is_focus_active_now():
                    try:
                        if ACTIVE_WINDOW is not None:
                            MAIN_WINDOW_HIDDEN = True
                            ACTIVE_WINDOW.hide()
                    except Exception:
                        pass
                    return 0  # NSTerminateCancel
                _QUIT_REQUESTED = True
                with STATE_LOCK:
                    STATE["clean_exit_allowed"] = True
                    save_state()
                return 1  # NSTerminateNow

            reopen_sel = objc.selector(
                _reopen_handler,
                selector=b"applicationShouldHandleReopen:hasVisibleWindows:",
                signature=objc._C_NSBOOL + b"@:@" + objc._C_NSBOOL,
            )
            last_closed_sel = objc.selector(
                _terminate_after_last_closed,
                selector=b"applicationShouldTerminateAfterLastWindowClosed:",
                signature=objc._C_NSBOOL + b"@:@",
            )
            term_sel = objc.selector(
                _should_terminate,
                selector=b"applicationShouldTerminate:",
                signature=objc._C_NSUInteger + b"@:@",
            )
            for _sel in (reopen_sel, last_closed_sel, term_sel):
                try:
                    objc.classAddMethods(del_cls, [_sel])
                except Exception:
                    pass

        class _TawbahActivationObserver(NSObject):
            def onAppActivated_(self, notification):
                if time.monotonic() >= _BOOT_READY_MONOTONIC and MAIN_WINDOW_HIDDEN:
                    _do_bring_window_front_on_main_thread()

        _COCOA_ACTIVATION_OBSERVER = _TawbahActivationObserver.alloc().init()
        NSNotificationCenter.defaultCenter().addObserver_selector_name_object_(
            _COCOA_ACTIVATION_OBSERVER,
            b"onAppActivated:",
            AppKit.NSApplicationDidBecomeActiveNotification,
            None,
        )
    except Exception as e:
        log_engine_event(f"_attach_cocoa_hooks_on_main_thread error: {e}")


def _terminate_other_tawbah_instances(holder_pid: int = 0):
    my_pid = os.getpid()
    if holder_pid and holder_pid != my_pid:
        try:
            os.kill(holder_pid, signal.SIGTERM)
        except Exception:
            pass
    try:
        out = subprocess.check_output(["ps", "-ax", "-o", "pid=,command="], stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore")
        for line in out.splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) < 2:
                continue
            pid = int(parts[0])
            cmd_str = parts[1]
            if pid == my_pid:
                continue
            if "/MacOS/Tawbah" in cmd_str or "tawbah_macos_launcher.py" in cmd_str:
                try:
                    os.kill(pid, signal.SIGTERM)
                except Exception:
                    pass
    except Exception:
        pass


def acquire_main_instance_or_signal(is_startup: bool):
    if fcntl is None:
        return None
    fh = open(INSTANCE_LOCK_FILE, "a+", encoding="utf-8")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fh.seek(0)
        fh.truncate()
        fh.write(str(os.getpid()))
        fh.flush()
        globals()["_MACOS_LOCK_FH"] = fh
        return fh
    except OSError:
        holder_pid = 0
        try:
            fh.seek(0)
            raw_pid = fh.read().strip()
            if raw_pid.isdigit():
                holder_pid = int(raw_pid)
        except Exception:
            pass

        if is_startup:
            sys.exit(0)

        takeover_needed = False
        try:
            port = PREFERRED_PORTS[0]
            if os.path.exists(PORT_LOCK_FILE):
                with open(PORT_LOCK_FILE, "r", encoding="utf-8") as pf:
                    port = int(pf.read().strip())
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/showMainWindow",
                data=b"{}",
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                resp_data = json.loads(resp.read().decode("utf-8") or "{}")
            running_build = str(resp_data.get("engineBuild", ""))
            running_exe = str(resp_data.get("exePath", ""))
            my_exe = os.path.abspath(sys.executable)
            if running_build != ENGINE_BUILD_ID:
                takeover_needed = True
            elif running_exe.startswith("/Volumes/") and my_exe.startswith("/Applications/"):
                takeover_needed = True
        except Exception as e:
            log_engine_event(f"showMainWindow signal failed, taking over: {e}")
            takeover_needed = True

        if not takeover_needed:
            sys.exit(0)

        # Cleanly replace stale/older or DMG-mounted instance with this /Applications instance
        _terminate_other_tawbah_instances(holder_pid)
        for _ in range(15):
            time.sleep(0.15)
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                fh.seek(0)
                fh.truncate()
                fh.write(str(os.getpid()))
                fh.flush()
                globals()["_MACOS_LOCK_FH"] = fh
                return fh
            except OSError:
                continue
        sys.exit(0)


def bind_deterministic_server(web_dir: str):
    global SERVER_PORT
    handler_factory = lambda *args, **kw: TawbahMacServerHandler(*args, directory=web_dir, **kw)
    for candidate in PREFERRED_PORTS:
        try:
            srv = ThreadedTCPServer(("127.0.0.1", candidate), handler_factory)
            SERVER_PORT = candidate
            try:
                with open(PORT_LOCK_FILE, "w", encoding="utf-8") as pf:
                    pf.write(str(SERVER_PORT))
            except Exception:
                pass
            return srv
        except OSError:
            continue
    srv = ThreadedTCPServer(("127.0.0.1", 0), handler_factory)
    SERVER_PORT = srv.server_address[1]
    return srv


def run_main_app(start_minimized: bool = False):
    global ACTIVE_WINDOW, MAIN_WINDOW_HIDDEN, _BOOT_READY_MONOTONIC
    acquire_main_instance_or_signal(is_startup=start_minimized)
    load_state()
    ensure_autostart_scheduled()
    sync_hosts_rules(force=True, interactive_prompt=False)
    ensure_save_guard_running()

    if getattr(sys, "frozen", False):
        web_dir = resource_path("web")
    else:
        web_dir = resource_path(os.path.join("build", "web"))

    server = bind_deterministic_server(web_dir)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=background_daemon_loop, daemon=True).start()

    url = f"http://127.0.0.1:{SERVER_PORT}/index.html"
    MAIN_WINDOW_HIDDEN = bool(start_minimized)
    _BOOT_READY_MONOTONIC = time.monotonic() + (2.5 if start_minimized else 0.2)

    if not HAS_WEBVIEW:
        if not start_minimized:
            subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        while True:
            time.sleep(3600)

    try:
        window = webview.create_window(
            title="تطبيق تَوْبَة | رفيق الصلاة والاستقامة",
            url=url,
            width=1180,
            height=820,
            min_size=(440, 620),
            resizable=True,
            fullscreen=False,
            hidden=start_minimized,
            confirm_close=False,
        )
        ACTIVE_WINDOW = window

        def on_closing():
            global MAIN_WINDOW_HIDDEN
            if _QUIT_REQUESTED and int(STATE.get("mode", 0)) == 0 and not is_focus_active_now():
                with STATE_LOCK:
                    STATE["clean_exit_allowed"] = True
                    save_state()
                return True
            try:
                MAIN_WINDOW_HIDDEN = True
                window.hide()
                return False
            except Exception as e:
                log_engine_event(f"on_closing hide error: {e}")
                return False

        def on_webview_started():
            try:
                from PyObjCTools import AppHelper
                AppHelper.callAfter(_attach_cocoa_hooks_on_main_thread)
                if not start_minimized:
                    AppHelper.callAfter(_do_bring_window_front_on_main_thread)
            except Exception as e:
                log_engine_event(f"on_webview_started error: {e}")

        window.events.closing += on_closing
        webview.start(on_webview_started, private_mode=False, debug=False)
        os._exit(0)
    except Exception as e:
        log_engine_event(f"webview runtime fallback error: {e}")
        ACTIVE_WINDOW = None
        if not start_minimized:
            subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        while True:
            time.sleep(3600)


def run_self_test():
    """Verifies all native PyObjC/Cocoa WebView frameworks inside the frozen macOS bundle."""
    import AppKit as _ak
    import Cocoa as _co
    import Foundation as _fd
    import objc as _ob
    import Quartz as _qz
    import Security as _sec
    import UniformTypeIdentifiers as _uti
    import WebKit as _wk
    import webview as _wv
    import webview.platforms.cocoa as _wvc
    from PyObjCTools import AppHelper as _ah
    assert all([_ak, _co, _fd, _ob, _qz, _sec, _uti, _wk, _wv, _wvc, _ah])
    web_dir = resource_path("web") if getattr(sys, "frozen", False) else resource_path(os.path.join("build", "web"))
    assert os.path.exists(os.path.join(web_dir, "index.html")), f"Missing index.html in {web_dir}"
    print(f"SELF_TEST_OK::{ENGINE_BUILD_ID}")


def main():
    if "--self-test" in sys.argv:
        run_self_test()
        sys.exit(0)

    if "--uninstall-cleanup" in sys.argv:
        run_uninstall_cleanup()
        sys.exit(0)

    for picker_flag in ("--pick-exe", "--pick-folder", "--save-backup", "--open-backup"):
        if picker_flag in sys.argv:
            run_picker_subprocess(picker_flag)
            sys.exit(0)

    if "--toast" in sys.argv:
        idx = sys.argv.index("--toast")
        msg = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else "تطبيق تَوْبَة"
        show_desktop_toast(msg)
        sys.exit(0)

    if "--lock" in sys.argv:
        p_name = sys.argv[2] if len(sys.argv) > 2 else "صلاة الظهر"
        dur = int(sys.argv[3]) if len(sys.argv) > 3 else 900
        test_flag = bool(int(sys.argv[4])) if len(sys.argv) > 4 else False
        p_port = int(sys.argv[5]) if len(sys.argv) > 5 else PREFERRED_PORTS[0]
        tok = sys.argv[6] if len(sys.argv) > 6 else ""
        run_lock_screen(p_name, dur, test_flag, p_port, tok)
        sys.exit(0)

    if "--workbreak" in sys.argv:
        dur = int(sys.argv[2]) if len(sys.argv) > 2 else 60
        run_work_break_screen(dur)
        sys.exit(0)

    if "--inquiry" in sys.argv:
        p_name = sys.argv[2] if len(sys.argv) > 2 else "صلاة الظهر"
        p_port = int(sys.argv[3]) if len(sys.argv) > 3 else PREFERRED_PORTS[0]
        tok = sys.argv[4] if len(sys.argv) > 4 else ""
        run_inquiry_window(p_name, p_port, tok)
        sys.exit(0)

    start_minimized = ("--startup" in sys.argv)
    run_main_app(start_minimized=start_minimized)


if __name__ == "__main__":
    main()
