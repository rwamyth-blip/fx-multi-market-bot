# mt5_credentials.py - MPN Version (Enhanced Auto-Connect)
# รองรับการเปิด MT5 Terminal อัตโนมัติ + Login แบบอัตโนมัติ
# รองรับหลายแหล่ง credentials: config, environment variables, manual

import MetaTrader5 as mt5
import json
import time
from pathlib import Path
import sys
import os
import subprocess
import platform

# ------------------------------------------------------------
# [FIX] กัน UnicodeEncodeError ตอนรันตรง ๆ บน console ที่ใช้ codepage
# เก่า (cp874/cp1252) — อีโมจิใน print (🔌 ✅ ❌ ⚠️ 🔑 🚀) เข้ารหัสไม่ได้
# ทำให้ `python mt5_credentials.py` พังทันทีบรรทัดแรก
# แก้: แทนอักขระที่พิมพ์ไม่ได้ด้วย '?' แทนการ crash (launcher ที่ตั้ง
# PYTHONIOENCODING=utf-8 ไว้แล้วไม่ได้รับผลกระทบ)
# ------------------------------------------------------------
for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(errors="replace")
        except Exception:
            pass

# ------------------------------------------------------------
# Configuration defaults
# ------------------------------------------------------------
DEFAULT_TIMEOUT = 60000  # ms per mt5.initialize() call
DEFAULT_CONFIG_FILE = "mt5_config.json"
RETRY_DELAY = 2  # seconds between retries
MAX_RETRIES = 3
# A cold MT5 start (incl. LiveUpdate / login dialog) can take 10-60 s.
# The old code waited only 3 s + 3 x 2 s, which almost always lost the race.
TERMINAL_START_TIMEOUT = 120  # seconds to wait for a freshly launched terminal
MT5_TERMINAL_PATHS = [
    r"C:\Program Files\MetaTrader 5 IC Markets Global\terminal64.exe",
    r"C:\Program Files\MetaTrader 5\terminal64.exe",
    r"C:\Program Files (x86)\MetaTrader 5\terminal.exe",
    r"C:\Program Files\MetaTrader 5\terminal.exe",
    r"C:\Program Files (x86)\MetaTrader 5\terminal64.exe",
]

# ------------------------------------------------------------
# Helper functions
# ------------------------------------------------------------
def _find_config_file():
    """Search for mt5_config.json in current directory and parent directories."""
    config_path = Path(__file__).parent / DEFAULT_CONFIG_FILE
    if config_path.exists():
        return config_path
    parent_config = Path(__file__).parent.parent / DEFAULT_CONFIG_FILE
    if parent_config.exists():
        return parent_config
    home_config = Path.home() / DEFAULT_CONFIG_FILE
    if home_config.exists():
        return home_config
    return None

def _load_config():
    """Load configuration from mt5_config.json if exists."""
    config_path = _find_config_file()
    if config_path is None:
        return None
    try:
        with open(config_path, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"⚠️ Error reading config file: {e}")
        return None

def _load_env_file():
    """อ่าน mt5.env (KEY=VALUE) ถ้ามี — ไม่ทับ env ที่ตั้งไว้แล้ว.
    ช่วยให้เอา password ออกจาก mt5_config.json ได้โดยไม่ต้อง setx"""
    path = Path(__file__).with_name("mt5.env")
    if not path.is_file():
        return
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    except OSError:
        pass

def _get_env_credentials():
    """Get MT5 credentials from environment variables (if set)."""
    _load_env_file()
    login = os.environ.get("MT5_LOGIN")
    password = os.environ.get("MT5_PASSWORD")
    server = os.environ.get("MT5_SERVER")
    if login and password and server:
        return {"login": int(login), "password": password, "server": server}
    return None

def _manual_login():
    """Prompt user for manual login credentials."""
    print("\n🔐 Manual Login Required")
    print("Please enter your MT5 account credentials:")
    try:
        login = input("Login (number): ").strip()
        if not login.isdigit():
            print("❌ Login must be a number.")
            return None
        password = input("Password: ").strip()
        if not password:
            print("❌ Password cannot be empty.")
            return None
        server = input("Server: ").strip()
        if not server:
            print("❌ Server cannot be empty.")
            return None
        return {"login": int(login), "password": password, "server": server}
    except KeyboardInterrupt:
        print("\n❌ Login cancelled by user.")
        return None
    except Exception as e:
        print(f"❌ Error reading input: {e}")
        return None

def _windows_install_candidates():
    """Glob Program Files for any 'MetaTrader 5*' install (multi-broker friendly)."""
    found = []
    roots = [
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
    ]
    for root in roots:
        if not root or not Path(root).is_dir():
            continue
        try:
            for d in Path(root).glob("MetaTrader 5*"):
                if not d.is_dir():
                    continue
                for exe in ("terminal64.exe", "terminal.exe"):
                    p = d / exe
                    if p.is_file():
                        found.append(str(p))
        except OSError:
            pass
    return found


def _find_terminal_path():
    """Find MT5 terminal executable path using multiple methods.

    Order matters: the explicit config path wins, because several MT5
    installations can coexist (e.g. IC Markets build 6230 + a stock
    build 6199) and attaching to the wrong one is indistinguishable from
    "MT5 not running".
    """
    candidates = []

    # 1. Config file path (explicit user choice - highest priority)
    config = _load_config()
    if config and config.get('path'):
        cfg_path = str(config.get('path')).strip().strip('"')
        if Path(cfg_path).exists():
            candidates.append(cfg_path)
        else:
            print(f"⚠️ Config path not found: {cfg_path}")

    # 2. Environment variable MT5_PATH
    env_path = os.environ.get("MT5_PATH")
    if env_path and Path(env_path).exists():
        candidates.append(str(env_path).strip().strip('"'))

    # 3. Known installation paths
    candidates.extend(p for p in MT5_TERMINAL_PATHS if Path(p).exists())

    # 4. Any 'MetaTrader 5*' install under Program Files
    candidates.extend(_windows_install_candidates())

    # 5. Registry (often absent when the terminal was installed per-user)
    if platform.system() == 'Windows':
        try:
            import winreg
            for hive, sub in (
                (winreg.HKEY_CURRENT_USER, r"Software\MetaQuotes\Terminal"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\MetaTrader 5"),
            ):
                try:
                    key = winreg.OpenKey(hive, sub)
                    reg_path = winreg.QueryValueEx(key, "Path")[0]
                    for exe in ("terminal64.exe", "terminal.exe"):
                        cand = Path(reg_path) / exe
                        if cand.exists():
                            candidates.append(str(cand))
                except OSError:
                    continue
        except Exception:
            pass

    # De-duplicate, preserving priority order
    seen, unique = set(), []
    for c in candidates:
        try:
            k = os.path.normcase(os.path.abspath(c))
        except Exception:
            continue
        if k not in seen:
            seen.add(k)
            unique.append(c)

    return unique[0] if unique else None

def _start_terminal(terminal_path):
    """Launch MT5 detached, so closing this console does not kill the terminal."""
    if not terminal_path or not Path(terminal_path).exists():
        print(f"❌ MT5 terminal not found at {terminal_path}")
        return False
    try:
        flags = 0
        if platform.system() == 'Windows':
            # DETACHED_PROCESS (0x8) | CREATE_NEW_PROCESS_GROUP (0x200)
            flags = 0x00000008 | 0x00000200
        subprocess.Popen(
            [terminal_path],
            cwd=str(Path(terminal_path).parent),
            shell=False,
            close_fds=True,
            creationflags=flags,
        )
        print(f"🚀 Launching MT5 terminal from: {terminal_path}")
        # NOTE: no fixed sleep here - connect() polls until the IPC pipe answers.
        return True
    except Exception as e:
        print(f"❌ Failed to start MT5 terminal: {e}")
        return False


def _resolve_credentials():
    """Credentials from mt5.env / environment first, then mt5_config.json."""
    env_creds = _get_env_credentials()
    if env_creds:
        print("🔑 Using credentials from environment variables / mt5.env.")
        return env_creds

    config = _load_config()
    if config and all(k in config for k in ('login', 'password', 'server')):
        print("🔑 Using credentials from mt5_config.json.")
        return {
            "login": int(config['login']),
            "password": config['password'],
            "server": config['server'],
        }
    if config:
        print("ℹ️ Config file found but missing login/password/server.")
    return None


def _try_initialize(terminal_path=None, timeout_ms=DEFAULT_TIMEOUT, announce=True,
                    credentials=None):
    """Call mt5.initialize() and surface the real error code instead of a guess.

    When the terminal is sitting on the login dialog it answers with
    error -6 ('Authorization failed'). Passing login/password/server to
    initialize() is the only way to authorize such a terminal from Python.
    """
    kwargs = {"timeout": timeout_ms}
    if credentials:
        kwargs.update(
            login=int(credentials["login"]),
            password=credentials["password"],
            server=credentials["server"],
        )
    try:
        if terminal_path:
            ok = mt5.initialize(terminal_path, **kwargs)
        else:
            ok = mt5.initialize(**kwargs)
    except TypeError:
        # Older MetaTrader5 builds have no login/password/server kwargs.
        # Attach plainly; an unauthorized terminal will report -6 again.
        try:
            ok = mt5.initialize(terminal_path, timeout=timeout_ms) if terminal_path \
                else mt5.initialize(timeout=timeout_ms)
        except Exception as e:
            print(f"❌ mt5.initialize() raised: {e}")
            return False
    except Exception as e:
        print(f"❌ mt5.initialize() raised: {e}")
        return False

    if ok and announce:
        ti = mt5.terminal_info()
        build = getattr(ti, "build", "?") if ti else "?"
        print(f"✅ MT5 initialized (build {build}, exe: {terminal_path or 'auto'}).")
    return bool(ok)

def connect(timeout_ms: int = DEFAULT_TIMEOUT, retries: int = MAX_RETRIES):
    """
    Connect to MetaTrader 5 with automatic terminal start and login.

    Steps:
    1. Attach to an already running terminal (explicit configured path first,
       because several MT5 installations can coexist).
    2. If that fails, launch the terminal and POLL until its IPC pipe answers
       (a cold start, or a start that triggers LiveUpdate, takes 10-120 s).
    3. Reuse the existing session, otherwise log in with credentials from
       mt5.env / environment variables / mt5_config.json.
    """
    print("🔌 Connecting to MT5...")

    # Credentials are resolved up-front: a terminal sitting on the login dialog
    # answers the IPC pipe with error -6 ('Authorization failed'), so the only
    # way in is to hand the credentials to mt5.initialize() itself.
    credentials = _resolve_credentials()
    terminal_path = _find_terminal_path()
    if terminal_path:
        print(f"🔍 Using terminal: {terminal_path}")
    else:
        print("⚠️ No terminal path found - falling back to auto-discovery.")

    def attach(creds=None, timeout=timeout_ms, announce=True):
        return _try_initialize(terminal_path, timeout, announce=announce, credentials=creds)

    # ----- Step 1: attach to an already running terminal -----
    ok = attach()
    err = mt5.last_error()

    if not ok and err and err[0] == -6:
        # Pipe is alive, terminal simply has no authorized session.
        if not credentials:
            print("❌ Terminal is running but not logged in (error -6).")
            print("   Log in inside the terminal window, or provide")
            print("   MT5_LOGIN / MT5_PASSWORD / MT5_SERVER (or mt5_config.json).")
            return False
        # Bounded attempts: never hammer the broker with repeated bad logins.
        for attempt in range(retries):
            print(f"🔑 Terminal not authorized - credential attempt {attempt+1}/{retries} ...")
            if attach(credentials):
                ok = True
                break
            print(f"   failed: {mt5.last_error()}")
            time.sleep(RETRY_DELAY)
        if not ok:
            print("❌ The terminal rejected these credentials.")
            print(f"   Account : {credentials.get('login')} @ {credentials.get('server')}")
            print("   This is the 'Invalid account' case: the demo account has expired")
            print("   or the password/server name is wrong.")
            print("   Fix: open a fresh demo in the terminal (File > Open an Account),")
            print("   then update mt5_config.json or mt5.env with the new values.")
            return False
    elif not ok:
        print(f"⚠️ Attach failed: {err}")

    # ----- Step 2: launch the terminal, then wait for its IPC pipe -----
    if not ok:
        if not terminal_path:
            print("❌ Could not find MT5 terminal path. Please install MetaTrader 5.")
            return False
        if not _start_terminal(terminal_path):
            return False

        print(f"⏳ Waiting up to {TERMINAL_START_TIMEOUT}s for the terminal IPC to answer...")
        deadline = time.time() + TERMINAL_START_TIMEOUT
        attempt = 0
        while time.time() < deadline:
            attempt += 1
            # Short per-call timeout so we can poll and report progress.
            if attach(None, timeout=5000, announce=False):
                ok = True
                ti = mt5.terminal_info()
                build = getattr(ti, "build", "?") if ti else "?"
                print(f"✅ MT5 initialized after {attempt} attempt(s) (build {build}).")
                break
            remaining = max(0, int(deadline - time.time()))
            print(f"   … terminal not ready yet (attempt {attempt}, {remaining}s left): {mt5.last_error()}")
            time.sleep(RETRY_DELAY)

        if not ok:
            print("❌ MT5 IPC never answered.")
            print("   Terminal is running but Python cannot reach it at all. Check:")
            print("   1) The terminal window is actually open, not stuck on an update.")
            print("   2) 'Tools > Options > Expert Advisors > Allow Algo Trading' is ON.")
            print("   3) Terminal and Python run at the same privilege level.")
            print("   4) The MetaTrader5 pip package matches the terminal build:")
            print("      python -m pip install -U MetaTrader5")
            return False

    # ----- Step 3: already logged in? -----
    account = mt5.account_info()
    if account is not None:
        print(f"✅ Already logged in. Balance: {account.balance:.2f}, Server: {account.server}")
        return True


    # ----- Step 4: login (pipe answered, terminal simply has no session) -----
    if credentials is None:
        if sys.stdin and sys.stdin.isatty():
            print("🔑 No credentials found. Manual login required.")
            credentials = _manual_login()
        else:
            print("❌ No credentials found and cannot prompt in non-interactive mode.")
            return False

    if credentials is None:
        return False

    for attempt in range(retries):
        if mt5.login(**credentials):
            account = mt5.account_info()
            if account is None:
                print("⚠️ Login returned success but account_info() is empty.")
                return True
            print(f"✅ Login successful. Balance: {account.balance:.2f}, Server: {account.server}")
            return True

        print(f"❌ Login attempt {attempt+1}/{retries} failed. Last error: {mt5.last_error()}")
        time.sleep(RETRY_DELAY)

    print("❌ All login attempts failed.")
    print(f"   Account: {credentials.get('login')} @ {credentials.get('server')}")
    print("   A demo account expires when unused - open a fresh demo in the terminal,")
    print("   then update login/password/server in mt5_config.json (or mt5.env).")
    return False

def get_account_info():
    """Return account info if connected, else None."""
    if mt5.terminal_info():
        return mt5.account_info()
    return None

def shutdown():
    """Shutdown MT5 connection."""
    mt5.shutdown()
    print("🔌 MT5 connection closed.")

def is_connected():
    """Check if MT5 is initialized and logged in."""
    return mt5.terminal_info() is not None and mt5.account_info() is not None

def _exe_build(exe_path):
    """Read the terminal64.exe file version (e.g. 5.0.0.6230 -> '6230')."""
    try:
        import ctypes
        from ctypes import wintypes
        info = ctypes.windll.version
        size = info.GetFileVersionInfoSizeW(str(exe_path), None)
        if not size:
            return None
        buf = ctypes.create_string_buffer(size)
        if not info.GetFileVersionInfoW(str(exe_path), 0, size, buf):
            return None
        r = ctypes.c_void_p()
        ln = wintypes.UINT()
        if not info.VerQueryValueW(buf, "\\", ctypes.byref(r), ctypes.byref(ln)):
            return None
        # VS_FIXEDFILEINFO: signature, strucver, fileverMS, fileverLS, ...
        fields = ctypes.cast(r, ctypes.POINTER(ctypes.c_uint32))
        ms, ls = fields[2], fields[3]
        return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
    except Exception:
        return None


def diagnose():
    """Print everything needed to debug an MT5 connection, then connect."""
    import struct
    print("=" * 62)
    print(" MT5 connection diagnostics")
    print("=" * 62)
    print(f" Python          : {sys.version.split()[0]} ({struct.calcsize('P') * 8}-bit)")
    print(f" Python exe      : {sys.executable}")
    print(f" MetaTrader5 pkg : {getattr(mt5, '__version__', '?')}")
    print(f" Package file    : {getattr(mt5, '__file__', '?')}")
    print(f" Platform        : {platform.platform()}")
    print("-" * 62)

    cfg = _load_config()
    if cfg:
        print(f" Config          : {cfg.get('login', '?')} @ {cfg.get('server', '?')}")
        print(f" Config terminal : {cfg.get('path', '(not set)')}")

    path = _find_terminal_path()
    print(f" Resolved exe    : {path or '(none found)'}")
    if path:
        build = _exe_build(path)
        print(f" Terminal build  : {build or '?'}")
        pkg = str(getattr(mt5, '__version__', '') or '')
        try:
            term_build = int(build.split('.')[-1])
            pkg_build = int(pkg.split('.')[-1])
        except (ValueError, AttributeError):
            term_build = pkg_build = None
        if term_build and pkg_build and term_build > pkg_build:
            print(f" ⚠️  MISMATCH: MetaTrader5 package build {pkg_build} is OLDER than "
                  f"terminal build {term_build}")
            print("     The terminal auto-updated; the Python module must match it.")
            print("     Fix: python -m pip install -U MetaTrader5")
    print("-" * 62)
    return connect()


if __name__ == "__main__":
    print("🔌 MT5 Connection Test (Auto-Connect)")
    if diagnose():
        acc = get_account_info()
        if acc:
            print(f"Balance: {acc.balance:.2f}, Equity: {acc.equity:.2f}, Server: {acc.server}")
        shutdown()
        print("✅ Connection test PASSED.")
    else:
        print("❌ Connection failed. See the hints above.")
        sys.exit(1)