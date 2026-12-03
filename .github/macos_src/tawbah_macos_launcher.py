# -*- coding: utf-8 -*-
"""
Tawbah Native macOS Engine (v1.4.0 — Pure macOS Architecture)
Crafted specifically for Apple macOS (Apple Silicon & Intel Universal2):
- Native AppKit + WKWebView Multi-Display Kiosk Lock (NSScreen.screens() + NSScreenSaverWindowLevel + All Spaces)
- Main-thread NSApplicationPresentationOptions blocking Cmd+Tab, Cmd+Q, Cmd+W, Force Quit, Dock & Menu Bar
- Instant Dual-Channel Athan Mute & Lifecycle Watcher (WKScriptMessageHandler + same-origin HTTP + process-exit reaper)
- Live macOS Menu Bar Status Item (NSStatusBar) with next-prayer countdown & 1-click controls
- Optional Quiet Menu-Bar Mode (hides Dock icon when main window closes) + NSWorkspace Wake observer
- Dual-layer macOS Family Shield: /etc/hosts + IPv4/IPv6 Clean DNS via networksetup & Touch ID
- Safari, Chrome, Brave, Arc & Edge Short-Form Video (Shorts/Reels/TikTok) & keyword closer
- iCloud Drive 1-Click Backup + IP/Timezone auto-location + Independent macOS DMG Self-Updater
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
    import Foundation
    import objc
    import WebKit
    from PyObjCTools import AppHelper
    HAS_APPKIT = True
except ImportError:
    HAS_APPKIT = False

# =========================================================================
# Constants & Paths
# =========================================================================

APP_VERSION = "1.4.0"
MACOS_BUILD_NUMBER = 11
ENGINE_BUILD_ID = "1.4.0-mac11"
MACOS_UPDATE_MANIFEST_URL = "https://raw.githubusercontent.com/saeedali33/Tawbah/main/macos_update.json"
DEFAULT_MACOS_DMG_URL = "https://saeedali33.github.io/Tawbah/downloads/Tawbah_macOS_v1.4.0.dmg"

PREFERRED_PORTS = [47831, 47832, 47833, 47834, 47835]
SERVER_PORT = PREFERRED_PORTS[0]
HOSTS_PATH = "/etc/hosts"
HOSTS_START_MARKER = "# >>> TAWBAH_DESKTOP_SHIELD_START <<<"
HOSTS_END_MARKER = "# <<< TAWBAH_DESKTOP_SHIELD_END <<<"
GUARD_BIN_NAME = "Save Guard"
LAUNCH_AGENT_LABEL = "com.saeedali.tawbah"

HOME_DIR = os.path.expanduser("~")
DATA_DIR = os.path.join(HOME_DIR, "Library", "Application Support", "Tawbah")
ICLOUD_DRIVE_ROOT = os.path.join(HOME_DIR, "Library", "Mobile Documents", "com~apple~CloudDocs")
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


_FAMILY_FILTER_B64 = (
    "cG9ybmh1Yi5jb208eG54eC5jb208eHZpZGVvcy5jb208eGhhbXN0ZXIuY29tPHlvdXBvcm4uY29t"
    "PHJlZHR1YmUuY29tPGJyYXp6ZXJzLmNvbTxvbmx5ZmFucy5jb208Y2hhdHVyYmF0ZS5jb208c3RyaXBjaGF0LmNvbQ=="
)
PERMANENT_FAMILY_DOMAINS = []
for _base_dom in base64.b64decode(_FAMILY_FILTER_B64).decode("utf-8").split("<"):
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

TIMEZONE_CITY_FALLBACKS = {
    "Africa/Cairo": (30.0444, 31.2357, "Cairo"),
    "Asia/Riyadh": (24.7136, 46.6753, "Riyadh"),
    "Asia/Dubai": (25.2048, 55.2708, "Dubai"),
    "Asia/Kuwait": (29.3759, 47.9774, "Kuwait"),
    "Asia/Qatar": (25.2854, 51.5310, "Doha"),
    "Asia/Bahrain": (26.2285, 50.5860, "Manama"),
    "Asia/Muscat": (23.5880, 58.3829, "Muscat"),
    "Asia/Amman": (31.9454, 35.9284, "Amman"),
    "Asia/Jerusalem": (31.7683, 35.2137, "Jerusalem"),
    "Asia/Gaza": (31.5017, 34.4668, "Gaza"),
    "Africa/Casablanca": (33.5731, -7.5898, "Casablanca"),
    "Africa/Algiers": (36.7538, 3.0588, "Algiers"),
    "Africa/Tunis": (36.8065, 10.1815, "Tunis"),
    "Europe/Istanbul": (41.0082, 28.9784, "Istanbul"),
    "Europe/London": (51.5072, -0.1276, "London"),
    "America/New_York": (40.7128, -74.0060, "New York"),
}


def resource_path(relative_path: str) -> str:
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
        cand = os.path.join(base, relative_path)
        if os.path.exists(cand):
            return cand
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
    """Runs a shell command directly if root, or via native macOS Touch ID / password prompt."""
    try:
        if is_admin():
            res = subprocess.run(["/bin/sh", "-c", shell_cmd], capture_output=True, timeout=30)
            return res.returncode == 0
        escaped = shell_cmd.replace("\\", "\\\\").replace('"', '\\"')
        osa = f'do shell script "{escaped}" with administrator privileges'
        res = subprocess.run(["osascript", "-e", osa], capture_output=True, timeout=90)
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
    # macOS Exclusive Preferences
    "hide_dock_when_closed": False,
    "menu_bar_countdown_enabled": True,
    "automation_granted_cached": False,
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

MAC_UPDATE_STATE = {
    "hasUpdate": False,
    "latestVersion": APP_VERSION,
    "latestBuildNumber": MACOS_BUILD_NUMBER,
    "dmgUrl": DEFAULT_MACOS_DMG_URL,
    "changelog": "",
    "updating": False,
    "progress": 0.0,
    "statusText": "",
    "error": "",
    "notifiedBuild": 0,
    "lastCheckedAt": 0.0,
}

CURRENT_LOCK_PROCESS = None
CURRENT_INQUIRY_PROCESS = None
CURRENT_WORKBREAK_PROCESS = None
ACTIVE_LOCK_END_MONOTONIC = 0.0
ACTIVE_LOCK_IS_TEST = True
ACTIVE_LOCK_PRAYER_NAME = "صلاة الظهر"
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
            log_engine_event(f"macOS state load error: {e}")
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
            log_engine_event(f"macOS state save error: {e}")


def load_local_storage_mirror() -> dict:
    d = {}
    try:
        if os.path.exists(LOCAL_STORAGE_FILE):
            with open(LOCAL_STORAGE_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                d = loaded
    except Exception:
        d = {}
    if "flutter.app_language_code" not in d:
        lang = str(STATE.get("language_code", "ar") or "ar")
        if lang not in ("ar", "en"):
            lang = "ar"
        d["flutter.app_language_code"] = json.dumps(lang)
    return d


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
        log_engine_event(f"LocalStorage mirror save error: {e}")


# =========================================================================
# Multi-Method Astronomical Prayer Calculator & Next-Prayer Helper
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
        log_engine_event(f"Schedule recompute error: {e}")


def compute_next_prayer_summary() -> tuple:
    """Returns (short_ar_name, hh_mm_countdown, full_menu_line) for the macOS Menu Bar."""
    now = datetime.datetime.now()
    is_female = str(STATE.get("calc_params", {}).get("userGender", "male")) == "female"
    short_names = {
        "Fajr": "الفجر",
        "Dhuhr": "الجمعة" if (now.weekday() == 4 and not is_female) else "الظهر",
        "Asr": "العصر",
        "Maghrib": "المغرب",
        "Isha": "العشاء",
    }
    candidates = []
    for k in ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"):
        t_str = PRAYER_SCHEDULE.get(k)
        if not t_str or ":" not in t_str:
            continue
        try:
            hh, mm = map(int, t_str.split(":"))
            dt = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if dt > now:
                candidates.append((dt, short_names[k], t_str))
        except Exception:
            pass
    if not candidates:
        t_str = PRAYER_SCHEDULE.get("Fajr", "04:45")
        try:
            hh, mm = map(int, t_str.split(":"))
        except Exception:
            hh, mm = 4, 45
        dt = (now + datetime.timedelta(days=1)).replace(hour=hh, minute=mm, second=0, microsecond=0)
        candidates.append((dt, "الفجر", t_str))

    candidates.sort(key=lambda x: x[0])
    target_dt, s_name, clock_str = candidates[0]
    rem_sec = max(0, int((target_dt - now).total_seconds()))
    rem_h = rem_sec // 3600
    rem_m = (rem_sec % 3600) // 60
    cd_str = f"{rem_h:02d}:{rem_m:02d}"
    return s_name, cd_str, f"الصلاة القادمة: {s_name} ({clock_str}) • باقي {cd_str}"


# =========================================================================
# Native macOS Audio Player (afplay + Guaranteed Stop & Media Pause)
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
            log_engine_event(f"Audio file missing: {mp3_path}")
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
            except Exception as e:
                log_engine_event(f"afplay start error: {e}")
                self._proc = None

    def stop(self):
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                try:
                    self._proc.terminate()
                    self._proc.wait(timeout=0.4)
                except Exception:
                    try:
                        self._proc.kill()
                    except Exception:
                        pass
            self._proc = None
            # Also reap any orphaned afplay child playing Tawbah audio
            try:
                subprocess.run(
                    ["pkill", "-9", "-f", "afplay.*adhan"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                pass
            if self._saved_vol is not None:
                saved = self._saved_vol
                self._saved_vol = None
                threading.Thread(
                    target=run_osascript,
                    args=(f"set volume output volume {saved}", 2.0),
                    daemon=True,
                ).start()

    @property
    def is_playing(self) -> bool:
        p = self._proc
        return p is not None and p.poll() is None


ATHAN_ENGINE = MacOSAthanAudioEngine()


def spawn_lock_subprocess_with_athan_watcher(prayer_name: str, duration_seconds: int, is_test: bool):
    """Spawns the native Cocoa Kiosk Lock subprocess and guarantees Athan stops whenever lock exits."""
    global CURRENT_LOCK_PROCESS, ACTIVE_LOCK_IS_TEST, ACTIVE_LOCK_END_MONOTONIC, ACTIVE_LOCK_PRAYER_NAME
    if CURRENT_LOCK_PROCESS and CURRENT_LOCK_PROCESS.poll() is None:
        try:
            CURRENT_LOCK_PROCESS.terminate()
        except Exception:
            pass
    ACTIVE_LOCK_PRAYER_NAME = prayer_name
    ACTIVE_LOCK_IS_TEST = bool(is_test)
    ACTIVE_LOCK_END_MONOTONIC = time.monotonic() + duration_seconds
    cmd = get_launcher_cmd() + [
        "--lock", prayer_name, str(duration_seconds), str(int(bool(is_test))), str(SERVER_PORT), API_SECRET_TOKEN
    ]
    proc = subprocess.Popen(cmd)
    CURRENT_LOCK_PROCESS = proc

    def _reaper():
        try:
            proc.wait()
        except Exception:
            pass
        if CURRENT_LOCK_PROCESS is proc:
            ATHAN_ENGINE.stop()

    threading.Thread(target=_reaper, daemon=True).start()
    return proc


# =========================================================================
# Dual-Layer macOS Web Shield, Location, Automation & Self-Updater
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


def check_macos_automation_permission(interactive: bool = False) -> bool:
    try:
        res = subprocess.run(
            ["osascript", "-e", 'tell application "System Events" to get name of first process whose frontmost is true'],
            capture_output=True,
            text=True,
            timeout=4.0,
        )
        ok = res.returncode == 0 and bool((res.stdout or "").strip())
        with STATE_LOCK:
            STATE["automation_granted_cached"] = ok
            save_state()
        if not ok and interactive:
            subprocess.Popen(
                ["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Automation"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return ok
    except Exception:
        return False


def detect_macos_location() -> dict:
    """Detects city coordinates on macOS via privacy-safe IP lookup with /etc/localtime offline fallback."""
    for url in ("https://ipwho.is/", "https://ipapi.co/json/"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "TawbahMacOS/1.4"})
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                d = json.loads(resp.read().decode("utf-8", errors="ignore"))
            lat = d.get("latitude")
            lng = d.get("longitude")
            if lat is not None and lng is not None and d.get("success", True) is not False:
                return {
                    "success": True,
                    "lat": float(lat),
                    "lng": float(lng),
                    "city": str(d.get("city", "")),
                    "source": "network",
                }
        except Exception:
            continue

    # Offline fallback via macOS timezone symlink (/var/db/timezone/zoneinfo/...)
    try:
        real_tz = os.path.realpath("/etc/localtime")
        for tz_key, (lat, lng, cname) in TIMEZONE_CITY_FALLBACKS.items():
            if tz_key in real_tz:
                return {"success": True, "lat": lat, "lng": lng, "city": cname, "source": "timezone"}
    except Exception:
        pass
    return {"success": False, "error": "unavailable"}


def check_macos_remote_update(notify_user: bool = True) -> dict:
    try:
        req = urllib.request.Request(
            f"{MACOS_UPDATE_MANIFEST_URL}?t={int(time.time())}",
            headers={"User-Agent": "TawbahMacOSUpdater/1.4", "Cache-Control": "no-cache"},
        )
        with urllib.request.urlopen(req, timeout=6.0) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        remote_build = int(data.get("macBuildNumber", data.get("buildNumber", MACOS_BUILD_NUMBER)))
        remote_ver = str(data.get("version", APP_VERSION))
        dmg_url = str(data.get("macosUrl", data.get("dmgUrl", DEFAULT_MACOS_DMG_URL)))
        changelog = str(data.get("changelog", ""))
        has_upd = remote_build > MACOS_BUILD_NUMBER
        MAC_UPDATE_STATE.update({
            "hasUpdate": has_upd,
            "latestVersion": remote_ver,
            "latestBuildNumber": remote_build,
            "dmgUrl": dmg_url,
            "changelog": changelog,
            "lastCheckedAt": time.time(),
        })
        if has_upd and notify_user and MAC_UPDATE_STATE.get("notifiedBuild") != remote_build:
            MAC_UPDATE_STATE["notifiedBuild"] = remote_build
            show_desktop_toast(f"يتوفر تحديث جديد لنسخة الماك ({remote_ver}) — افتح قسم الحماية للتثبيت التلقائي بضغطة واحدة")
    except Exception as e:
        log_engine_event(f"macOS update check failed: {e}")
    return dict(MAC_UPDATE_STATE)


def run_macos_self_update_worker(dmg_url: str = None):
    if MAC_UPDATE_STATE.get("updating"):
        return
    target_url = (dmg_url or MAC_UPDATE_STATE.get("dmgUrl") or DEFAULT_MACOS_DMG_URL).strip()
    MAC_UPDATE_STATE.update({
        "updating": True,
        "progress": 4.0,
        "statusText": "جاري الاتصال بخادم التحديث لتحميل حزمة الماك...",
        "error": "",
    })
    tmp_dmg = "/tmp/Tawbah_macOS_Update.dmg"
    mnt_dir = "/tmp/tawbah_macos_upd_mnt"
    try:
        req = urllib.request.Request(target_url, headers={"User-Agent": "TawbahMacOSUpdater/1.4"})
        with urllib.request.urlopen(req, timeout=60) as resp, open(tmp_dmg, "wb") as out_f:
            total = int(resp.headers.get("Content-Length", 0) or (45 * 1024 * 1024))
            downloaded = 0
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out_f.write(chunk)
                downloaded += len(chunk)
                pct = min(82.0, 5.0 + (downloaded / max(1, total)) * 77.0)
                MAC_UPDATE_STATE["progress"] = round(pct, 1)
                MAC_UPDATE_STATE["statusText"] = "جاري تحميل حزمة الماك الجديدة..."

        MAC_UPDATE_STATE["progress"] = 86.0
        MAC_UPDATE_STATE["statusText"] = "جاري فتح حزمة التحديث وفحصها..."
        subprocess.run(["hdiutil", "detach", mnt_dir, "-force"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.makedirs(mnt_dir, exist_ok=True)
        att = subprocess.run(
            ["hdiutil", "attach", tmp_dmg, "-mountpoint", mnt_dir, "-nobrowse", "-readonly"],
            capture_output=True,
            timeout=30,
        )
        src_app = os.path.join(mnt_dir, "Tawbah.app")
        if att.returncode != 0 or not os.path.exists(src_app):
            raise RuntimeError("تعذر تركيب ملف DMG المحمّل")

        MAC_UPDATE_STATE["progress"] = 93.0
        MAC_UPDATE_STATE["statusText"] = "جاري تثبيت النسخة الجديدة في مجلد التطبيقات..."
        dest_app = "/Applications/Tawbah.app"
        if os.access("/Applications", os.W_OK):
            subprocess.run(["rm", "-rf", dest_app], check=False)
            cp_res = subprocess.run(["ditto", src_app, dest_app], capture_output=True, timeout=45)
            ok_copy = (cp_res.returncode == 0)
        else:
            ok_copy = run_privileged_shell(f'rm -rf "{dest_app}" && ditto "{src_app}" "{dest_app}" && xattr -cr "{dest_app}"')
        subprocess.run(["xattr", "-cr", dest_app], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["hdiutil", "detach", mnt_dir, "-force"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        if not ok_copy:
            raise RuntimeError("لم يتم منح الإذن لنسخ التحديث داخل /Applications")

        MAC_UPDATE_STATE["progress"] = 100.0
        MAC_UPDATE_STATE["statusText"] = "اكتمل التحديث! جاري إعادة تشغيل برنامج تَوْبَة..."
        show_desktop_toast("تم تحديث برنامج تَوْبَة لنظام الماك بنجاح — جاري إعادة التشغيل")
        with STATE_LOCK:
            STATE["clean_exit_allowed"] = True
            save_state()
        subprocess.run(["killall", "-9", GUARD_BIN_NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ATHAN_ENGINE.stop()
        subprocess.Popen(
            ["/bin/sh", "-c", f'sleep 1.0 && open "{dest_app}"'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        time.sleep(0.2)
        os._exit(0)
    except Exception as e:
        log_engine_event(f"Self-update error: {e}")
        subprocess.run(["hdiutil", "detach", mnt_dir, "-force"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        MAC_UPDATE_STATE.update({
            "updating": False,
            "error": str(e),
            "statusText": "تعذر إكمال التحديث التلقائي",
        })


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
# Autonomous Background Daemon (Prayers, Menu Bar Refresh, Auto-Update)
# =========================================================================

def show_desktop_toast(message: str):
    safe_msg = message.replace("\\", "\\\\").replace('"', '\\"')
    script = f'display notification "{safe_msg}" with title "تَوْبَة لنظام الماك"'
    threading.Thread(target=run_osascript, args=(script, 3.0), daemon=True).start()


def background_daemon_loop():
    global CURRENT_INQUIRY_PROCESS, CURRENT_WORKBREAK_PROCESS, NEXT_WORK_BREAK_TS
    last_day = None
    boot_ts = time.monotonic()
    did_initial_update_check = False

    while True:
        try:
            now = datetime.datetime.now()
            today_str = now.strftime("%Y-%m-%d")
            if last_day != today_str:
                TRIGGERED_TODAY.clear()
                PRE_NOTIFIED_TODAY.clear()
                recompute_astronomical_schedule()
                last_day = today_str

            # Automatic independent macOS update check (25s after launch, then every 6 hours)
            if not did_initial_update_check and (time.monotonic() - boot_ts) >= 25.0:
                did_initial_update_check = True
                threading.Thread(target=check_macos_remote_update, args=(True,), daemon=True).start()
            elif did_initial_update_check and (time.time() - float(MAC_UPDATE_STATE.get("lastCheckedAt", 0))) >= 6 * 3600:
                MAC_UPDATE_STATE["lastCheckedAt"] = time.time()
                threading.Thread(target=check_macos_remote_update, args=(True,), daemon=True).start()

            ensure_save_guard_running()
            sync_hosts_rules(force=False, interactive_prompt=False)
            enforce_apps_and_browser_rules()
            schedule_menubar_title_refresh()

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
                        show_desktop_toast(f"🕌 باقي {mins_rem} دقائق على موعد {effective_arabic} — احفظ عملك وتهيّأ للصلاة")

                    lock_tag = f"{today_str}_{p_key}_lock"
                    inquiry_tag = f"{today_str}_{p_key}_inquiry"

                    if lock_start_dt <= now < inquiry_dt:
                        first_trigger = lock_tag not in TRIGGERED_TODAY
                        if first_trigger:
                            TRIGGERED_TODAY.add(lock_tag)
                        if mode in (1, 2):
                            if not is_prayer_lock_running():
                                duration = max(15, int((inquiry_dt - now).total_seconds()))
                                if first_trigger:
                                    stop_system_media_playback()
                                    gentle = (p_key == "Fajr") and bool(STATE.get("fajr_gentle_wake", True))
                                    ATHAN_ENGINE.play(STATE.get("selected_athan", "adhan_makkah"), gentle_fade=gentle)
                                spawn_lock_subprocess_with_athan_watcher(effective_arabic, duration, is_test=False)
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
            log_engine_event(f"macOS daemon loop error: {e}")

        time.sleep(3)


# =========================================================================
# Pure macOS Sanctuary HTML Templates (Served Same-Origin + Native Bridge)
# =========================================================================

def get_lock_screen_html(prayer_name: str, duration_seconds: int, is_test: bool, port: int, token: str = "", is_secondary_screen: bool = False) -> str:
    mosque_svg = (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#EED7A1" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 3c-2.5 2.4-4 4.7-4 7h8c0-2.3-1.5-4.6-4-7z"/>'
        '<path d="M5 10h14v10H5z"/><path d="M10 20v-4a2 2 0 0 1 4 0v4"/><path d="M12 2v1"/>'
        '</svg>'
    )
    mute_svg = (
        '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/>'
        '<line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/>'
        '</svg>'
    )
    test_btn = (
        '<button class="exit-btn" onclick="finishLock()">إنهاء المعاينة الفورية (وضع الاختبار)</button>'
        if is_test else ""
    )
    badge_text = "شاشة إضافية مقفلة لأداء الصلاة" if is_secondary_screen else "حان الآن موعد الوقوف بين يدي الله"
    sub_text = (
        "أقِم صلاتك بخشوع • تُفتح جميع شاشات الماك تلقائياً فور انتهاء الوقت"
        if is_secondary_screen
        else "تم قفل شاشة الماك بالكامل لأداء الفريضة • تقبّل الله طاعتكم وصالح دعائكم"
    )

    template = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>شاشة حظر الصلاة | تَوْبَة لنظام الماك</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        html, body {
            background: radial-gradient(circle at 50% 38%, #123E32 0%, #071A15 64%, #04110E 100%);
            color: #FFFFFF;
            font-family: -apple-system, BlinkMacSystemFont, 'SF Arabic', 'Geeza Pro', 'Cairo', sans-serif;
            width: 100vw;
            height: 100vh;
            overflow: hidden;
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
            padding: clamp(38px, 5vh, 56px) clamp(24px, 4vw, 56px) clamp(24px, 3.5vh, 42px);
            user-select: none;
            -webkit-user-select: none;
        }
        .topbar {
            position: fixed;
            top: clamp(32px, 4.4vh, 46px);
            left: clamp(24px, 3.2vw, 44px);
            right: clamp(24px, 3.2vw, 44px);
            display: flex;
            justify-content: space-between;
            align-items: center;
            z-index: 10;
        }
        .brand-pill {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 8px 18px;
            border-radius: 999px;
            background: rgba(214, 173, 97, 0.12);
            border: 1px solid rgba(214, 173, 97, 0.34);
            color: #EED7A1;
            font-size: 13.5px;
            font-weight: 700;
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
        }
        .mute-btn {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: rgba(255, 255, 255, 0.10);
            color: #F8FAFC;
            border: 1px solid rgba(255, 255, 255, 0.26);
            padding: 9px 20px;
            border-radius: 999px;
            font-family: inherit;
            font-size: 13.5px;
            font-weight: 700;
            cursor: pointer;
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            transition: all 0.18s ease;
        }
        .mute-btn:hover {
            background: rgba(214, 173, 97, 0.22);
            border-color: rgba(214, 173, 97, 0.65);
        }
        .mute-btn.muted {
            background: rgba(21, 128, 61, 0.28);
            border-color: rgba(74, 222, 128, 0.55);
            color: #DCFCE7;
        }
        .center-stack {
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            text-align: center;
            max-width: 760px;
            width: 100%;
            gap: clamp(12px, 1.8vh, 20px);
        }
        .badge {
            display: inline-flex;
            align-items: center;
            gap: 9px;
            background: rgba(214, 173, 97, 0.14);
            border: 1px solid rgba(214, 173, 97, 0.65);
            color: #F3DFAC;
            padding: 8px 24px;
            border-radius: 999px;
            font-size: clamp(13.5px, 1.6vh, 15.5px);
            font-weight: 700;
            box-shadow: 0 0 26px rgba(214, 173, 97, 0.16);
        }
        h1 {
            font-size: clamp(30px, 4.2vh, 44px);
            font-weight: 800;
            color: #FFFFFF;
            line-height: 1.25;
        }
        .sub {
            color: #A7C4BC;
            font-size: clamp(14px, 1.7vh, 16.5px);
            line-height: 1.5;
            max-width: 620px;
        }
        .timer-container {
            position: relative;
            width: clamp(172px, 22vh, 228px);
            height: clamp(172px, 22vh, 228px);
            display: flex;
            justify-content: center;
            align-items: center;
            margin: 4px 0;
        }
        .timer-svg {
            position: absolute;
            inset: 0;
            width: 100%;
            height: 100%;
            transform: rotate(-90deg);
            filter: drop-shadow(0 0 16px rgba(214, 173, 97, 0.24));
        }
        .circle-bg { fill: rgba(4, 17, 14, 0.45); stroke: rgba(255, 255, 255, 0.09); stroke-width: 10; }
        .circle-progress {
            fill: none;
            stroke: #D6AD61;
            stroke-width: 10;
            stroke-linecap: round;
            stroke-dasharray: 678.58;
            stroke-dashoffset: 0;
            transition: stroke-dashoffset 1s linear;
        }
        .timer-inner { z-index: 2; display: flex; flex-direction: column; align-items: center; gap: 3px; }
        .timer-text {
            font-size: clamp(36px, 4.6vh, 48px);
            font-weight: 800;
            color: #FFFFFF;
            letter-spacing: 2px;
            font-variant-numeric: tabular-nums;
            direction: ltr;
        }
        .timer-caption { font-size: 12px; color: #D6AD61; font-weight: 700; }
        .verse-box {
            background: linear-gradient(180deg, rgba(6, 25, 20, 0.74) 0%, rgba(3, 14, 11, 0.84) 100%);
            border: 1px solid rgba(214, 173, 97, 0.34);
            border-radius: 18px;
            padding: clamp(14px, 2vh, 20px) clamp(22px, 3.2vw, 36px);
            width: 100%;
            max-width: 680px;
            text-align: center;
            font-size: clamp(18px, 2.3vh, 23px);
            color: #F5E6B8;
            font-family: 'Geeza Pro', 'Baghdad', 'Damascus', serif;
            line-height: 1.8;
            min-height: 72px;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: opacity 0.45s ease-in-out;
            box-shadow: 0 12px 30px rgba(0, 0, 0, 0.28);
        }
        .exit-btn {
            background: linear-gradient(135deg, #B91C1C 0%, #DC2626 100%);
            color: #FFFFFF;
            border: 1px solid rgba(255, 255, 255, 0.25);
            padding: 11px 30px;
            border-radius: 13px;
            font-family: inherit;
            font-size: 14.5px;
            font-weight: 700;
            cursor: pointer;
            box-shadow: 0 6px 20px rgba(185, 28, 28, 0.44);
        }
        .exit-btn:hover { filter: brightness(1.08); }
        .signature { color: #84ACA0; font-size: 12.5px; font-weight: 600; }
    </style>
</head>
<body>
    <div class="topbar">
        <div class="brand-pill">__MOSQUE_SVG__<span>تَوْبَة لنظام الماك • حارس الصلاة</span></div>
        <button id="muteBtn" class="mute-btn" onclick="muteAthan()">__MUTE_SVG__<span id="muteLabel">كتم صوت الأذان</span></button>
    </div>

    <div class="center-stack">
        <div class="badge">__MOSQUE_SVG__<span>__BADGE_TEXT__</span></div>
        <h1>حان الآن وقت __PRAYER_NAME__</h1>
        <div class="sub">__SUB_TEXT__</div>

        <div class="timer-container">
            <svg class="timer-svg" viewBox="0 0 240 240">
                <circle class="circle-bg" cx="120" cy="120" r="108" />
                <circle id="progressRing" class="circle-progress" cx="120" cy="120" r="108" />
            </svg>
            <div class="timer-inner">
                <div id="timerDisplay" class="timer-text">15:00</div>
                <div class="timer-caption">الوقت المتبقي</div>
            </div>
        </div>

        <div id="verseDisplay" class="verse-box">
            ﴿ رِجَالٌ لَّا تُلْهِيهِمْ تِجَارَةٌ وَلَا بَيْعٌ عَن ذِكْرِ اللَّهِ وَإِقَامِ الصَّلَاةِ ﴾
        </div>

        __TEST_BTN__
        <div class="signature">نسخة نظام الماك الأصلية • تطوير: سعيد علي</div>
    </div>

    <script>
        const verses = [
            "﴿ رِجَالٌ لَّا تُلْهِيهِمْ تِجَارَةٌ وَلَا بَيْعٌ عَن ذِكْرِ اللَّهِ وَإِقَامِ الصَّلَاةِ ﴾",
            "﴿ إِنَّ الصَّلَاةَ كَانَتْ عَلَى الْمُؤْمِنِينَ كِتَابًا مَّوْقُوتًا ﴾",
            "﴿ حَافِظُوا عَلَى الصَّلَوَاتِ وَالصَّلَاةِ الْوُسْطَىٰ وَقُومُوا لِلَّهِ قَانِتِينَ ﴾",
            "﴿ وَأَقِمِ الصَّلَاةَ إِنَّ الصَّلَاةَ تَنْهَىٰ عَنِ الْفَحْشَاءِ وَالْمُنْكَرِ ﴾",
            "﴿ وَاسْتَعِينُوا بِالصَّبْرِ وَالصَّلَاةِ وَإِنَّهَا لَكَبِيرَةٌ إِلَّا عَلَى الْخَاشِعِينَ ﴾"
        ];
        let verseIndex = 0;
        const totalSeconds = __DURATION_SEC__;
        let remainingSeconds = totalSeconds;
        const circumference = 2 * Math.PI * 108;
        const timerDisplay = document.getElementById('timerDisplay');
        const verseDisplay = document.getElementById('verseDisplay');
        const progressRing = document.getElementById('progressRing');
        progressRing.style.strokeDasharray = circumference;

        function postNativeMessage(payload) {
            try {
                if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.tawbah) {
                    window.webkit.messageHandlers.tawbah.postMessage(payload);
                    return true;
                }
            } catch (e) {}
            return false;
        }

        function muteAthan() {
            postNativeMessage({ action: 'mute' });
            fetch('http://127.0.0.1:__PORT__/api/athan', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-Tawbah-Token': '__TOKEN__' },
                body: JSON.stringify({ action: 'stop' })
            }).catch(() => {});
            const btn = document.getElementById('muteBtn');
            const lbl = document.getElementById('muteLabel');
            if (btn) btn.classList.add('muted');
            if (lbl) lbl.innerText = 'تم كتم صوت الأذان';
        }

        function finishLock() {
            postNativeMessage({ action: 'finish' });
            fetch('http://127.0.0.1:__PORT__/api/stopPrayerLock', {
                method: 'POST',
                headers: { 'X-Tawbah-Token': '__TOKEN__' }
            }).finally(() => {
                try { window.close(); } catch (e) {}
            });
        }

        function updateUI() {
            const m = Math.floor(remainingSeconds / 60);
            const s = remainingSeconds % 60;
            timerDisplay.innerText = (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
            const progress = (totalSeconds - remainingSeconds) / Math.max(1, totalSeconds);
            progressRing.style.strokeDashoffset = circumference * progress;
            if (remainingSeconds % 45 === 0 && remainingSeconds > 0 && remainingSeconds < totalSeconds) {
                verseIndex = (verseIndex + 1) % verses.length;
                verseDisplay.style.opacity = 0;
                setTimeout(() => {
                    verseDisplay.innerText = verses[verseIndex];
                    verseDisplay.style.opacity = 1;
                }, 400);
            }
        }

        const timerInterval = setInterval(() => {
            remainingSeconds--;
            if (remainingSeconds <= 0) {
                clearInterval(timerInterval);
                finishLock();
            } else {
                updateUI();
            }
        }, 1000);

        window.addEventListener('contextmenu', e => { e.preventDefault(); return false; }, true);
        window.addEventListener('keydown', e => { e.preventDefault(); e.stopPropagation(); return false; }, true);
        updateUI();
    </script>
</body>
</html>"""
    return (
        template
        .replace("__MOSQUE_SVG__", mosque_svg)
        .replace("__MUTE_SVG__", mute_svg)
        .replace("__BADGE_TEXT__", badge_text)
        .replace("__PRAYER_NAME__", str(prayer_name))
        .replace("__SUB_TEXT__", sub_text)
        .replace("__TEST_BTN__", test_btn)
        .replace("__DURATION_SEC__", str(max(1, int(duration_seconds))))
        .replace("__PORT__", str(int(port)))
        .replace("__TOKEN__", str(token))
    )


def get_work_break_html(duration_seconds: int) -> str:
    dhikr = random.choice(WORK_DHIKR_LIST)
    template = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>استراحة البصر والذكر | تَوْبَة لنظام الماك</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        html, body {
            background: radial-gradient(circle at 50% 42%, #0E3A47 0%, #071A24 72%, #041118 100%);
            color: #FFFFFF;
            font-family: -apple-system, BlinkMacSystemFont, 'SF Arabic', 'Geeza Pro', sans-serif;
            height: 100vh; width: 100vw; overflow: hidden;
            display: flex; flex-direction: column; justify-content: center; align-items: center;
            padding: 36px; gap: 20px; text-align: center;
            user-select: none; -webkit-user-select: none;
        }
        .badge {
            background: rgba(96, 165, 250, 0.16); border: 1px solid rgba(96, 165, 250, 0.65);
            color: #BFDBFE; padding: 8px 24px; border-radius: 999px; font-size: 15px; font-weight: 700;
        }
        h1 { font-size: clamp(26px, 3.6vh, 36px); color: #F8FAFC; font-weight: 800; line-height: 1.35; }
        .dhikr {
            background: rgba(255,255,255,0.06); border: 1px solid rgba(96, 165, 250, 0.35);
            border-radius: 20px; padding: 24px 40px; max-width: 760px; width: 100%;
            font-size: clamp(21px, 2.8vh, 28px); font-weight: 700; color: #BAE6FD; line-height: 1.75;
        }
        .timer { font-size: 48px; font-weight: 800; color: #FFFFFF; font-variant-numeric: tabular-nums; direction: ltr; }
        .sub { font-size: 14px; color: #94A3B8; }
    </style>
</head>
<body>
    <div class="badge">استراحة قصيرة للعينين والقلب على الماك</div>
    <h1>قِفْ قَلِيلاً وَأَرِحْ بَصَرَكَ عَنْ شَاشَةِ المَاكِ مَعَ ذِكْرِ اللَّهِ</h1>
    <div class="dhikr">__DHIKR__</div>
    <div id="t" class="timer">01:00</div>
    <div class="sub">تُفتح جميع شاشات الماك تلقائياً فور انتهاء الثواني المعدودة</div>
    <script>
        let rem = __DURATION_SEC__;
        const el = document.getElementById('t');
        function render() {
            const m = Math.floor(rem / 60);
            const s = rem % 60;
            el.innerText = (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
        }
        render();
        setInterval(() => {
            rem--;
            if (rem <= 0) {
                try {
                    if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.tawbah) {
                        window.webkit.messageHandlers.tawbah.postMessage({ action: 'finish' });
                    }
                } catch (e) {}
                window.close();
            } else {
                render();
            }
        }, 1000);
    </script>
</body>
</html>"""
    return template.replace("__DHIKR__", dhikr).replace("__DURATION_SEC__", str(max(1, int(duration_seconds))))


def get_inquiry_html(prayer_name: str, port: int, token: str = "") -> str:
    template = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>متابعة أداء الصلاة | تطبيق تَوْبَة</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        html, body {
            background: linear-gradient(155deg, #071D17 0%, #0E3127 55%, #061713 100%);
            color: #FFFFFF;
            font-family: -apple-system, BlinkMacSystemFont, 'SF Arabic', 'Geeza Pro', sans-serif;
            height: 100vh; width: 100vw;
            display: flex; flex-direction: column; justify-content: space-between; align-items: center;
            padding: 22px 24px 18px; user-select: none; overflow: hidden;
            border: 2px solid rgba(214, 173, 97, 0.55); border-radius: 16px;
        }
        .header { text-align: center; display: flex; flex-direction: column; align-items: center; gap: 6px; }
        .emblem {
            width: 46px; height: 46px; border-radius: 50%;
            background: rgba(214, 173, 97, 0.14); border: 1px solid rgba(214, 173, 97, 0.50);
            display: flex; align-items: center; justify-content: center;
        }
        h2 { font-size: 20px; color: #F8FAFC; font-weight: 800; }
        .sub { font-size: 13px; color: #A6C3BB; line-height: 1.45; }
        .btn-group { display: flex; flex-direction: column; gap: 10px; width: 100%; }
        .btn {
            width: 100%; padding: 12px 16px; border-radius: 12px; font-family: inherit;
            font-size: 14px; font-weight: 700; cursor: pointer;
            display: flex; align-items: center; justify-content: center; gap: 8px;
        }
        .btn-yes {
            background: linear-gradient(135deg, #0D5C4D 0%, #15803D 100%);
            color: #FFFFFF; border: 1px solid rgba(214, 173, 97, 0.55);
        }
        .btn-no {
            background: rgba(255, 255, 255, 0.08);
            color: #CBD5E1; border: 1px solid rgba(255, 255, 255, 0.16);
        }
        .footer { text-align: center; font-size: 11px; color: #D6AD61; }
        #feedbackMsg {
            display: none; height: 100%; width: 100%;
            align-items: center; justify-content: center;
            font-size: 17px; font-weight: 800; color: #4ADE80; text-align: center;
        }
    </style>
</head>
<body>
    <div id="mainContent" style="width:100%;display:flex;flex-direction:column;align-items:center;height:100%;justify-content:space-between;">
        <div class="header">
            <div class="emblem">
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#EED7A1" stroke-width="2"><path d="M12 3c-2.5 2.4-4 4.7-4 7h8c0-2.3-1.5-4.6-4-7z"/><path d="M5 10h14v10H5z"/></svg>
            </div>
            <h2>هل أدّيت __PRAYER_NAME__؟</h2>
            <div class="sub">سجّل طاعتك الآن لتحديث سجل صلواتك على الماك</div>
        </div>
        <div class="btn-group">
            <button class="btn btn-yes" onclick="submitAnswer('prayedOnTime')">نعم، أدّيت الصلاة بحمد الله</button>
            <button class="btn btn-no" onclick="submitAnswer('missed')">لم أتمكن بعد — تسجيل كفائتة للقضاء</button>
        </div>
        <div class="footer">تُغلق النافذة تلقائياً بعد 30 دقيقة عند عدم التواجد</div>
    </div>
    <div id="feedbackMsg">تقبّل الله منا ومنكم صالح الأعمال</div>
    <script>
        function submitAnswer(ans) {
            document.getElementById('mainContent').style.display = 'none';
            document.getElementById('feedbackMsg').style.display = 'flex';
            try {
                if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.tawbah) {
                    window.webkit.messageHandlers.tawbah.postMessage({ action: 'answer', answer: ans, prayerName: '__PRAYER_NAME__' });
                }
            } catch (e) {}
            fetch('http://127.0.0.1:__PORT__/api/submitPrayerAnswer', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-Tawbah-Token': '__TOKEN__' },
                body: JSON.stringify({ answer: ans, prayerName: '__PRAYER_NAME__' })
            }).finally(() => { setTimeout(() => { window.close(); }, 800); });
        }
        setTimeout(() => { submitAnswer('unanswered'); }, 30 * 60 * 1000);
    </script>
</body>
</html>"""
    return (
        template
        .replace("__PRAYER_NAME__", str(prayer_name))
        .replace("__PORT__", str(int(port)))
        .replace("__TOKEN__", str(token))
    )


# =========================================================================
# Native AppKit + WKWebView Kiosk Shield & Floating Inquiry Runners
# =========================================================================

if HAS_APPKIT:
    try:
        _WK_MSG_PROTOCOLS = [objc.protocolNamed("WKScriptMessageHandler")]
    except Exception:
        _WK_MSG_PROTOCOLS = []

    class _TawbahKioskWindow(AppKit.NSWindow):
        def canBecomeKeyWindow(self):
            return True

        def canBecomeMainWindow(self):
            return True

        def performKeyEquivalent_(self, event):
            # Block Cmd+Q, Cmd+W, Cmd+H, Cmd+M, Cmd+R inside Kiosk Shield
            return True

    class _TawbahWKBridge(Foundation.NSObject, protocols=_WK_MSG_PROTOCOLS):
        @objc.python_method
        def configure(self, port, token, on_finish):
            self._port = port
            self._token = token
            self._on_finish = on_finish
            return self

        def userContentController_didReceiveScriptMessage_(self, controller, message):
            try:
                body = message.body()
                act = str(body.get("action", "")) if hasattr(body, "get") else ""
                if act == "mute":
                    def _mute_bg():
                        try:
                            subprocess.run(["pkill", "-9", "-f", "afplay.*adhan"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            req = urllib.request.Request(
                                f"http://127.0.0.1:{self._port}/api/athan",
                                data=b'{"action":"stop"}',
                                headers={"Content-Type": "application/json", "X-Tawbah-Token": self._token},
                                method="POST",
                            )
                            urllib.request.urlopen(req, timeout=2.0)
                        except Exception:
                            pass
                    threading.Thread(target=_mute_bg, daemon=True).start()
                elif act == "finish":
                    if self._on_finish:
                        self._on_finish()
                elif act == "answer":
                    ans = str(body.get("answer", "prayedOnTime"))
                    pname = str(body.get("prayerName", "صلاة الظهر"))
                    def _ans_bg():
                        try:
                            req = urllib.request.Request(
                                f"http://127.0.0.1:{self._port}/api/submitPrayerAnswer",
                                data=json.dumps({"answer": ans, "prayerName": pname}).encode("utf-8"),
                                headers={"Content-Type": "application/json", "X-Tawbah-Token": self._token},
                                method="POST",
                            )
                            urllib.request.urlopen(req, timeout=2.0)
                        except Exception:
                            pass
                        time.sleep(0.75)
                        if self._on_finish:
                            AppHelper.callAfter(self._on_finish)
                    threading.Thread(target=_ans_bg, daemon=True).start()
            except Exception as e:
                log_engine_event(f"WKBridge message error: {e}")

    class _TawbahKioskDelegate(Foundation.NSObject):
        @objc.python_method
        def configure(self, builder_fn, can_close_ref, strict_kiosk):
            self._builder_fn = builder_fn
            self._can_close = can_close_ref
            self._strict_kiosk = strict_kiosk
            self.windows = []
            return self

        @objc.python_method
        def apply_presentation_on_main_thread(self):
            app = AppKit.NSApplication.sharedApplication()
            app.activateIgnoringOtherApps_(True)
            try:
                if self._strict_kiosk:
                    opts = (
                        AppKit.NSApplicationPresentationHideDock
                        | AppKit.NSApplicationPresentationHideMenuBar
                        | AppKit.NSApplicationPresentationDisableProcessSwitching
                        | AppKit.NSApplicationPresentationDisableForceQuit
                        | AppKit.NSApplicationPresentationDisableSessionTermination
                        | AppKit.NSApplicationPresentationDisableHideApplication
                    )
                else:
                    opts = (
                        AppKit.NSApplicationPresentationHideDock
                        | AppKit.NSApplicationPresentationHideMenuBar
                    )
                app.setPresentationOptions_(opts)
            except Exception as e:
                log_engine_event(f"Strict presentation fallback: {e}")
                try:
                    app.setPresentationOptions_(
                        AppKit.NSApplicationPresentationHideDock | AppKit.NSApplicationPresentationHideMenuBar
                    )
                except Exception:
                    pass

        def applicationDidFinishLaunching_(self, notification):
            self._builder_fn(self)
            self.apply_presentation_on_main_thread()

        def applicationDidResignActive_(self, notification):
            if not self._can_close[0]:
                app = AppKit.NSApplication.sharedApplication()
                app.activateIgnoringOtherApps_(True)
                for w in self.windows:
                    try:
                        w.orderFrontRegardless()
                    except Exception:
                        pass

        def applicationDidChangeScreenParameters_(self, notification):
            if not self._can_close[0]:
                self._builder_fn(self)
                self.apply_presentation_on_main_thread()

        def applicationShouldTerminate_(self, sender):
            if self._can_close[0]:
                try:
                    AppKit.NSApplication.sharedApplication().setPresentationOptions_(
                        AppKit.NSApplicationPresentationDefault
                    )
                except Exception:
                    pass
                return AppKit.NSTerminateNow
            return AppKit.NSTerminateCancel


def _run_native_appkit_kiosk_screens(html_for_screen_fn, duration_seconds: int, strict_kiosk: bool, port: int, token: str, notify_stop_lock: bool):
    """Creates full-screen borderless NSScreenSaverWindowLevel WKWebView shields across ALL connected Mac displays."""
    can_close = [False]
    retained_refs = []

    def graceful_finish():
        if can_close[0]:
            return
        can_close[0] = True

        def _stop_remote():
            if notify_stop_lock and port:
                try:
                    subprocess.run(["pkill", "-9", "-f", "afplay.*adhan"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{port}/api/stopPrayerLock",
                        data=b"{}",
                        headers={"X-Tawbah-Token": token},
                        method="POST",
                    )
                    urllib.request.urlopen(req, timeout=2.0)
                except Exception:
                    pass

        threading.Thread(target=_stop_remote, daemon=True).start()

        def _quit_cocoa():
            try:
                app = AppKit.NSApplication.sharedApplication()
                app.setPresentationOptions_(AppKit.NSApplicationPresentationDefault)
                app.terminate_(None)
            except Exception:
                os._exit(0)

        AppHelper.callAfter(_quit_cocoa)

    def timer_unlock_worker():
        time.sleep(max(1, int(duration_seconds)))
        graceful_finish()

    threading.Thread(target=timer_unlock_worker, daemon=True).start()

    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyRegular)
    # Strip default Menu Bar shortcuts (Cmd+Q / Cmd+W / Cmd+H) completely
    app.setMainMenu_(AppKit.NSMenu.alloc().init())

    bg_color = AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(0.016, 0.067, 0.055, 1.0)
    behavior = (
        AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
        | AppKit.NSWindowCollectionBehaviorStationary
        | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
        | AppKit.NSWindowCollectionBehaviorIgnoresCycle
    )

    def build_windows_for_all_screens(delegate_obj):
        for old_w in delegate_obj.windows:
            try:
                old_w.orderOut_(None)
            except Exception:
                pass
        delegate_obj.windows = []

        screens = list(AppKit.NSScreen.screens())
        main_scr = AppKit.NSScreen.mainScreen()
        for idx, scr in enumerate(screens):
            is_sec = (main_scr is not None and scr != main_scr) if len(screens) > 1 else (idx > 0)
            frame = scr.frame()
            win = _TawbahKioskWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                frame,
                AppKit.NSWindowStyleMaskBorderless,
                AppKit.NSBackingStoreBuffered,
                False,
            )
            win.setTitle_("شاشة حظر الصلاة | تَوْبَة")
            win.setFrame_display_(frame, True)
            win.setLevel_(AppKit.NSScreenSaverWindowLevel)
            win.setCollectionBehavior_(behavior)
            win.setOpaque_(True)
            win.setHasShadow_(False)
            win.setMovable_(False)
            win.setBackgroundColor_(bg_color)
            win.setReleasedWhenClosed_(False)

            cfg = WebKit.WKWebViewConfiguration.alloc().init()
            ucc = WebKit.WKUserContentController.alloc().init()
            bridge = _TawbahWKBridge.alloc().init().configure(port, token, graceful_finish)
            ucc.addScriptMessageHandler_name_(bridge, "tawbah")
            cfg.setUserContentController_(ucc)

            local_bounds = Foundation.NSMakeRect(0, 0, frame.size.width, frame.size.height)
            wv = WebKit.WKWebView.alloc().initWithFrame_configuration_(local_bounds, cfg)
            wv.setAutoresizingMask_(AppKit.NSViewWidthSizable | AppKit.NSViewHeightSizable)
            try:
                wv.setValue_forKey_(False, "drawsBackground")
            except Exception:
                pass

            html_str = html_for_screen_fn(is_sec)
            base_url = Foundation.NSURL.URLWithString_(f"http://127.0.0.1:{port}/")
            wv.loadHTMLString_baseURL_(html_str, base_url)

            win.setContentView_(wv)
            if not is_sec:
                win.makeKeyAndOrderFront_(None)
            else:
                win.orderFrontRegardless()

            delegate_obj.windows.append(win)
            retained_refs.extend([win, wv, cfg, ucc, bridge])

    delegate = _TawbahKioskDelegate.alloc().init().configure(
        build_windows_for_all_screens, can_close, strict_kiosk
    )
    retained_refs.append(delegate)
    app.setDelegate_(delegate)
    app.run()


def run_lock_screen(prayer_name: str, duration_seconds: int, is_test: bool, port: int, token: str = ""):
    load_state()
    if HAS_APPKIT:
        _run_native_appkit_kiosk_screens(
            html_for_screen_fn=lambda is_sec: get_lock_screen_html(
                prayer_name, duration_seconds, is_test, port, token, is_secondary_screen=is_sec
            ),
            duration_seconds=duration_seconds,
            strict_kiosk=(not is_test),
            port=port,
            token=token,
            notify_stop_lock=True,
        )
        return

    time.sleep(duration_seconds)
    ATHAN_ENGINE.stop()


def run_work_break_screen(duration_seconds: int, port: int = PREFERRED_PORTS[0], token: str = ""):
    if HAS_APPKIT:
        _run_native_appkit_kiosk_screens(
            html_for_screen_fn=lambda _is_sec: get_work_break_html(duration_seconds),
            duration_seconds=duration_seconds,
            strict_kiosk=False,
            port=port,
            token=token,
            notify_stop_lock=False,
        )
        return
    time.sleep(duration_seconds)


def run_inquiry_window(prayer_name: str, port: int, token: str = ""):
    if not HAS_APPKIT:
        return
    can_close = [True]
    retained = []

    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)

    def close_now():
        try:
            app.terminate_(None)
        except Exception:
            os._exit(0)

    def build_inquiry(_del):
        scr = AppKit.NSScreen.mainScreen()
        vf = scr.visibleFrame() if scr else Foundation.NSMakeRect(0, 0, 1440, 900)
        w, h = 440.0, 316.0
        # Native macOS top-right popover placement just below the macOS Menu Bar
        x = vf.origin.x + vf.size.width - w - 20.0
        y = vf.origin.y + vf.size.height - h - 16.0
        rect = Foundation.NSMakeRect(x, y, w, h)

        win = _TawbahKioskWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            rect, AppKit.NSWindowStyleMaskBorderless, AppKit.NSBackingStoreBuffered, False
        )
        win.setTitle_("متابعة أداء الصلاة | تطبيق تَوْبَة")
        win.setLevel_(AppKit.NSFloatingWindowLevel)
        win.setOpaque_(False)
        win.setBackgroundColor_(AppKit.NSColor.clearColor())
        win.setHasShadow_(True)
        win.setCollectionBehavior_(AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces)

        cfg = WebKit.WKWebViewConfiguration.alloc().init()
        ucc = WebKit.WKUserContentController.alloc().init()
        bridge = _TawbahWKBridge.alloc().init().configure(port, token, close_now)
        ucc.addScriptMessageHandler_name_(bridge, "tawbah")
        cfg.setUserContentController_(ucc)

        wv = WebKit.WKWebView.alloc().initWithFrame_configuration_(Foundation.NSMakeRect(0, 0, w, h), cfg)
        wv.setWantsLayer_(True)
        if wv.layer():
            wv.layer().setCornerRadius_(16.0)
            wv.layer().setMasksToBounds_(True)
        try:
            wv.setValue_forKey_(False, "drawsBackground")
        except Exception:
            pass

        html = get_inquiry_html(prayer_name, port, token)
        wv.loadHTMLString_baseURL_(html, Foundation.NSURL.URLWithString_(f"http://127.0.0.1:{port}/"))
        win.setContentView_(wv)
        win.makeKeyAndOrderFront_(None)
        app.activateIgnoringOtherApps_(True)
        retained.extend([win, wv, cfg, ucc, bridge])

    class _InqDelegate(Foundation.NSObject):
        def applicationDidFinishLaunching_(self, notification):
            build_inquiry(self)

    del_obj = _InqDelegate.alloc().init()
    retained.append(del_obj)
    app.setDelegate_(del_obj)
    app.run()


def run_picker_subprocess(mode: str):
    """Uses native macOS osascript Finder dialogs tailored for .app bundles & JSON backups."""
    result = {}
    try:
        if mode == "--pick-exe":
            chosen = run_osascript(
                'POSIX path of (choose file of type {"com.apple.application-bundle"} with prompt "اختر تطبيق الماك المراد حجبه" default location "/Applications")',
                60.0,
            )
            if chosen:
                base = os.path.basename(chosen.rstrip("/")).replace(".app", "")
                if base and base.lower() not in SAFE_MACOS_APPS:
                    result["executables"] = [base]
        elif mode == "--pick-folder":
            folder = run_osascript('POSIX path of (choose folder with prompt "اختر مجلد تطبيقات الماك لفحصه" default location "/Applications")', 60.0)
            apps = []
            if folder and os.path.isdir(folder):
                for entry in os.listdir(folder):
                    if entry.lower().endswith(".app"):
                        name = entry[:-4].strip()
                        if name and name.lower() not in SAFE_MACOS_APPS and name not in apps:
                            apps.append(name)
            result["executables"] = apps[:30]
        elif mode == "--save-backup":
            default_name = sys.argv[2] if len(sys.argv) > 2 else "tawbah_macos_backup.json"
            src_tmp = sys.argv[3] if len(sys.argv) > 3 else ""
            dest = run_osascript(
                f'POSIX path of (choose file name with prompt "حفظ النسخة الاحتياطية على الماك" default name "{default_name}")',
                60.0,
            )
            if dest and src_tmp and os.path.exists(src_tmp):
                shutil.copyfile(src_tmp, dest)
                result["saved"] = True
        elif mode == "--open-backup":
            src = run_osascript(
                'POSIX path of (choose file with prompt "استعادة نسخة احتياطية لتطبيق تَوْبَة على الماك")',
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
            STATE["mode"] = 0
            STATE["adult_shield_manual"] = False
            STATE["focus_until_epoch"] = 0.0
            STATE["uninstall_in_progress"] = True
            STATE["clean_exit_allowed"] = True
            save_state()
        for p in (USER_PREF_SEAL, SYSTEM_SEAL, LAUNCH_AGENT_PLIST):
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
        subprocess.run(["launchctl", "unload", "-w", LAUNCH_AGENT_PLIST], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["killall", "-9", GUARD_BIN_NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        disable_clean_dns()
    except Exception:
        pass


def build_macos_uninstall_script(target_pid: int, app_bundle: str, delete_bundle: bool) -> str:
    safe_bundle = app_bundle.replace("'", "'\"'\"'")
    del_bundle = "1" if delete_bundle else "0"
    return f"""#!/bin/sh
TARGET_PID={int(target_pid)}
APP_BUNDLE='{safe_bundle}'
DEL_BUNDLE={del_bundle}

# Wait briefly for HTTP response delivery
i=0
while [ $i -lt 12 ]; do
  kill -0 "$TARGET_PID" 2>/dev/null || break
  sleep 0.2
  i=$((i + 1))
done

killall -9 "Save Guard" afplay 2>/dev/null || true
kill -9 "$TARGET_PID" 2>/dev/null || true
sleep 0.2

launchctl bootout "gui/$(id -u)/{LAUNCH_AGENT_LABEL}" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/{LAUNCH_AGENT_LABEL}.plist"
rm -f "$HOME/Library/Preferences/.com.saeedali.tawbah.seal"
rm -rf "$HOME/Library/Application Support/Tawbah"
rm -rf "$HOME/Library/Caches/com.saeedali.tawbah"

if [ "$DEL_BUNDLE" = "1" ] && [ -n "$APP_BUNDLE" ] && [ -e "$APP_BUNDLE" ]; then
  rm -rf "$APP_BUNDLE" 2>/dev/null || osascript -e 'tell application "Finder" to delete POSIX file "'"$APP_BUNDLE"'"' 2>/dev/null || true
fi

osascript -e 'display notification "تم إلغاء تثبيت تطبيق تَوْبَة وإزالة جميع ملفاته من نظام الماك بنجاح" with title "تَوْبَة لنظام الماك"' 2>/dev/null || true
rm -f "$0"
"""


def trigger_macos_inapp_uninstall() -> dict:
    """Safely defuses Covenant/DNS/hosts and spawns a detached macOS cleaner that removes Tawbah.app."""
    if is_prayer_lock_running() and not ACTIVE_LOCK_IS_TEST and time.monotonic() < ACTIVE_LOCK_END_MONOTONIC:
        return {"success": False, "error": "prayer_lock_active"}

    is_frozen = bool(getattr(sys, "frozen", False))
    app_bundle = ""
    if is_frozen:
        cand = os.path.abspath(os.path.join(os.path.dirname(sys.executable), "..", ".."))
        if cand.endswith(".app") and os.path.isdir(cand):
            app_bundle = cand

    delete_bundle = is_frozen and bool(app_bundle)
    hosts_has_block = False
    try:
        if os.path.exists(HOSTS_PATH):
            with open(HOSTS_PATH, "r", encoding="utf-8", errors="ignore") as hf:
                hosts_has_block = HOSTS_START_MARKER in hf.read()
    except Exception:
        pass

    dns_active = is_clean_dns_active()
    bundle_locked = bool(app_bundle and os.path.exists(app_bundle) and not os.access(app_bundle, os.W_OK))
    hosts_locked = hosts_has_block and os.path.exists(HOSTS_PATH) and not os.access(HOSTS_PATH, os.W_OK)
    sys_seal_locked = os.path.exists(SYSTEM_SEAL) and not os.access(SYSTEM_SEAL, os.W_OK)

    if (dns_active or hosts_locked or sys_seal_locked or bundle_locked) and not is_admin():
        priv_cmds = []
        if dns_active:
            for svc in _list_macos_network_services():
                safe_svc = svc.replace('"', '\\"')
                priv_cmds.append(f'networksetup -setdnsservers "{safe_svc}" Empty')
        if hosts_locked:
            priv_cmds.append(
                f"sed -i '' '/{HOSTS_START_MARKER}/,/{HOSTS_END_MARKER}/d' /etc/hosts"
            )
        if os.path.exists(SYSTEM_SEAL):
            priv_cmds.append('rm -rf "/Library/Application Support/Tawbah"')
        if bundle_locked:
            priv_cmds.append(f'rm -rf "{app_bundle}"')
        priv_cmds.append("dscacheutil -flushcache")
        priv_cmds.append("killall -HUP mDNSResponder || true")
        if not run_privileged_shell(" && ".join(priv_cmds)):
            return {"success": False, "error": "auth_cancelled"}

    with STATE_LOCK:
        STATE["mode"] = 0
        STATE["adult_shield_manual"] = False
        STATE["focus_until_epoch"] = 0.0
        STATE["uninstall_in_progress"] = True
        STATE["clean_exit_allowed"] = True
        save_state()

    for p in (USER_PREF_SEAL, SYSTEM_SEAL, LAUNCH_AGENT_PLIST):
        try:
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass
    subprocess.run(["launchctl", "unload", "-w", LAUNCH_AGENT_PLIST], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sync_hosts_rules(force=True, interactive_prompt=False)

    sh_path = f"/tmp/_tawbah_mac_uninstall_{os.getpid()}.sh"
    with open(sh_path, "w", encoding="utf-8") as sf:
        sf.write(build_macos_uninstall_script(os.getpid(), app_bundle, delete_bundle))
    os.chmod(sh_path, 0o755)
    subprocess.Popen(
        ["/bin/sh", sh_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )

    def _shutdown_after_http():
        time.sleep(0.55)
        ATHAN_ENGINE.stop()
        subprocess.run(["killall", "-9", GUARD_BIN_NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os._exit(0)

    threading.Thread(target=_shutdown_after_http, daemon=True).start()
    return {"success": True, "uninstalling": True}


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
        origin = self.headers.get("Origin", "")
        allowed = origin if origin in (f"http://127.0.0.1:{SERVER_PORT}", "null") else f"http://127.0.0.1:{SERVER_PORT}"
        self.send_header("Access-Control-Allow-Origin", allowed)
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
        global CURRENT_INQUIRY_PROCESS, CURRENT_WORKBREAK_PROCESS, NEXT_WORK_BREAK_TS, SCANNED_APPS_CACHE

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
            stop_system_media_playback()
            ATHAN_ENGINE.play(STATE.get("selected_athan", "adhan_makkah"), gentle_fade=False)
            spawn_lock_subprocess_with_athan_watcher(prayer_name, duration_seconds, is_test=is_test)
            sync_hosts_rules(force=True, interactive_prompt=False)
            schedule_menubar_title_refresh()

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
            sync_hosts_rules(force=True, interactive_prompt=False)
            schedule_menubar_title_refresh()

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
            schedule_menubar_title_refresh()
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
            schedule_menubar_title_refresh()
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
            schedule_menubar_title_refresh()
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
            resp["contacts"] = []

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
            schedule_menubar_title_refresh()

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
                        "night_guard_enabled", "night_guard_start_min", "night_guard_end_min",
                        "night_guard_until_fajr", "shorts_block_enabled", "shorts_block_permanent",
                        "work_break_enabled", "work_minutes", "break_minutes", "hide_dock_when_closed",
                    ):
                        if k in incoming:
                            STATE[k] = incoming[k]
                    if incoming.get("shorts_permanent") is True or was_perm:
                        STATE["shorts_block_permanent"] = True
                        STATE["shorts_block_enabled"] = True
                    save_state()
                sync_hosts_rules(force=True, interactive_prompt=False)

        elif p == "/api/saveToICloudDrive":
            content = str(data.get("content", "{}"))
            fname = os.path.basename(str(data.get("fileName", "tawbah_macos_backup.json")))
            target_root = os.path.join(ICLOUD_DRIVE_ROOT, "Tawbah") if os.path.isdir(ICLOUD_DRIVE_ROOT) else os.path.join(HOME_DIR, "Documents", "Tawbah")
            try:
                os.makedirs(target_root, exist_ok=True)
                full_path = os.path.join(target_root, fname)
                with open(full_path, "w", encoding="utf-8") as bf:
                    bf.write(content)
                resp["success"] = True
                resp["path"] = "iCloud Drive/Tawbah" if os.path.isdir(ICLOUD_DRIVE_ROOT) else "Documents/Tawbah"
            except Exception as e:
                resp["success"] = False
                resp["error"] = str(e)

        elif p == "/api/exportBackupFile":
            content = str(data.get("content", "{}"))
            fname = str(data.get("fileName", "tawbah_macos_backup.json"))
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
                    cmd = get_launcher_cmd() + ["--workbreak", "15", str(SERVER_PORT), API_SECRET_TOKEN]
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

        elif p == "/api/macosConfig":
            with STATE_LOCK:
                if "hideDockWhenClosed" in data:
                    STATE["hide_dock_when_closed"] = bool(data["hideDockWhenClosed"])
                if "menuBarCountdownEnabled" in data:
                    STATE["menu_bar_countdown_enabled"] = bool(data["menuBarCountdownEnabled"])
                save_state()
            schedule_menubar_title_refresh()
            resp["hideDockWhenClosed"] = bool(STATE.get("hide_dock_when_closed", False))

        elif p == "/api/macosAutomation":
            granted = check_macos_automation_permission(interactive=True)
            resp["granted"] = granted

        elif p == "/api/macosUpdate":
            act = str(data.get("action", "check"))
            if act == "install":
                threading.Thread(
                    target=run_macos_self_update_worker,
                    args=(data.get("dmgUrl"),),
                    daemon=True,
                ).start()
                resp.update(MAC_UPDATE_STATE)
            else:
                resp.update(check_macos_remote_update(notify_user=False))

        elif p == "/api/uninstallApp":
            resp = trigger_macos_inapp_uninstall()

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
                    f'window.__TAWBAH_TOKEN__ = "{API_SECRET_TOKEN}"; window.__TAWBAH_PLATFORM__ = "macos";',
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
        elif p == "/api/detectLocation":
            resp = detect_macos_location()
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
            resp = {"contacts": []}
        elif p == "/api/recoveryStats":
            resp = build_recovery_payload()
        elif p == "/api/guardsConfig":
            resp = build_guards_payload()
        elif p == "/api/saveToICloudDrive":
            candidates = [
                os.path.join(ICLOUD_DRIVE_ROOT, "Tawbah", "tawbah_macos_backup.json"),
                os.path.join(HOME_DIR, "Documents", "Tawbah", "tawbah_macos_backup.json"),
            ]
            found_file = next((c for c in candidates if os.path.exists(c)), None)
            if found_file:
                with open(found_file, "r", encoding="utf-8") as bf:
                    resp = {"success": True, "content": bf.read()}
            else:
                resp = {"success": False}
        elif p == "/api/macosUpdate":
            resp = dict(MAC_UPDATE_STATE)
        elif p == "/api/nativeBackup":
            resp = {
                k: STATE.get(k)
                for k in (
                    "blocked_packages", "blocked_domains", "blocked_keywords", "custom_permanent",
                    "night_guard_enabled", "night_guard_start_min", "night_guard_end_min",
                    "night_guard_until_fajr", "shorts_block_enabled", "shorts_block_permanent",
                    "work_break_enabled", "work_minutes", "break_minutes", "hide_dock_when_closed",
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
                "macBuildNumber": MACOS_BUILD_NUMBER,
                "engineBuild": ENGINE_BUILD_ID,
                "isAdmin": is_admin(),
                "saveGuardRunning": is_save_guard_running(),
                "autoStartScheduled": is_autostart_task_scheduled(),
                "workBreakEnabled": bool(STATE.get("work_break_enabled", False)),
                "workMinutes": int(STATE.get("work_minutes", 45)),
                "breakMinutes": int(STATE.get("break_minutes", 1)),
                "athanPlaying": ATHAN_ENGINE.is_playing,
                "selectedAthan": STATE.get("selected_athan", "adhan_makkah"),
                "hideDockWhenClosed": bool(STATE.get("hide_dock_when_closed", False)),
                "automationGranted": bool(STATE.get("automation_granted_cached", False)),
            }

        self._send_json(resp)

    def log_message(self, format, *args):
        pass


# =========================================================================
# Native macOS Menu Bar Status Item, Wake Observer & Cocoa Lifecycle
# =========================================================================

MAIN_WINDOW_HIDDEN = False
_QUIT_REQUESTED = False
_BOOT_READY_MONOTONIC = 0.0
_COCOA_RETAINED_OBJECTS = []
_MACOS_STATUS_ITEM = None
_MACOS_NEXT_PRAYER_MENU_ITEM = None
_MACOS_MUTE_MENU_ITEM = None
_MACOS_QUIT_MENU_ITEM = None


def _update_menubar_on_main_thread():
    if not HAS_APPKIT or _MACOS_STATUS_ITEM is None:
        return
    try:
        s_name, cd_str, full_line = compute_next_prayer_summary()
        btn = _MACOS_STATUS_ITEM.button()
        if btn is not None:
            if ATHAN_ENGINE.is_playing:
                btn.setTitle_("🔊 يؤذن الآن")
            elif STATE.get("menu_bar_countdown_enabled", True):
                btn.setTitle_(f"🕌 {s_name} {cd_str}")
            else:
                btn.setTitle_("🕌 تَوْبَة")
        if _MACOS_NEXT_PRAYER_MENU_ITEM is not None:
            _MACOS_NEXT_PRAYER_MENU_ITEM.setTitle_(full_line)
        if _MACOS_MUTE_MENU_ITEM is not None:
            _MACOS_MUTE_MENU_ITEM.setTitle_(
                "🔇 كتم صوت الأذان الآن" if ATHAN_ENGINE.is_playing else "🔕 صوت الأذان متوقف حالياً"
            )
        if _MACOS_QUIT_MENU_ITEM is not None:
            locked = (int(STATE.get("mode", 0)) in (1, 2)) or is_focus_active_now()
            _MACOS_QUIT_MENU_ITEM.setTitle_(
                "🔒 العهد نشط — الحراسة مستمرة" if locked else "إنهاء برنامج تَوْبَة"
            )
            _MACOS_QUIT_MENU_ITEM.setEnabled_(not locked)
    except Exception as e:
        log_engine_event(f"_update_menubar_on_main_thread error: {e}")


def schedule_menubar_title_refresh():
    if not HAS_APPKIT or _MACOS_STATUS_ITEM is None:
        return
    try:
        AppHelper.callAfter(_update_menubar_on_main_thread)
    except Exception:
        pass


def _do_bring_window_front_on_main_thread():
    global MAIN_WINDOW_HIDDEN
    MAIN_WINDOW_HIDDEN = False
    try:
        if HAS_APPKIT:
            ns_app = AppKit.NSApplication.sharedApplication()
            ns_app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyRegular)
            ns_app.unhide_(None)
            ns_app.activateIgnoringOtherApps_(True)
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
    except Exception as e:
        log_engine_event(f"_do_bring_window_front_on_main_thread error: {e}")


def bring_main_window_to_front():
    if not HAS_WEBVIEW or ACTIVE_WINDOW is None:
        url = f"http://127.0.0.1:{SERVER_PORT}/index.html"
        subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return
    try:
        AppHelper.callAfter(_do_bring_window_front_on_main_thread)
    except Exception:
        _do_bring_window_front_on_main_thread()


def _attach_cocoa_hooks_on_main_thread():
    global _MACOS_STATUS_ITEM, _MACOS_NEXT_PRAYER_MENU_ITEM, _MACOS_MUTE_MENU_ITEM, _MACOS_QUIT_MENU_ITEM
    if not HAS_APPKIT:
        return
    try:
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

        class _TawbahMenuAndSystemObserver(Foundation.NSObject):
            def onAppActivated_(self, notification):
                if time.monotonic() >= _BOOT_READY_MONOTONIC and MAIN_WINDOW_HIDDEN:
                    if not STATE.get("hide_dock_when_closed", False):
                        _do_bring_window_front_on_main_thread()

            def onSystemDidWake_(self, notification):
                recompute_astronomical_schedule()
                schedule_menubar_title_refresh()

            def onMenuOpenApp_(self, sender):
                _do_bring_window_front_on_main_thread()

            def onMenuMuteAthan_(self, sender):
                ATHAN_ENGINE.stop()
                _update_menubar_on_main_thread()

            def onMenuStartKhalwa_(self, sender):
                with STATE_LOCK:
                    STATE["focus_until_epoch"] = max(float(STATE.get("focus_until_epoch", 0)), time.time() + 30 * 60)
                    save_state()
                ensure_save_guard_running()
                sync_hosts_rules(force=True, interactive_prompt=False)
                show_desktop_toast("🕯️ بدأت جلسة خلوة وتركيز لمدة ٣٠ دقيقة على الماك")
                _update_menubar_on_main_thread()

            def onMenuPreviewLock_(self, sender):
                s_name, _, _ = compute_next_prayer_summary()
                ATHAN_ENGINE.play(STATE.get("selected_athan", "adhan_makkah"), gentle_fade=False)
                spawn_lock_subprocess_with_athan_watcher(f"صلاة {s_name}", 45, is_test=True)
                _update_menubar_on_main_thread()

            def onMenuCheckUpdate_(self, sender):
                def _bg():
                    st = check_macos_remote_update(notify_user=False)
                    if st.get("hasUpdate"):
                        show_desktop_toast(f"يتوفر تحديث جديد ({st.get('latestVersion')}) — افتح قسم الحماية للتثبيت")
                        bring_main_window_to_front()
                    else:
                        show_desktop_toast(f"أنت تستخدم أحدث نسخة رسمية لنظام الماك ({APP_VERSION})")
                threading.Thread(target=_bg, daemon=True).start()

            def onMenuQuitApp_(self, sender):
                global _QUIT_REQUESTED
                if int(STATE.get("mode", 0)) in (1, 2) or is_focus_active_now():
                    return
                _QUIT_REQUESTED = True
                with STATE_LOCK:
                    STATE["clean_exit_allowed"] = True
                    save_state()
                ATHAN_ENGINE.stop()
                os._exit(0)

        obs = _TawbahMenuAndSystemObserver.alloc().init()
        _COCOA_RETAINED_OBJECTS.append(obs)

        Foundation.NSNotificationCenter.defaultCenter().addObserver_selector_name_object_(
            obs, b"onAppActivated:", AppKit.NSApplicationDidBecomeActiveNotification, None
        )
        ws_nc = AppKit.NSWorkspace.sharedWorkspace().notificationCenter()
        ws_nc.addObserver_selector_name_object_(
            obs, b"onSystemDidWake:", AppKit.NSWorkspaceDidWakeNotification, None
        )

        # Build Native macOS Menu Bar Status Item (NSStatusBar)
        status_bar = AppKit.NSStatusBar.systemStatusBar()
        _MACOS_STATUS_ITEM = status_bar.statusItemWithLength_(AppKit.NSVariableStatusItemLength)
        menu = AppKit.NSMenu.alloc().initWithTitle_("تَوْبَة")
        menu.setAutoenablesItems_(False)

        _MACOS_NEXT_PRAYER_MENU_ITEM = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "الصلاة القادمة...", None, ""
        )
        _MACOS_NEXT_PRAYER_MENU_ITEM.setEnabled_(False)
        menu.addItem_(_MACOS_NEXT_PRAYER_MENU_ITEM)
        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        open_item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "فتح نافذة برنامج تَوْبَة", b"onMenuOpenApp:", ""
        )
        open_item.setTarget_(obs)
        open_item.setEnabled_(True)
        menu.addItem_(open_item)

        _MACOS_MUTE_MENU_ITEM = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "🔕 صوت الأذان متوقف حالياً", b"onMenuMuteAthan:", ""
        )
        _MACOS_MUTE_MENU_ITEM.setTarget_(obs)
        _MACOS_MUTE_MENU_ITEM.setEnabled_(True)
        menu.addItem_(_MACOS_MUTE_MENU_ITEM)

        khalwa_item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "🕯️ بدء خلوة تركيز (٣٠ دقيقة)", b"onMenuStartKhalwa:", ""
        )
        khalwa_item.setTarget_(obs)
        khalwa_item.setEnabled_(True)
        menu.addItem_(khalwa_item)

        prev_item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "🔒 معاينة شاشة الحظر على الماك", b"onMenuPreviewLock:", ""
        )
        prev_item.setTarget_(obs)
        prev_item.setEnabled_(True)
        menu.addItem_(prev_item)

        upd_item = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "🔄 فحص تحديثات نسخة الماك", b"onMenuCheckUpdate:", ""
        )
        upd_item.setTarget_(obs)
        upd_item.setEnabled_(True)
        menu.addItem_(upd_item)

        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        _MACOS_QUIT_MENU_ITEM = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            "إنهاء برنامج تَوْبَة", b"onMenuQuitApp:", ""
        )
        _MACOS_QUIT_MENU_ITEM.setTarget_(obs)
        menu.addItem_(_MACOS_QUIT_MENU_ITEM)

        _MACOS_STATUS_ITEM.setMenu_(menu)
        _COCOA_RETAINED_OBJECTS.extend([_MACOS_STATUS_ITEM, menu, open_item, khalwa_item, prev_item, upd_item])
        _update_menubar_on_main_thread()

        # Probe cached Automation status non-interactively in background
        threading.Thread(target=check_macos_automation_permission, args=(False,), daemon=True).start()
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
            title="تَوْبَة لنظام الماك | رفيق الصلاة والاستقامة",
            url=url,
            width=1180,
            height=820,
            min_size=(480, 640),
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
                if HAS_APPKIT and STATE.get("hide_dock_when_closed", False):
                    def _hide_dock():
                        try:
                            AppKit.NSApplication.sharedApplication().setActivationPolicy_(
                                AppKit.NSApplicationActivationPolicyAccessory
                            )
                        except Exception:
                            pass
                    AppHelper.callAfter(_hide_dock)
                return False
            except Exception as e:
                log_engine_event(f"on_closing hide error: {e}")
                return False

        def on_webview_started():
            try:
                AppHelper.callAfter(_attach_cocoa_hooks_on_main_thread)
                if not start_minimized:
                    AppHelper.callAfter(_do_bring_window_front_on_main_thread)
                elif STATE.get("hide_dock_when_closed", False):
                    AppHelper.callAfter(
                        lambda: AppKit.NSApplication.sharedApplication().setActivationPolicy_(
                            AppKit.NSApplicationActivationPolicyAccessory
                        )
                    )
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
    """Verifies all native PyObjC/Cocoa/WKWebView frameworks & HTML templates inside the frozen macOS bundle."""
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
    lock_html = get_lock_screen_html("صلاة العشاء", 60, True, 47831, "tok")
    assert "window.webkit.messageHandlers.tawbah" in lock_html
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
        safe_msg = msg.replace("\\", "\\\\").replace('"', '\\"')
        run_osascript(f'display notification "{safe_msg}" with title "تَوْبَة لنظام الماك"', 3.0)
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
        p_port = int(sys.argv[3]) if len(sys.argv) > 3 else PREFERRED_PORTS[0]
        tok = sys.argv[4] if len(sys.argv) > 4 else ""
        run_work_break_screen(dur, p_port, tok)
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
