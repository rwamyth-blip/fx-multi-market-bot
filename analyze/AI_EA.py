# AI_EA.py
# ============================================================
# MPN AI + EA — Central Hub / System Summary Reader
# Version: 2.0
# Purpose:
#   - อ่าน configuration จากทุกส่วน (wrangler.toml, .env, MT5, D1)
#   - สรุปสถาปัตยกรรมและ data flow ทั้งหมด
#   - Health check ทุก endpoint (Worker, AI Server, R2, KV, D1)
#   - แสดงสถานะระบบแบบ real-time
#   - [v2.0] อ่านข้อมูลจาก FX5.py เพื่อคำนวณคะแนน (score) + แนวโน้ม
# ============================================================

import os
import sys
import json
import time
import socket
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List

# ------------------------------------------------------------
# ตั้งค่า Path หลักของโปรเจกต์
# ------------------------------------------------------------
ROOT = Path(__file__).parent.resolve()
CONFIG_DIR = ROOT

# FX5 อยู่ที่ parent directory (analyze/ → FX5 Multi-Market Bot – Version 3.0/)
FX5_DIR = ROOT.parent
if str(FX5_DIR) not in sys.path:
    sys.path.insert(0, str(FX5_DIR))

# ------------------------------------------------------------
# ค่าคงที่ของระบบ (System Constants)
# ------------------------------------------------------------
SYSTEM_VERSION = "2.0.0"
SYSTEM_NAME = "MPN AI + EA Hybrid System"

# Endpoints มาตรฐาน
DEFAULT_ENDPOINTS = {
    "worker_local":      "http://localhost:8787",         # wrangler dev
    "worker_prod":       "https://api.vihokai.com",       # Cloudflare Workers
    "ai_server_local":   "http://localhost:8080",         # FastAPI local
    "ai_server_prod":    "https://api.vihokai.com",       # (merged กับ worker)
    "frontend":          "https://www.vihokai.com",       # Vercel
    "health_path":       "/health",
    "analyze_path":      "/analyze",
    "outcome_path":      "/outcome",
    "winrate_path":      "/analytics/winrate",
    "models_path":       "/analytics/models",
    "source_path":       "/source",
}

# โครงสร้างไฟล์ที่ระบบต้องมี
# หมายเหตุ: ไฟล์ core (MPN*/ai_*) อยู่ที่ root ของ FX5 (parent ของ analyze/)
# ส่วน wrangler.toml / index.ts / migration อยู่ที่ analyze/ — check_required_files()
# จะค้นหาทั้ง 2 ตำแหน่งแล้วรายงาน path จริง (เดิมหาแค่ analyze/ ทำให้โชว์ CORE 1/6 ทั้งที่ครบ)
REQUIRED_FILES = {
    "core": [
        "MPN.py", "MPN_CONFIG.py", "MPN_EA.py",
        "ai_signal_client.py", "ai_context_loader.py", "ai_bridge.py",
    ],
    "worker": [
        "wrangler.toml", "index.ts",
    ],
    "migrations": [
        "0001_ai_signals.sql",
    ],
    "server": [
        "local_ai_server.py", "requirements.txt",
    ],
    "test": [
        "test_ai_ea.ps1",
    ],
}

# ------------------------------------------------------------
# 1. อ่าน configuration จากไฟล์ต่างๆ
# ------------------------------------------------------------
def read_wrangler_toml() -> Dict[str, Any]:
    """อ่าน wrangler.toml แบบง่าย (ไม่ใช้ library ภายนอก)"""
    path = ROOT / "wrangler.toml"
    if not path.exists():
        return {"_error": "wrangler.toml not found"}

    result: Dict[str, Any] = {
        "name": None, "main": None,
        "bindings": {}, "routes": [], "vars": {},
    }

    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        return {"_error": f"read failed: {e}"}

    current_section = "root"
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        # [section]
        if line.startswith("[") and line.endswith("]"):
            current_section = line[1:-1].strip()
            continue

        # key = value
        if "=" in line:
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.split("#")[0].strip().strip('"').strip("'")

            if current_section == "root":
                if key in ("name", "main"):
                    result[key] = val
            elif current_section.startswith("[") or True:
                # เก็บ binding
                if current_section in ("ai",):
                    result["bindings"][f"AI.{key}"] = val
                elif "d1_databases" in current_section:
                    result["bindings"][f"D1.{key}"] = val
                elif "kv_namespaces" in current_section:
                    result["bindings"][f"KV.{key}"] = val
                elif "r2_buckets" in current_section:
                    result["bindings"][f"R2.{key}"] = val
                elif "hyperdrive" in current_section:
                    result["bindings"][f"HYPERDRIVE.{key}"] = val
                elif current_section == "vars":
                    result["vars"][key] = val
                elif current_section == "routes":
                    result["routes"].append({key: val})

    return result


def read_env_file() -> Dict[str, str]:
    """อ่าน .env (ถ้ามี)"""
    env_vars: Dict[str, str] = {}
    for env_name in (".env", ".dev.vars", ".env.local"):
        path = ROOT / env_name
        if not path.exists():
            continue
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                env_vars[k.strip()] = v.strip().strip('"').strip("'")
        except Exception:
            continue
    return env_vars


def read_sql_schema() -> Dict[str, Any]:
    """อ่าน SQL migration — ดึงชื่อ table + column (หาทั้ง analyze/ และ FX5 root)"""
    path = _find_required_file("0001_ai_signals.sql")
    if path is None:
        return {"_error": "0001_ai_signals.sql not found"}

    schema: Dict[str, Any] = {"tables": {}, "indexes": []}
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        return {"_error": f"read failed: {e}"}

    current_table = None
    for line in text.splitlines():
        s = line.strip()
        if s.upper().startswith("CREATE TABLE"):
            # ดึงชื่อ table
            import re
            m = re.search(r"CREATE TABLE\s+(?:IF NOT EXISTS\s+)?(\w+)", s, re.I)
            if m:
                current_table = m.group(1)
                schema["tables"][current_table] = {"columns": [], "indexes": []}
        elif s.upper().startswith("CREATE INDEX"):
            import re
            m = re.search(r"ON\s+(\w+)", s, re.I)
            if m:
                schema["indexes"].append(m.group(1))
        elif current_table and s and not s.startswith("--"):
            # column definition
            col = s.split()[0].strip(",")
            if col and col.upper() not in ("PRIMARY", "UNIQUE", "FOREIGN", "CHECK", ")", "("):
                schema["tables"][current_table]["columns"].append(col.rstrip(","))

    return schema


# ------------------------------------------------------------
# 2. Health check endpoints
# ------------------------------------------------------------
def check_endpoint(url: str, timeout: float = 5.0, method: str = "GET") -> Dict[str, Any]:
    """เรียก endpoint และคืนสถานะ"""
    t0 = time.time()
    try:
        # Cloudflare/Vercel กัน request ที่ไม่มี browser-like headers (403)
        # ต้องส่ง User-Agent/Accept เหมือนเบราว์เซอร์ ไม่งั้น health check ขึ้น 403 หลอก
        req = urllib.request.Request(url, method=method, headers={
            "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                           "AppleWebKit/537.36 (KHTML, like Gecko) "
                           "Chrome/126.0 Safari/537.36"),
            "Accept": "application/json, text/html, */*;q=0.8",
            "Accept-Language": "en-US,en;q=0.8,th;q=0.7",
        })
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            latency = round((time.time() - t0) * 1000, 1)
            try:
                data = json.loads(body)
            except Exception:
                data = body[:200]
            return {
                "ok": 200 <= resp.status < 300,
                "status": resp.status,
                "latency_ms": latency,
                "data": data,
            }
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "error": f"HTTP {e.code}: {e.reason}"}
    except urllib.error.URLError as e:
        return {"ok": False, "status": None, "error": f"URLError: {e.reason}"}
    except Exception as e:
        return {"ok": False, "status": None, "error": f"{type(e).__name__}: {e}"}


def check_tcp(host: str, port: int, timeout: float = 2.0) -> bool:
    """ตรวจ TCP port เปิดอยู่หรือไม่"""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def _is_local_ai_health(result: Dict[str, Any]) -> bool:
    """ตรวจว่า response เป็น local_ai_server.py จริง (ไม่ใช่ service อื่นที่ยึดพอร์ต 8080)"""
    data = result.get("data")
    return bool(
        result.get("ok")
        and isinstance(data, dict)
        and data.get("status") == "ok"
        and str(data.get("version", "")).startswith("context-")
    )


def health_check_all(mode: str = "local") -> Dict[str, Any]:
    """Health check ทุก endpoint ของระบบ

    - mode="local": รัน worker/AI server บนเครื่องก่อน; ถ้าไม่รันจะ fallback ไป production
      (api.vihokai.com) และระบุ note ว่าใช้ production แทน
    - mode="prod" : ตรวจ production โดยตรง
    """
    local_base = DEFAULT_ENDPOINTS["worker_local"]
    prod_base = DEFAULT_ENDPOINTS["worker_prod"]
    ai_local = DEFAULT_ENDPOINTS["ai_server_local"]
    ai_prod = DEFAULT_ENDPOINTS["ai_server_prod"]
    health_path = DEFAULT_ENDPOINTS["health_path"]

    results: Dict[str, Any] = {
        "mode": mode,
        "timestamp": datetime.now().isoformat(),
        "checks": {},
    }

    # Worker health — local ก่อน แล้ว fallback production
    if mode == "local":
        worker = check_endpoint(f"{local_base}{health_path}", timeout=3.0)
        if not worker.get("ok"):
            prod_worker = check_endpoint(f"{prod_base}{health_path}", timeout=8.0)
            if prod_worker.get("ok"):
                prod_worker["note"] = "local :8787 not running; using production api.vihokai.com"
                worker = prod_worker
            else:
                worker["note"] = "local :8787 not running and production worker also failed"
    else:
        worker = check_endpoint(f"{prod_base}{health_path}", timeout=8.0)
    results["checks"]["worker_health"] = worker

    # Local AI server probe (ตรวจว่าเป็น local_ai_server จริง ไม่ใช่ service อื่นบน 8080)
    local_ai_probe = check_endpoint(f"{ai_local}{health_path}", timeout=3.0)
    local_ai_ok = _is_local_ai_health(local_ai_probe)
    tcp_8080 = check_tcp("127.0.0.1", 8080)

    # AI server health
    if mode == "local":
        if local_ai_ok:
            results["checks"]["ai_server_health"] = local_ai_probe
        else:
            prod_ai = check_endpoint(f"{ai_prod}{health_path}", timeout=8.0)
            if prod_ai.get("ok"):
                if tcp_8080:
                    prod_ai["note"] = ("local :8080 is used by another service "
                                       "(e.g. Docker searxng), not local_ai_server; using production")
                else:
                    prod_ai["note"] = "local_ai_server not running; using production"
                results["checks"]["ai_server_health"] = prod_ai
            else:
                local_ai_probe["note"] = "local_ai_server not running and production fallback failed"
                results["checks"]["ai_server_health"] = local_ai_probe
    else:
        results["checks"]["ai_server_health"] = check_endpoint(f"{ai_prod}{health_path}", timeout=8.0)

    # Frontend (Vercel/Cloudflare) — ใช้ browser-like headers แล้ว
    results["checks"]["frontend"] = check_endpoint(
        f"{DEFAULT_ENDPOINTS['frontend']}/health", timeout=8.0
    )

    # Local ports — 8787/8080 เป็น local dev/optional (production fallback ผ่านแล้ว)
    results["checks"]["port_8787_wrangler"] = {
        "open": check_tcp("127.0.0.1", 8787),
        "optional": True,
        "note": "optional local wrangler; production worker already checked",
    }
    # 8080 ต้องเป็น local_ai_server จริงเท่านั้น ไม่ใช่แค่ TCP เปิดอยู่
    if local_ai_ok:
        results["checks"]["port_8080_ai"] = {"open": True, "optional": True}
    elif tcp_8080:
        results["checks"]["port_8080_ai"] = {
            "open": False,
            "optional": True,
            "note": "TCP :8080 open but /health is not local_ai_server (port used by another service)",
        }
    else:
        results["checks"]["port_8080_ai"] = {"open": False, "optional": True}
    results["checks"]["port_9005_dashboard"]= {"open": check_tcp("127.0.0.1", 9005)}
    results["checks"]["port_9106_datafeed"] = {"open": check_tcp("127.0.0.1", 9106)}
    results["checks"]["port_9182_command"]  = {"open": check_tcp("127.0.0.1", 9182)}

    return results


# ------------------------------------------------------------
# 3. ตรวจไฟล์ที่จำเป็น
# ------------------------------------------------------------
def _find_required_file(rel: str) -> Optional[Path]:
    """ค้นหาไฟล์ที่ analyze/ (ROOT) และ FX5 root (FX5_DIR) — คืน path แรกที่เจอ"""
    for base in (ROOT, FX5_DIR):
        p = base / rel
        if p.exists():
            return p
    return None


def check_required_files() -> Dict[str, Any]:
    """ตรวจว่าไฟล์ครบหรือไม่ (ค้นทั้ง analyze/ และ FX5 root)"""
    report: Dict[str, Any] = {"groups": {}, "missing": []}
    for group, files in REQUIRED_FILES.items():
        report["groups"][group] = []
        for f in files:
            p = _find_required_file(f)
            exists = p is not None
            size = p.stat().st_size if exists else 0
            report["groups"][group].append({
                "file": f, "exists": exists, "size": size,
                "path": str(p) if exists else None,
            })
            if not exists:
                report["missing"].append(f)
    return report


# ------------------------------------------------------------
# 4. ตรวจ MT5 Terminal
# ------------------------------------------------------------
def check_mt5() -> Dict[str, Any]:
    """ตรวจ MT5 Terminal + MetaTrader5 package"""
    info: Dict[str, Any] = {"terminal_running": False, "package_installed": False}

    # ตรวจ process (Windows)
    if sys.platform == "win32":
        try:
            import subprocess
            out = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq terminal64.exe"],
                capture_output=True, text=True, timeout=5,
            )
            info["terminal_running"] = "terminal64.exe" in out.stdout
        except Exception as e:
            info["terminal_error"] = str(e)

    # ตรวจ Python package
    try:
        import MetaTrader5 as mt5  # noqa
        info["package_installed"] = True
        info["package_version"] = getattr(mt5, "__version__", "unknown")
    except ImportError:
        info["package_installed"] = False

    return info


# ------------------------------------------------------------
# 5. สรุปสถาปัตยกรรม (ASCII Diagram)
# ------------------------------------------------------------
ARCHITECTURE = r"""
╔══════════════════════════════════════════════════════════════════════╗
║              MPN AI + EA HYBRID SYSTEM — ARCHITECTURE              ║
╚══════════════════════════════════════════════════════════════════════╝

   ┌──────────────────┐         ┌──────────────────────┐
   │  MT5 Terminal    │         │   Android / iOS      │
   │  (Windows VPS)   │◄───────►│   (Vercel Frontend)  │
   │  รัน MPN_EA.py   │         │   www.vihokai.com    │
   └────────┬─────────┘         └──────────┬───────────┘
            │                               │
            │ ai_bridge.call_ai()           │ HTTPS + CORS
            │ (POST /analyze)               │
            ▼                               ▼
   ┌────────────────────────────────────────────────────┐
   │         Cloudflare Workers (api.vihokai.com)       │
   │  src/index.ts → /analyze /outcome /analytics/*     │
   └──┬───────┬────────┬────────┬───────┬───────────────┘
      │       │        │        │       │
      ▼       ▼        ▼        ▼       ▼
    ┌───┐  ┌────┐  ┌─────┐  ┌────┐  ┌──────────┐
    │AI │  │ D1 │  │ KV  │  │ R2 │  │Hyperdrive│
    │bin│  │ SQL│  │Cache│  │Src │  │Postgres  │
    └───┘  └────┘  └─────┘  └────┘  └──────────┘
     │
     ├─► DeepSeek      (weight: AI_WEIGHTS_DEEPSEEK)
     ├─► GLM           (weight: AI_WEIGHTS_GLM)
     ├─► Qwen          (weight: AI_WEIGHTS_QWEN)
     ├─► Muse          ├─► Nemotron Lightning
     ├─► Kimi          ├─► GPT-OSS
     ├─► GPT-Luna      ├─► Nemotron Ultra
     └─► MiniMax

   ┌────────────────────────────────────────────────────┐
   │  Data Flow:                                        │
   │                                                    │
   │  1. MPN_EA.py สร้าง signal (rule-based)           │
   │  2. ai_signal_client.compute_indicators_from_df()  │
   │  3. ai_bridge.call_ai() → POST /analyze            │
   │  4. Worker → env.AI.run() หลายโมเดล → vote        │
   │  5. Weighted aggregation → aiAction + confidence   │
   │  6. merge_with_signal() → final decision           │
   │  7. บันทึก ai_signals (D1) → row_id                │
   │  8. EA เปิดออเดอร์ → POST /outcome (update)        │
   │  9. Analytics → /analytics/winrate | /models       │
   └────────────────────────────────────────────────────┘

╔══════════════════════════════════════════════════════════════════════╗
║  COMPONENT MAP                                                       ║
╠══════════════════════════════════════════════════════════════════════╣
║  Frontend        : Vercel → https://www.vihokai.com                  ║
║  Backend Worker  : Cloudflare Workers (src/index.ts)                 ║
║  AI Server Local : FastAPI (local_ai_server.py) — port 8080          ║
║  Database        : Cloudflare D1 (vihokai-db)                        ║
║  Cache           : Cloudflare KV (CACHE binding)                     ║
║  Object Storage  : Cloudflare R2 (vihokai-files)                     ║
║  Connection Pool : Hyperdrive (HYPERDRIVE binding)                   ║
║  AI Models       : Workers AI (10 models)                            ║
║  MT5 Bridge      : ai_bridge.py + ai_signal_client.py                ║
║  Health Check    : test_ai_ea.ps1 (PowerShell)                       ║
╚══════════════════════════════════════════════════════════════════════╝
"""


# ------------------------------------------------------------
# 6. สรุปข้อมูลทั้งหมด
# ------------------------------------------------------------
def print_section(title: str, char: str = "═", width: int = 70):
    print()
    print(char * width)
    print(f"  {title}")
    print(char * width)


def print_kv(key: str, val: Any, indent: int = 2):
    prefix = " " * indent
    if isinstance(val, dict):
        print(f"{prefix}{key}:")
        for k, v in val.items():
            print_kv(k, v, indent + 2)
    elif isinstance(val, list):
        print(f"{prefix}{key}: ({len(val)} items)")
        for item in val[:10]:
            print(f"{prefix}  • {item}")
    else:
        print(f"{prefix}{key:<28} = {val}")


def print_icon(ok: bool) -> str:
    return "✅" if ok else "❌"


# ============================================================
# 6.5  FX5 SCORING ENGINE — อ่านข้อมูลจาก FX5.py เพื่อหาคะแนน
# ============================================================
# FX5.py เป็น source of truth ของ:
#   - CONFIG / SYMBOLS_CONFIG / ASSET_PARAMS / GLOBAL_DIRECTION
#   - Engines: DiffEqForexEngine, QuantumForexEngine, TechnicalAnalyzer,
#              SmartMoneyEA (MPN), DECoreEngine, CostGate, GlobalScanner
#   - Helpers: add_indicators, add_institutional_features, evaluate_bar,
#              true_range_atr, fetch_multi_tf_universal, ...
# ============================================================

FX5_AVAILABLE = False
FX5_MODULE = None
FX5_CONFIG = {}
FX5_SYMBOLS_CONFIG = {}
FX5_ASSET_PARAMS = {}
FX5_GLOBAL_DIRECTION = None
FX5_MAGIC = None
FX5_CONFIG_SOURCE = None
FX5_ENGINES: Dict[str, Any] = {}
FX5_HELPERS: Dict[str, Any] = {}
FX5_LOAD_ERROR = None


def load_fx5() -> bool:
    """Import FX5.py และดึง config/engines/helpers ออกมา"""
    global FX5_AVAILABLE, FX5_MODULE, FX5_CONFIG, FX5_SYMBOLS_CONFIG
    global FX5_ASSET_PARAMS, FX5_GLOBAL_DIRECTION, FX5_MAGIC
    global FX5_CONFIG_SOURCE, FX5_ENGINES, FX5_HELPERS, FX5_LOAD_ERROR

    if FX5_AVAILABLE:
        return True

    try:
        import FX5 as _fx5
    except Exception as e:
        FX5_LOAD_ERROR = f"{type(e).__name__}: {e}"
        return False

    FX5_MODULE = _fx5
    FX5_CONFIG = getattr(_fx5, "CONFIG", {}) or {}
    FX5_SYMBOLS_CONFIG = getattr(_fx5, "SYMBOLS_CONFIG", {}) or {}
    FX5_ASSET_PARAMS = getattr(_fx5, "ASSET_PARAMS", {}) or {}
    FX5_GLOBAL_DIRECTION = getattr(_fx5, "GLOBAL_DIRECTION", None)
    FX5_MAGIC = getattr(_fx5, "MAGIC", None)
    FX5_CONFIG_SOURCE = getattr(_fx5, "CONFIG_SOURCE", None)

    FX5_ENGINES = {
        "DiffEqForexEngine": getattr(_fx5, "DiffEqForexEngine", None),
        "QuantumForexEngine": getattr(_fx5, "QuantumForexEngine", None),
        "QuantumAllIndicators": getattr(_fx5, "QuantumAllIndicators", None),
        "TechnicalAnalyzer": getattr(_fx5, "TechnicalAnalyzer", None),
        "SmartMoneyEA": getattr(_fx5, "SmartMoneyEA", None),
        "DECoreEngine": getattr(_fx5, "DECoreEngine", None),
        "CostGate": getattr(_fx5, "CostGate", None),
        "GlobalScanner": getattr(_fx5, "GlobalScanner", None),
    }
    FX5_HELPERS = {
        "get_asset_config": getattr(_fx5, "get_asset_config", None),
        "get_asset_params": getattr(_fx5, "get_asset_params", None),
        "is_direction_allowed": getattr(_fx5, "is_direction_allowed", None),
        "get_min_sl_distance": getattr(_fx5, "get_min_sl_distance", None),
        "normalize_volume": getattr(_fx5, "normalize_volume", None),
        "fetch_multi_tf_universal": getattr(_fx5, "fetch_multi_tf_universal", None),
        "fetch_ohlcv_yfinance": getattr(_fx5, "fetch_ohlcv_yfinance", None),
        "true_range_atr": getattr(_fx5, "true_range_atr", None),
        "add_indicators": getattr(_fx5, "add_indicators", None),
        "add_institutional_features": getattr(_fx5, "add_institutional_features", None),
        "evaluate_bar": getattr(_fx5, "evaluate_bar", None),
        "is_data_fresh": getattr(_fx5, "is_data_fresh", None),
        "spread_ok": getattr(_fx5, "spread_ok", None),
        "adjust_sl_distance": getattr(_fx5, "adjust_sl_distance", None),
        "adjust_tp_distance": getattr(_fx5, "adjust_tp_distance", None),
    }
    FX5_AVAILABLE = True
    return True


def fx5_config_snapshot() -> Dict[str, Any]:
    """สรุป config ที่ FX5 โหลดมา (ใช้เป็น input ของการให้คะแนน)"""
    if not load_fx5():
        return {"_error": FX5_LOAD_ERROR or "FX5 not available"}

    # นับจำนวน symbol แยกตาม asset type
    type_counts: Dict[str, int] = {}
    for sym, cfg in FX5_SYMBOLS_CONFIG.items():
        t = (cfg or {}).get("type", "unknown")
        type_counts[t] = type_counts.get(t, 0) + 1

    # direction counts
    dir_counts: Dict[str, int] = {}
    for sym, cfg in FX5_SYMBOLS_CONFIG.items():
        d = (cfg or {}).get("direction", "BOTH")
        dir_counts[d] = dir_counts.get(d, 0) + 1

    # data source counts
    src_counts: Dict[str, int] = {}
    for sym, cfg in FX5_SYMBOLS_CONFIG.items():
        s = (cfg or {}).get("data_source", "mt5")
        src_counts[s] = src_counts.get(s, 0) + 1

    # weights ที่ FX5 ใช้รวมคะแนน
    weights = {
        "legacy":        FX5_CONFIG.get("weight_legacy", FX5_CONFIG.get("legacy_weight")),
        "diffeq":        FX5_CONFIG.get("weight_diffeq"),
        "quantum":       FX5_CONFIG.get("weight_quantum"),
        "technical":     FX5_CONFIG.get("weight_technical"),
        "quantum_all":   FX5_CONFIG.get("weight_quantum_all"),
        "onchain":       FX5_CONFIG.get("weight_onchain"),
        "mpn":           FX5_CONFIG.get("weight_mpn"),
        "de_core":       FX5_CONFIG.get("weight_de_core"),
        "global_scan":   FX5_CONFIG.get("weight_global_scan"),
    }
    weights = {k: v for k, v in weights.items() if v is not None}

    # flags เปิด/ปิด engine
    flags = {
        "use_legacy":       FX5_CONFIG.get("use_legacy"),
        "use_diffeq":       FX5_CONFIG.get("use_diffeq"),
        "use_quantum":      FX5_CONFIG.get("use_quantum"),
        "use_quantum_all":  FX5_CONFIG.get("use_quantum_all"),
        "use_technical":    FX5_CONFIG.get("use_technical"),
        "use_onchain":      FX5_CONFIG.get("use_onchain"),
        "use_mpn":          FX5_CONFIG.get("use_mpn"),
        "use_de_core":      FX5_CONFIG.get("use_de_core"),
        "use_global_scan":  FX5_CONFIG.get("use_global_scan"),
    }
    flags = {k: v for k, v in flags.items() if v is not None}

    return {
        "config_source":   FX5_CONFIG_SOURCE,
        "magic":           FX5_MAGIC,
        "global_direction": FX5_GLOBAL_DIRECTION,
        "symbols_total":   len(FX5_SYMBOLS_CONFIG),
        "symbols_by_type": type_counts,
        "symbols_by_direction": dir_counts,
        "symbols_by_source": src_counts,
        "asset_params_types": sorted(FX5_ASSET_PARAMS.keys()),
        "combine_threshold": FX5_CONFIG.get("combine_threshold"),
        "weights":         weights,
        "flags":           flags,
        "engines_loaded":  {k: (v is not None) for k, v in FX5_ENGINES.items()},
        "helpers_loaded":  {k: (v is not None) for k, v in FX5_HELPERS.items()},
    }


def fx5_engine_health() -> Dict[str, Any]:
    """ตรวจว่า engine แต่ละตัวพร้อมใช้หรือไม่ (instantiate จริง)"""
    if not load_fx5():
        return {"_error": FX5_LOAD_ERROR or "FX5 not available"}

    report: Dict[str, Any] = {}
    debug = bool(FX5_CONFIG.get("debug", False))

    # DiffEqForexEngine
    cls = FX5_ENGINES.get("DiffEqForexEngine")
    if cls is None:
        report["DiffEqForexEngine"] = {"ok": False, "reason": "not imported"}
    else:
        try:
            inst = cls()
            report["DiffEqForexEngine"] = {
                "ok": True,
                "has_compute_weighted_score": hasattr(inst, "compute_weighted_score"),
            }
        except Exception as e:
            report["DiffEqForexEngine"] = {"ok": False, "reason": f"{type(e).__name__}: {e}"}

    # QuantumForexEngine
    cls = FX5_ENGINES.get("QuantumForexEngine")
    if cls is None:
        report["QuantumForexEngine"] = {"ok": False, "reason": "not imported"}
    else:
        try:
            inst = cls()
            report["QuantumForexEngine"] = {
                "ok": True,
                "has_compute_weighted_score": hasattr(inst, "compute_weighted_score"),
            }
        except Exception as e:
            report["QuantumForexEngine"] = {"ok": False, "reason": f"{type(e).__name__}: {e}"}

    # TechnicalAnalyzer (ต้องใช้ df — ตรวจแค่ว่า class โหลดได้)
    cls = FX5_ENGINES.get("TechnicalAnalyzer")
    report["TechnicalAnalyzer"] = {
        "ok": cls is not None,
        "reason": None if cls is not None else "not imported",
        "note": "ต้องสร้าง instance ด้วย DataFrame",
    }

    # SmartMoneyEA (MPN)
    cls = FX5_ENGINES.get("SmartMoneyEA")
    if cls is None:
        report["SmartMoneyEA"] = {"ok": False, "reason": "not imported"}
    else:
        try:
            inst = cls(FX5_CONFIG)
            report["SmartMoneyEA"] = {
                "ok": True,
                "has_analyze": hasattr(inst, "analyze"),
                "sl_atr": getattr(inst, "sl_atr", None),
                "tp_atr": getattr(inst, "tp_atr", None),
            }
        except Exception as e:
            report["SmartMoneyEA"] = {"ok": False, "reason": f"{type(e).__name__}: {e}"}

    # Debugdiff stack
    for name in ("DECoreEngine", "CostGate", "GlobalScanner"):
        cls = FX5_ENGINES.get(name)
        report[name] = {
            "ok": cls is not None,
            "reason": None if cls is not None else "not imported",
        }

    return report


def fx5_score_symbol(symbol: str, df=None, direction: Optional[str] = None) -> Dict[str, Any]:
    """
    คำนวณคะแนน (score) สำหรับ symbol หนึ่งตัว โดยใช้ engine ของ FX5

    Args:
        symbol:    ชื่อ symbol (ต้องอยู่ใน FX5.SYMBOLS_CONFIG)
        df:        DataFrame OHLCV (ถ้า None จะดึงผ่าน FX5.fetch_multi_tf_universal)
        direction: 'BUY' / 'SELL' (ถ้า None จะใช้ทิศทางที่ engine แนะนำ)

    Returns:
        {
          symbol, asset_type, data_source, direction_allowed,
          scores: {diffeq, quantum, technical, mpn, ...},
          total_score, confidence, decision, reasons
        }
    """
    if not load_fx5():
        return {"symbol": symbol, "_error": FX5_LOAD_ERROR or "FX5 not available"}

    result: Dict[str, Any] = {
        "symbol": symbol,
        "scores": {},
        "reasons": [],
        "total_score": 0.0,
        "confidence": 0.0,
        "decision": "HOLD",
    }

    # ---- 1. Asset config จาก FX5 ----
    get_asset_config = FX5_HELPERS.get("get_asset_config")
    if get_asset_config:
        try:
            cfg = get_asset_config(symbol)
            result["asset_type"] = cfg.get("type", "unknown")
            result["data_source"] = cfg.get("data_source", "mt5")
            result["direction_allowed"] = cfg.get("direction", "BOTH")
        except Exception as e:
            result["reasons"].append(f"get_asset_config error: {e}")
    else:
        result["asset_type"] = "unknown"
        result["data_source"] = "mt5"
        result["direction_allowed"] = "BOTH"

    # ---- 2. ดึงข้อมูลถ้าไม่มี df ----
    if df is None:
        fetch = FX5_HELPERS.get("fetch_multi_tf_universal")
        if fetch is None:
            result["_error"] = "fetch_multi_tf_universal not available"
            return result
        try:
            fetched = fetch(symbol)
            # fetch_multi_tf_universal คืน dict ของ timeframe หรือ df เดี่ยว
            if isinstance(fetched, dict):
                df = fetched.get("M1") or fetched.get("M5") or next(
                    (v for v in fetched.values() if v is not None), None
                )
            else:
                df = fetched
        except Exception as e:
            result["_error"] = f"fetch error: {type(e).__name__}: {e}"
            return result

    if df is None or len(df) == 0:
        result["_error"] = "no data"
        return result

    result["bars"] = len(df)

    # ---- 3. เติม indicators ด้วย helper ของ FX5 ----
    add_ind = FX5_HELPERS.get("add_indicators")
    if add_ind:
        try:
            df = add_ind(df)
            result["reasons"].append("add_indicators: OK")
        except Exception as e:
            result["reasons"].append(f"add_indicators error: {e}")

    add_inst = FX5_HELPERS.get("add_institutional_features")
    if add_inst:
        try:
            df = add_inst(df)
            result["reasons"].append("add_institutional_features: OK")
        except Exception as e:
            result["reasons"].append(f"add_institutional_features error: {e}")

    # ---- 4. DiffEq engine ----
    cls = FX5_ENGINES.get("DiffEqForexEngine")
    if cls is not None and FX5_CONFIG.get("use_diffeq", True):
        try:
            eng = cls()
            res = eng.compute_weighted_score(df)
            sig = 1 if res.get("decision") == "BUY" else (-1 if res.get("decision") == "SELL" else 0)
            result["scores"]["diffeq"] = {
                "signal": sig,
                "confidence": res.get("confidence", 0),
                "decision": res.get("decision", "HOLD"),
                "weight": FX5_CONFIG.get("weight_diffeq", 0.40),
            }
        except Exception as e:
            result["reasons"].append(f"diffeq error: {type(e).__name__}: {e}")

    # ---- 5. Quantum engine ----
    cls = FX5_ENGINES.get("QuantumForexEngine")
    if cls is not None and FX5_CONFIG.get("use_quantum", True):
        try:
            eng = cls()
            res = eng.compute_weighted_score(df)
            sig = 1 if res.get("decision") == "BUY" else (-1 if res.get("decision") == "SELL" else 0)
            result["scores"]["quantum"] = {
                "signal": sig,
                "confidence": res.get("confidence", 0),
                "decision": res.get("decision", "HOLD"),
                "weight": FX5_CONFIG.get("weight_quantum", 0.40),
            }
        except Exception as e:
            result["reasons"].append(f"quantum error: {type(e).__name__}: {e}")

    # ---- 6. TechnicalAnalyzer ----
    cls = FX5_ENGINES.get("TechnicalAnalyzer")
    if cls is not None and FX5_CONFIG.get("use_technical", True):
        try:
            eng = cls(df)
            res = eng.full_analysis()
            sig = 1 if res.get("decision") == "BUY" else (-1 if res.get("decision") == "SELL" else 0)
            result["scores"]["technical"] = {
                "signal": sig,
                "confidence": res.get("confidence", 0),
                "decision": res.get("decision", "HOLD"),
                "total_score": res.get("total_score", 0.0),
                "weight": FX5_CONFIG.get("weight_technical", 0.30),
            }
        except Exception as e:
            result["reasons"].append(f"technical error: {type(e).__name__}: {e}")

    # ---- 7. MPN SmartMoneyEA ----
    cls = FX5_ENGINES.get("SmartMoneyEA")
    if cls is not None and FX5_CONFIG.get("use_mpn", True):
        try:
            eng = cls(FX5_CONFIG)
            res = eng.analyze(df)
            result["scores"]["mpn"] = {
                "signal": res.get("signal", 0),
                "confidence": res.get("confidence", 0),
                "htf_trend": res.get("htf_trend"),
                "weight": FX5_CONFIG.get("weight_mpn", 0.30),
            }
        except Exception as e:
            result["reasons"].append(f"mpn error: {type(e).__name__}: {e}")

    # ---- 8. รวมคะแนน (weighted) ----
    total_w = 0.0
    weighted = 0.0
    for name, s in result["scores"].items():
        w = s.get("weight", 0) or 0
        conf = s.get("confidence", 0) or 0
        sig = s.get("signal", 0) or 0
        # ใช้ confidence เป็นตัวคูณ (0-100 → 0-1)
        weighted += sig * (conf / 100.0) * w
        total_w += w

    if total_w > 0:
        result["total_score"] = round(weighted / total_w, 4)
    else:
        result["total_score"] = 0.0

    threshold = FX5_CONFIG.get("combine_threshold", 0.25)
    ts = result["total_score"]
    result["decision"] = "BUY" if ts > threshold else ("SELL" if ts < -threshold else "HOLD")
    result["confidence"] = round(min(100.0, abs(ts) * 100.0), 2)
    result["threshold"] = threshold

    # ---- 9. ตรวจ direction ที่อนุญาต ----
    is_allowed = FX5_HELPERS.get("is_direction_allowed")
    if is_allowed and result["decision"] in ("BUY", "SELL"):
        try:
            if not is_allowed(symbol, result["decision"]):
                result["reasons"].append(
                    f"direction {result['decision']} not allowed for {symbol} "
                    f"(allowed={result['direction_allowed']})"
                )
                result["decision"] = "HOLD"
                result["confidence"] = 0.0
        except Exception as e:
            result["reasons"].append(f"is_direction_allowed error: {e}")

    return result


def fx5_score_all(limit: Optional[int] = None) -> Dict[str, Any]:
    """คำนวณคะแนนทุก symbol ใน FX5.SYMBOLS_CONFIG"""
    if not load_fx5():
        return {"_error": FX5_LOAD_ERROR or "FX5 not available"}

    symbols = list(FX5_SYMBOLS_CONFIG.keys())
    if limit:
        symbols = symbols[:limit]

    results = []
    for sym in symbols:
        try:
            results.append(fx5_score_symbol(sym))
        except Exception as e:
            results.append({"symbol": sym, "_error": f"{type(e).__name__}: {e}"})

    # สรุปภาพรวม
    buys = [r for r in results if r.get("decision") == "BUY"]
    sells = [r for r in results if r.get("decision") == "SELL"]
    holds = [r for r in results if r.get("decision") == "HOLD"]
    errors = [r for r in results if "_error" in r]

    # market breadth = (buys - sells) / total
    valid = len(results) - len(errors)
    breadth = round((len(buys) - len(sells)) / valid, 4) if valid > 0 else 0.0

    return {
        "total": len(results),
        "buy": len(buys),
        "sell": len(sells),
        "hold": len(holds),
        "errors": len(errors),
        "market_breadth": breadth,
        "bias": "BULLISH" if breadth > 0.2 else ("BEARISH" if breadth < -0.2 else "NEUTRAL"),
        "results": results,
    }


def print_fx5_scores(summary: Dict[str, Any], top_n: int = 15):
    """แสดงผลคะแนนจาก FX5"""
    if "_error" in summary:
        print(f"  ❌ {summary['_error']}")
        return

    print(f"  Symbols scanned : {summary['total']}")
    print(f"  BUY / SELL / HOLD: {summary['buy']} / {summary['sell']} / {summary['hold']}")
    if summary["errors"]:
        print(f"  Errors          : {summary['errors']}")
    print(f"  Market breadth  : {summary['market_breadth']:+.4f}  → {summary['bias']}")

    # เรียงตาม |total_score|
    ranked = sorted(
        [r for r in summary["results"] if "_error" not in r],
        key=lambda r: abs(r.get("total_score", 0.0)),
        reverse=True,
    )

    if not ranked:
        print("  ℹ  ไม่มี symbol ที่คำนวณคะแนนได้")
        return

    print(f"\n  {'SYMBOL':<14} {'TYPE':<10} {'DECISION':<9} {'SCORE':>8} {'CONF':>7}  ENGINES")
    print("  " + "-" * 68)
    for r in ranked[:top_n]:
        engines = ",".join(sorted(r.get("scores", {}).keys()))
        print(f"  {r['symbol']:<14} {r.get('asset_type','?'):<10} "
              f"{r.get('decision','HOLD'):<9} {r.get('total_score',0.0):>+8.4f} "
              f"{r.get('confidence',0.0):>6.1f}%  {engines}")


# ------------------------------------------------------------
# 7. Main — รันทั้งหมดและสรุป
# ------------------------------------------------------------
def main():
    import argparse
    parser = argparse.ArgumentParser(description="MPN AI + EA — Central Hub")
    parser.add_argument("--mode", choices=["local", "production"], default="local",
                        help="โหมด health check")
    parser.add_argument("--no-health", action="store_true",
                        help="ข้าม health check (เร็ว)")
    parser.add_argument("--json", action="store_true",
                        help="แสดงผลเป็น JSON")
    parser.add_argument("--fx5", action="store_true",
                        help="อ่านข้อมูลจาก FX5.py และคำนวณคะแนน (score)")
    parser.add_argument("--fx5-limit", type=int, default=None,
                        help="จำกัดจำนวน symbol ที่จะให้คะแนน (default: ทั้งหมด)")
    parser.add_argument("--fx5-top", type=int, default=15,
                        help="แสดงผล top N symbol (default: 15)")
    args = parser.parse_args()

    print()
    print("╔══════════════════════════════════════════════════════════════════╗")
    print(f"║   🚀 {SYSTEM_NAME:<60} ║")
    print(f"║   Version {SYSTEM_VERSION:<57} ║")
    print("╚══════════════════════════════════════════════════════════════════╝")
    print(f"  Root:     {ROOT}")
    print(f"  Mode:     {args.mode}")
    print(f"  Time:     {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # ---- 1. wrangler.toml ----
    print_section("1️⃣  WRANGLER CONFIG (Cloudflare Workers)")
    wrangler = read_wrangler_toml()
    if "_error" in wrangler:
        print(f"  ❌ {wrangler['_error']}")
    else:
        print(f"  Name:   {wrangler.get('name')}")
        print(f"  Main:   {wrangler.get('main')}")
        print(f"  Routes: {len(wrangler.get('routes', []))}")
        for r in wrangler.get("routes", []):
            for k, v in r.items():
                print(f"          {k} = {v}")
        print(f"\n  Bindings ({len(wrangler['bindings'])}):")
        for k, v in wrangler["bindings"].items():
            # mask sensitive
            display = "****" if "id" in k.lower() and v and len(str(v)) > 6 else v
            print(f"    • {k:<30} = {display}")

    # ---- 2. .env ----
    print_section("2️⃣  ENVIRONMENT VARIABLES")
    env_vars = read_env_file()
    if not env_vars:
        print("  ℹ  ไม่พบไฟล์ .env / .dev.vars (ใช้ค่า default)")
    else:
        for k, v in env_vars.items():
            display = "****" if any(s in k.upper() for s in ("TOKEN", "KEY", "SECRET", "PASS")) else v
            print(f"  • {k:<32} = {display}")

    # ---- 3. SQL Schema ----
    print_section("3️⃣  D1 DATABASE SCHEMA")
    schema = read_sql_schema()
    if "_error" in schema:
        print(f"  ⚠  {schema['_error']}")
    else:
        for table, info in schema["tables"].items():
            print(f"\n  📋 {table} ({len(info['columns'])} columns)")
            print(f"     {', '.join(info['columns'][:12])}"
                  + (" ..." if len(info["columns"]) > 12 else ""))
        print(f"\n  Indexes: {len(schema['indexes'])} → {', '.join(schema['indexes'])}")

    # ---- 4. Required files ----
    print_section("4️⃣  FILE INVENTORY")
    files = check_required_files()
    for group, items in files["groups"].items():
        ok_count = sum(1 for i in items if i["exists"])
        print(f"\n  {group.upper()} ({ok_count}/{len(items)})")
        for i in items:
            icon = "✅" if i["exists"] else "❌"
            size_str = f"{i['size']:,} B" if i["exists"] else "—"
            print(f"    {icon} {i['file']:<40} {size_str}")

    # ---- 5. MT5 ----
    print_section("5️⃣  MT5 TERMINAL")
    mt5_info = check_mt5()
    print(f"  {print_icon(mt5_info['terminal_running'])} Terminal running:  {mt5_info['terminal_running']}")
    print(f"  {print_icon(mt5_info['package_installed'])} MetaTrader5 pkg:    {mt5_info['package_installed']}")
    if mt5_info.get("package_version"):
        print(f"    Version:           {mt5_info['package_version']}")

    # ---- 6. Health check ----
    if not args.no_health:
        print_section("6️⃣  HEALTH CHECK")
        hc = health_check_all(args.mode)
        for name, result in hc["checks"].items():
            if "open" in result:
                ok = result["open"]
                # optional local service ที่ปิดอยู่ไม่ถือเป็น error (production fallback ผ่านแล้ว)
                icon = print_icon(ok) if (ok or not result.get("optional")) else "⚠"
                line = f"  {icon} {name:<28} open={ok}"
                note = result.get("note", "")
                if note:
                    line += f"  ℹ {note}"
                print(line)
            else:
                icon = print_icon(result.get("ok", False))
                # status/latency เป็น None ได้เมื่อ endpoint ไม่ตอบ (URLError/timeout)
                # เดิม f"{status:<6}" กับ None ทำ TypeError พังทั้งหน้า
                status = result.get("status")
                status_str = str(status) if status is not None else "—"
                latency = result.get("latency_ms")
                latency_str = f"{latency:.0f}" if isinstance(latency, (int, float)) else "—"
                err = result.get("error", "")
                line = f"  {icon} {name:<28} status={status_str:<6} latency={latency_str}ms"
                if err:
                    line += f"  ⚠ {err}"
                note = result.get("note", "")
                if note:
                    line += f"  ℹ {note}"
                print(line)
    else:
        print_section("6️⃣  HEALTH CHECK (SKIPPED)")

    # ---- 7. Architecture ----
    print()
    print(ARCHITECTURE)

    # ---- 7.5 FX5 SCORING (อ่านข้อมูลจาก FX5.py เพื่อหาคะแนน) ----
    fx5_snapshot = None
    fx5_health = None
    fx5_scores = None

    if args.fx5:
        print_section("7️⃣  FX5 SCORING ENGINE (อ่านข้อมูลจาก FX5.py)")

        if not load_fx5():
            print(f"  ❌ โหลด FX5.py ไม่สำเร็จ: {FX5_LOAD_ERROR}")
            print(f"     ค้นหาที่: {FX5_DIR}")
        else:
            # 7.5.1 Config snapshot
            fx5_snapshot = fx5_config_snapshot()
            print(f"  Config source   : {fx5_snapshot.get('config_source')}")
            print(f"  Magic           : {fx5_snapshot.get('magic')}")
            print(f"  Global direction: {fx5_snapshot.get('global_direction')}")
            print(f"  Symbols total   : {fx5_snapshot.get('symbols_total')}")
            print(f"  By type         : {fx5_snapshot.get('symbols_by_type')}")
            print(f"  By source       : {fx5_snapshot.get('symbols_by_source')}")
            print(f"  Combine thresh  : {fx5_snapshot.get('combine_threshold')}")

            print(f"\n  Weights:")
            for k, v in (fx5_snapshot.get("weights") or {}).items():
                print(f"    • {k:<14} = {v}")

            print(f"\n  Engine flags:")
            for k, v in (fx5_snapshot.get("flags") or {}).items():
                print(f"    • {k:<18} = {v}")

            # 7.5.2 Engine health
            print(f"\n  Engine health:")
            fx5_health = fx5_engine_health()
            for name, info in fx5_health.items():
                if "_error" in fx5_health:
                    break
                icon = print_icon(info.get("ok", False))
                extra = ""
                if info.get("reason"):
                    extra = f"  ⚠ {info['reason']}"
                elif info.get("has_compute_weighted_score") is not None:
                    extra = f"  (compute_weighted_score={info['has_compute_weighted_score']})"
                elif info.get("has_analyze") is not None:
                    extra = f"  (analyze={info['has_analyze']})"
                print(f"    {icon} {name:<22}{extra}")

            # 7.5.3 คำนวณคะแนน
            print(f"\n  กำลังคำนวณคะแนนจาก FX5 engines...")
            t0 = time.time()
            fx5_scores = fx5_score_all(limit=args.fx5_limit)
            elapsed = round(time.time() - t0, 2)
            print(f"  ใช้เวลา: {elapsed}s\n")
            print_fx5_scores(fx5_scores, top_n=args.fx5_top)
    else:
        print_section("7️⃣  FX5 SCORING ENGINE (SKIPPED — ใช้ --fx5 เพื่อเปิด)")

    # ---- 8. Output JSON ----
    if args.json:
        summary = {
            "system": SYSTEM_NAME,
            "version": SYSTEM_VERSION,
            "timestamp": datetime.now().isoformat(),
            "root": str(ROOT),
            "wrangler": wrangler,
            "env": {k: ("****" if any(s in k.upper() for s in ("TOKEN","KEY","SECRET")) else v)
                    for k, v in env_vars.items()},
            "schema": schema,
            "files": files,
            "mt5": mt5_info,
            "health": None if args.no_health else health_check_all(args.mode),
            "fx5": {
                "available": FX5_AVAILABLE,
                "load_error": FX5_LOAD_ERROR,
                "config": fx5_snapshot,
                "engine_health": fx5_health,
                "scores": fx5_scores,
            } if args.fx5 else None,
        }
        out_path = ROOT / "ai_ea_summary.json"
        out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n  💾 บันทึก JSON: {out_path}")

    print()
    print("═" * 70)
    print("  ✅ AI_EA.py — System Summary Complete")
    print("═" * 70)
    print()


if __name__ == "__main__":
    main()