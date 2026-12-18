# -*- coding: utf-8 -*-
"""
FX5 Control Server — Start/Stop/Status จาก Dashboard.html
รันร่วมกับ FX5 System Launcher.bat (ผูกชีวิตกับ launcher window)

Endpoints (all localhost-friendly, no auth — local machine only):
    GET  /                    -> control panel HTML (standalone, ใช้ได้แม้ Dashboard เก่า)
    GET  /status              -> JSON: services up/down + MT5 + ports
    POST /start               -> รัน FX5 System Launcher.bat (ทั้งระบบ)
    POST /stop                -> kill ทุกหน้าต่าง FX5 (ยกเว้น control server + http server)
    POST /restart             -> stop + start
    POST /start-component     -> body JSON {"name": "dashboard"|"ea"|"ai_hub"|"diagnostic"|"scanner"|"local_ai"}
    POST /stop-component      -> body JSON {"name": "dashboard"|"ea"|"ai_hub"|"diagnostic"|"scanner"|"local_ai"}

ทำงานโดยไม่พึ่ง third-party (stdlib เท่านั้น) — ใช้ python ตัวเดียวกับ launcher
Log: fx5_control_server.log (อยู่ข้างไฟล์นี้)
"""
import json
import os
import subprocess
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG_FILE = ROOT / "fx5_control_server.log"
BAT_FILE = ROOT / "FX5 System Launcher.bat"
STATE_FILE = ROOT / "bot_states" / "fx5_control_state.json"

# tasklist /V ช้ามาก (~30s) — ห้ามยิงใน request path เด็ดขาด
# → background thread scan ทุก 15s, /status ตอบจาก cache ทันที
_TITLE_CACHE = {"data": {}, "t": 0.0}
_TITLE_LOCK = threading.Lock()
_TITLE_REFRESH_SEC = 15.0


def _scan_window_titles_blocking() -> dict:
    """ยิง tasklist /V จริง (ใช้เฉพาะจาก background thread เท่านั้น)"""
    try:
        out = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH", "/V"],
            capture_output=True, text=True, timeout=60, errors="replace"
        ).stdout
    except Exception:
        return {}
    found = {}
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 9 and parts[8].startswith("FX5"):
            try:
                found[parts[8]] = int(parts[1])
            except ValueError:
                pass
    return found


def _title_refresher():
    """background thread: รีเฟรช title cache ตลอดเวลา"""
    while True:
        found = _scan_window_titles_blocking()
        if found:
            with _TITLE_LOCK:
                _TITLE_CACHE["data"] = found
                _TITLE_CACHE["t"] = time.time()
        time.sleep(_TITLE_REFRESH_SEC)


def _pids_by_window_title(title: str):
    """หา PID ของ process ที่เป็นเจ้าของหน้าต่างที่ title ขึ้นต้นด้วย title — จาก cache ทันที
    (cmd /k จะต่อท้าย title ด้วยคำสั่ง เช่น 'FX5 Dashboard Server - python dashboard_server_v5.py')
    ถ้า cache ว่างจริง ๆ (thread ยังไม่รอบแรก) → scan inline ครั้งเดียว"""
    with _TITLE_LOCK:
        cached = dict(_TITLE_CACHE["data"])
    if not cached:
        found = _scan_window_titles_blocking()
        if found:
            with _TITLE_LOCK:
                _TITLE_CACHE["data"] = found
                _TITLE_CACHE["t"] = time.time()
            cached = found
    pids = set()
    for wtitle, pid in cached.items():
        if wtitle.startswith(title):
            pids.add(pid)
    return pids

HOST = "127.0.0.1"
PORT = int(os.environ.get("FX5_CONTROL_PORT", "9010"))

# หน้าต่างชื่อ (title) ที่ launcher สร้าง + คำสั่งเริ่มของแต่ละตัว
# title ต้องตรงกับ `start "TITLE"` ใน .bat เป๊ะ (taskkill ใช้ WILDCARD eq FX5 xxx* ไม่ได้ในคอมโพเนนต์เดี่ยว)
COMPONENTS = {
    "dashboard":  {"title": "FX5 Dashboard Server",   "cmd": ["python", "-u", "dashboard_server_v5.py"]},
    "ea":         {"title": "FX5 EA - MultiMarket",   "cmd": ["python", "-u", "FX5_EA.PY"]},
    "ai_hub":     {"title": "FX5 AI Hub",             "cmd": ["python", "-u", "analyze\\AI_EA.py",
                                                              "--mode", "local", "--fx5", "--fx5-limit", "25", "--fx5-top", "10"]},
    "diagnostic": {"title": "FX5 Diagnostic Monitor", "cmd": ["python", "-u", "diagnostic_v5.py"]},
    "scanner":    {"title": "FX5 Scanner Test",       "cmd": ["python", "-u", "most_active_scanner.py"]},
    "local_ai":   {"title": "FX5 Local AI",           "cmd": ["python", "-u", "local_ai_server.py"]},
}

# พอร์ตที่ launcher เคย kill (ยกเว้นของเราเอง 9010 และ HTTP 9001 ตอน stop)
# พอร์ตหลักตาม launcher intent (v3.4): 9006/8782 — launcher จะ set env ทับอัตโนมัติ
# 9106/9182 = legacy local-install default (Dashboard.html มี fallback ให้แล้ว)
WS_DATA_PORT = int(os.environ.get("MPN_WS_DATA_PORT", "9006"))
WS_CMD_PORT = int(os.environ.get("MPN_WS_CMD_PORT", "8782"))
HTTP_PORT = int(os.environ.get("FX5_HTTP_PORT", "9001"))
CONTROL_PORT = PORT

MT5_PROC = "terminal64.exe"

_last_action = {"action": None, "at": None, "ok": None, "detail": None}


def _log(msg: str) -> None:
    try:
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {msg}\n")
    except Exception:
        pass


def _state_path_ok() -> bool:
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        return True
    except Exception:
        return False


# ------------------------------------------------------------
# process helpers
# ------------------------------------------------------------
def _scan_window_titles_old_removed():
    pass


def _pid_by_port(port: int):
    """หา PID เจ้าของพอร์ต (LISTEN) ผ่าน netstat (กัน Get-NetTCPConnection ใช้ไม่ได้ใน cmd)"""
    try:
        out = subprocess.run(
            ["netstat", "-ano", "-p", "TCP"],
            capture_output=True, text=True, timeout=15, errors="replace"
        ).stdout
    except Exception:
        return None
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[1].endswith(f":{port}") and parts[3] == "LISTENING":
            try:
                return int(parts[4])
        # noqa
            except ValueError:
                continue
    return None


def _proc_cmdline(pid: int) -> str:
    try:
        out = subprocess.run(
            ["wmic", "process", "where", f"ProcessId={pid}", "get", "CommandLine", "/format:list"],
            capture_output=True, text=True, timeout=15, errors="replace"
        ).stdout
    except Exception:
        return ""
    for line in out.splitlines():
        if line.startswith("CommandLine="):
            return line.split("=", 1)[1].strip()
    return ""


def _cmd_pid_for(title: str):
    """คืน (cmd_pid, python_child_pid) ของหน้าต่าง title — cmd /k จะมี child python"""
    cmd_pid = None
    for p in _pids_by_window_title(title):
        if _proc_name(p) == "cmd.exe" and cmd_pid is None:
            cmd_pid = p
    if cmd_pid is None:
        return None, None
    child = None
    try:
        out = subprocess.run(
            ["wmic", "process", "where", "Name='python.exe'", "get", "ProcessId,ParentProcessId", "/format:csv"],
            capture_output=True, text=True, timeout=15, errors="replace"
        ).stdout
    except Exception:
        return cmd_pid, None
    for line in out.splitlines():
        parts = [x.strip() for x in line.split(",")]
        if len(parts) >= 3 and parts[1] == str(cmd_pid):
            try:
                child = int(parts[-1])
            except ValueError:
                pass
    return cmd_pid, child


def _proc_name(pid: int) -> str:
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=15, errors="replace"
        ).stdout
    except Exception:
        return ""
    if "," in out:
        return out.split(",")[0].strip('"')
    return ""


def _kill_tree(pid: int) -> None:
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                   capture_output=True, timeout=15)


# ------------------------------------------------------------
# status
# ------------------------------------------------------------
def _up_by_title(title: str) -> bool:
    return len(_pids_by_window_title(title)) > 0


def get_status() -> dict:
    comps = {}
    for name, cfg in COMPONENTS.items():
        comps[name] = {
            "up": _up_by_title(cfg["title"]),
            "title": cfg["title"],
        }
    mt5_pid = None
    try:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {MT5_PROC}", "/FO", "CSV", "/NH"],
                             capture_output=True, text=True, timeout=20, errors="replace").stdout
        for line in out.splitlines():
            parts = [p.strip('"') for p in line.split('","')]
            if parts and parts[0] == MT5_PROC:
                mt5_pid = parts[1]
                break
    except Exception:
        pass

    ports = {}
    for label, port in (("http", HTTP_PORT), ("ws_data", WS_DATA_PORT), ("ws_cmd", WS_CMD_PORT),
                        ("control", CONTROL_PORT)):
        pid = _pid_by_port(port)
        ports[label] = {"port": port, "pid": pid}

    state_file = ROOT / "bot_states" / "mpn_state_123456.json"
    state_ts = None
    try:
        state_ts = datetime.fromtimestamp(state_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    except OSError:
        pass

    return {
        "ok": True,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "components": comps,
        "mt5": {"running": mt5_pid is not None, "pid": mt5_pid},
        "ports": ports,
        "state_file": {"name": state_file.name, "updated": state_ts},
        "last_action": _last_action,
    }


# ------------------------------------------------------------
# actions
# ------------------------------------------------------------
def _run_bat() -> tuple[bool, str]:
    if not BAT_FILE.exists():
        return False, f"bat not found: {BAT_FILE}"
    # เปิดหน้าต่าง launcher ใหม่ — แบบเดียวกับที่ user double-click เอง
    try:
        subprocess.Popen(
            ["cmd", "/c", "start", "FX5 System Launcher - Auto-Detect", "/D", str(ROOT), str(BAT_FILE)],
            cwd=str(ROOT), close_fds=True
        )
        _log("start: launcher launched")
        return True, "launcher started"
    except Exception as e:
        _log(f"start FAILED: {e}")
        return False, str(e)


def stop_all() -> tuple[bool, str]:
    """ปิดทุก component — เหมือน launcher เคลียร์เอง (ไม่แตะ control server + http server)"""
    killed = []
    for name, cfg in COMPONENTS.items():
        cmd_pid, child = _cmd_pid_for(cfg["title"])
        if child:
            _kill_tree(child)
            killed.append(f"{name}:{child}")
        if cmd_pid:
            _kill_tree(cmd_pid)
            killed.append(f"{name}-cmd:{cmd_pid}")
    # เคลียร์พอร์ต WS ที่อาจค้าง (dashboard server ตัวเก่าที่ไม่มี window title ให้จับ)
    for port in (WS_DATA_PORT, WS_CMD_PORT):
        pid = _pid_by_port(port)
        if pid and _proc_name(pid).lower().startswith("python"):
            _kill_tree(pid)
            killed.append(f"port{port}:{pid}")
    _log("stop: killed " + (", ".join(killed) if killed else "nothing"))
    return True, f"killed: {', '.join(killed) if killed else 'nothing'}"


def _fx5_env() -> dict:
    """env สำหรับ child process — ให้ UTF-8 + port overrides เหมือน launcher เสมอ
    (control server อาจถูกสตาร์ตจาก terminal ที่ไม่มี PYTHONUTF8 ทำให้ child crash
     ด้วย UnicodeEncodeError ตอน print อีโมจิ)"""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["MPN_WS_DATA_PORT"] = str(WS_DATA_PORT)
    env["MPN_WS_CMD_PORT"] = str(WS_CMD_PORT)
    env["FX5_HTTP_PORT"] = str(HTTP_PORT)
    env["FX5_CONTROL_PORT"] = str(CONTROL_PORT)
    return env


def start_component(name: str) -> tuple[bool, str]:
    if name not in COMPONENTS:
        return False, f"unknown component: {name}"
    cfg = COMPONENTS[name]
    if _up_by_title(cfg["title"]):
        return True, f"{name} already running"
    try:
        subprocess.Popen(
            ["cmd", "/c", "start", cfg["title"], "/D", str(ROOT), "cmd", "/k"] + cfg["cmd"],
            cwd=str(ROOT), env=_fx5_env(), close_fds=True
        )
        _log(f"start-component {name}: launched")
        return True, f"{name} started"
    except Exception as e:
        _log(f"start-component {name} FAILED: {e}")
        return False, str(e)


def stop_component(name: str) -> tuple[bool, str]:
    if name not in COMPONENTS:
        return False, f"unknown component: {name}"
    cfg = COMPONENTS[name]
    cmd_pid, child = _cmd_pid_for(cfg["title"])
    if not cmd_pid and not child:
        return True, f"{name} not running"
    if child:
        _kill_tree(child)
    if cmd_pid:
        _kill_tree(cmd_pid)
    _log(f"stop-component {name}: killed cmd={cmd_pid} child={child}")
    return True, f"{name} stopped"


def restart_all() -> tuple[bool, str]:
    stop_all()
    time.sleep(2)
    ok, msg = _run_bat()
    return ok, f"restart: {msg}"


# ------------------------------------------------------------
# control panel HTML (standalone — ใช้ได้แม้ Dashboard.html เก่า)
# ------------------------------------------------------------
def _panel_html() -> str:
    return """<!DOCTYPE html>
<html lang="th"><head><meta charset="UTF-8"><title>FX5 System Control</title>
<style>
body{background:#0b0f15;color:#e5e7eb;font-family:'Segoe UI',sans-serif;font-size:13px;margin:0;padding:16px}
h1{font-size:16px;margin:0 0 12px}
.card{background:#131722;border:1px solid #2a2e39;border-radius:12px;padding:12px;margin-bottom:12px}
button{background:#1e222d;border:1px solid #2a2e39;color:#e5e7eb;padding:8px 16px;border-radius:6px;cursor:pointer;font-size:13px;margin-right:6px}
button:hover{background:#2a2e39}
button.start{background:#123b2a;border-color:#26a69a;color:#26a69a}
button.stop{background:#3b1216;border-color:#ef5350;color:#ef5350}
button.warn{background:#3b2c12;border-color:#ffb74d;color:#ffb74d}
.comp{display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid #232732}
.led{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px;background:#ef5350}
.led.on{background:#4caf50;box-shadow:0 0 6px #4caf50}
.muted{color:#787b86;font-size:11px}
#log{background:#0f131a;border:1px solid #232732;border-radius:8px;padding:8px;font-family:Consolas,monospace;font-size:11px;height:180px;overflow:auto;white-space:pre-wrap}
</style></head><body>
<h1>⚙️ FX5 System Control (port 9010)</h1>
<div class="card"><b>Status</b> <span class="muted" id="updated"></span><div id="comps">loading…</div>
<div style="margin-top:10px">
<button class="start" onclick="act('start')">▶ Start System (launcher)</button>
<button class="stop" onclick="act('stop')">■ Stop System</button>
<button class="warn" onclick="act('restart')">↻ Restart System</button>
</div></div>
<div class="card"><b>Component</b><div id="comps-btn" style="margin-top:8px"></div></div>
<div class="card"><b>Activity</b><div id="log">—</div></div>
<script>
const NAMES={dashboard:"Dashboard Server (WS)",ea:"FX5 EA (Trading Engine)",ai_hub:"AI Hub (AI_EA)",diagnostic:"Diagnostic Monitor",scanner:"Most Active Scanner",local_ai:"Local AI (8080)"};
async function refresh(){try{const r=await fetch('/status');const d=await r.json();
document.getElementById('updated').textContent=' · '+d.time;
let h='';for(const[k,v]of Object.entries(d.components)){h+=`<div class="comp"><span><span class="led ${v.up?'on':''}"></span>${NAMES[k]||k}</span><span class="muted">${v.up?'RUNNING':'stopped'}</span></div>`}
h+=`<div class="comp"><span><span class="led ${d.mt5.running?'on':''}"></span>MetaTrader 5 Terminal</span><span class="muted">${d.mt5.running?('PID '+d.mt5.pid):'not running'}</span></div>`;
h+=`<div class="comp"><span>state file</span><span class="muted">${d.state_file.updated||'never'}</span></div>`;
document.getElementById('comps').innerHTML=h;
let b='';for(const k of Object.keys(d.components)){b+=`<button onclick="comp('${k}','start')">▶ ${NAMES[k]}</button> <button onclick="comp('${k}','stop')">■</button><br><br>`}
document.getElementById('comps-btn').innerHTML=b;
const la=d.last_action;document.getElementById('log').textContent=la&&la.action?`${la.at}  ${la.action}  ->  ${la.ok?'OK':'FAIL'}: ${la.detail||''}`:'no action yet';
}catch(e){document.getElementById('comps').innerHTML='control server unreachable: '+e}}
async function act(a){if(!confirm(a.toUpperCase()+' FX5 system?'))return;await fetch('/'+a,{method:'POST'});setTimeout(refresh,1500);setTimeout(refresh,6000)}
async function comp(k,a){await fetch('/'+a+'-component',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:k})});setTimeout(refresh,1200)}
refresh();setInterval(refresh,5000);
</script></body></html>"""


# ------------------------------------------------------------
# HTTP handler
# ------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?")[0]
        if path == "/":
            self._send(200, _panel_html().encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/status":
            self._json(get_status())
        else:
            self._json({"ok": False, "error": "not found"}, 404)

    def do_POST(self) -> None:  # noqa: N802
        global _last_action
        path = self.path.split("?")[0]
        if path == "/start":
            ok, msg = _run_bat()
        elif path == "/stop":
            ok, msg = stop_all()
        elif path == "/restart":
            ok, msg = restart_all()
        elif path in ("/start-component", "/stop-component"):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                payload = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                payload = {}
            name = str(payload.get("name", ""))
            ok, msg = (start_component if path == "/start-component" else stop_component)(name)
        else:
            self._json({"ok": False, "error": "not found"}, 404)
            return
        _last_action = {"action": path, "at": datetime.now().strftime("%H:%M:%S"),
                        "ok": ok, "detail": msg}
        self._json({"ok": ok, "detail": msg})

    def log_message(self, fmt, *args):  # silence default stderr spam
        pass


def main() -> None:
    _state_path_ok()
    # background thread รีเฟรช title cache ตลอดเวลา (tasklist /V ช้า ~30s ห้ามยิงใน request)
    threading.Thread(target=_title_refresher, daemon=True).start()
    _log(f"control server starting on {HOST}:{PORT} (root={ROOT})")
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"FX5 Control Server: http://{HOST}:{PORT}  (status/start/stop/restart)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
