# -*- coding: utf-8 -*-
"""
Tawbah macOS Companion Watchdog Service (Save Guard)
Verifies the signed Covenant Seal and keeps Tawbah.app active during Commitment Modes on macOS.
"""
try:
    import fcntl
except ImportError:
    fcntl = None
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time

TARGET_BINARY_NAME = "Tawbah"
HOME_DIR = os.path.expanduser("~")
DATA_DIR = os.path.join(HOME_DIR, "Library", "Application Support", "Tawbah")
USER_PREF_SEAL = os.path.join(HOME_DIR, "Library", "Preferences", ".com.saeedali.tawbah.seal")
SYSTEM_SEAL = "/Library/Application Support/Tawbah/covenant.seal"
CONFIG_FILE = os.path.join(DATA_DIR, "macos_config.json")
LOCK_FILE_PATH = os.path.join(DATA_DIR, "save_guard.lock")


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


def read_secondary_sealed_mode() -> int:
    best_mode = 0
    for seal_path in (USER_PREF_SEAL, SYSTEM_SEAL):
        try:
            if os.path.exists(seal_path):
                with open(seal_path, "r", encoding="utf-8") as f:
                    d = json.load(f)
                sig = compute_covenant_hmac(
                    d.get("mode", 0), d.get("shorts_perm", False), d.get("custom_perm", False),
                    d.get("focus_until", 0), d.get("clean_exit", False), d.get("uninst", False),
                )
                if hmac.compare_digest(sig, str(d.get("sig", ""))):
                    if d.get("uninst"):
                        return -1
                    best_mode = max(best_mode, int(d.get("mode", 0)))
        except Exception:
            pass
    return best_mode


def acquire_single_instance_lock():
    if sys.platform != "darwin" or fcntl is None:
        sys.exit(0)
    os.makedirs(DATA_DIR, exist_ok=True)
    fh = open(LOCK_FILE_PATH, "w", encoding="utf-8")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fh.write(str(os.getpid()))
        fh.flush()
        return fh
    except OSError:
        sys.exit(0)


def should_guard_stay_active() -> bool:
    anchor_mode = read_secondary_sealed_mode()
    if anchor_mode == -1:
        return False

    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            expected_sig = compute_covenant_hmac(
                cfg.get("mode", 0),
                cfg.get("shorts_block_permanent", False),
                cfg.get("custom_permanent", False),
                cfg.get("focus_until_epoch", 0),
                cfg.get("clean_exit_allowed", False),
                cfg.get("uninstall_in_progress", False),
            )
            valid_sig = hmac.compare_digest(expected_sig, str(cfg.get("covenant_hmac", "")))
            if valid_sig:
                if cfg.get("uninstall_in_progress"):
                    return False
                eff_mode = max(anchor_mode, int(cfg.get("mode", 0)))
                focus_until = float(cfg.get("focus_until_epoch", 0))
                if eff_mode == 0 and focus_until <= time.time() and cfg.get("clean_exit_allowed"):
                    return False
                return (eff_mode in (1, 2)) or (focus_until > time.time())
            else:
                return True
    except Exception:
        pass
    return anchor_mode in (1, 2)


def is_tawbah_running() -> bool:
    try:
        out = subprocess.check_output(["ps", "-ax", "-o", "command="], stderr=subprocess.DEVNULL).decode("utf-8", errors="ignore")
        for line in out.splitlines():
            s = line.strip()
            if ("/MacOS/Tawbah" in s or "tawbah_macos_launcher.py" in s) and "--" not in s.replace("--startup", ""):
                return True
    except Exception:
        pass
    return False


def launch_tawbah():
    if getattr(sys, "frozen", False):
        base_dir = os.path.dirname(sys.executable)
        target_bin = os.path.join(base_dir, TARGET_BINARY_NAME)
        if os.path.exists(target_bin):
            subprocess.Popen([target_bin, "--startup"], close_fds=True)
            return
    script_dir = os.path.dirname(os.path.abspath(__file__))
    launcher_py = os.path.join(script_dir, "tawbah_macos_launcher.py")
    if os.path.exists(launcher_py):
        subprocess.Popen([sys.executable, launcher_py, "--startup"], close_fds=True)


def main():
    _lock_fh = acquire_single_instance_lock()
    while True:
        if not should_guard_stay_active():
            sys.exit(0)
        if not is_tawbah_running():
            try:
                launch_tawbah()
            except Exception:
                pass
        time.sleep(3.5)


if __name__ == "__main__":
    main()
