<#
.SYNOPSIS
    test_ai_ea.ps1 — ทดสอบ AI + EA pipeline (เวอร์ชัน 2)
.DESCRIPTION
    ใช้ /analyze endpoint เท่านั้น (payload แบบ market.indicators)
    รองรับทั้ง Local (localhost:8080) และ Production (api.vihokai.com)
.PARAMETER Mode
    local | production  (default: local)
.PARAMETER SkipEA
    ข้ามการทดสอบ EA จริง (ทดสอบเฉพาะ AI pipeline)
.PARAMETER SkipSource
    ข้ามการทดสอบ R2 source loading (เร็วกว่า)
.EXAMPLE
    .\test_ai_ea.ps1 -SkipEA
    .\test_ai_ea.ps1 -Mode production
#>

param(
    [ValidateSet("local", "production")]
    [string]$Mode = "local",

    [switch]$SkipEA,
    [switch]$SkipSource
)

$ErrorActionPreference = "Continue"

# ═══════════════════════════════════════════════════════════════
# ตั้งค่า Endpoint ตาม Mode
# ═══════════════════════════════════════════════════════════════
if ($Mode -eq "local") {
    $AiBase = "http://localhost:8080"
} else {
    $AiBase = "https://api.vihokai.com"
}

$AnalyzeUrl = "$AiBase/analyze"
$HealthUrl  = "$AiBase/health"
$SourceUrl  = "$AiBase/source"

$LogFile    = "test_ai_ea_$(Get-Date -Format 'yyyyMMdd_HHmmss').log"
$ScriptDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

# ═══════════════════════════════════════════════════════════════
# State
# ═══════════════════════════════════════════════════════════════
$script:Results = @()
$script:Passed  = 0
$script:Failed  = 0

# ═══════════════════════════════════════════════════════════════
# Helper Functions
# ═══════════════════════════════════════════════════════════════
function Write-Banner {
    param([string]$Text, [string]$Color = "Cyan")
    $line = "═" * 62
    Write-Host ""
    Write-Host $line -ForegroundColor $Color
    Write-Host "  $Text" -ForegroundColor $Color
    Write-Host $line -ForegroundColor $Color
}

function Write-Step {
    param([string]$Text)
    Write-Host ""
    Write-Host "▶ $Text" -ForegroundColor Yellow
    Write-Host ("─" * 62) -ForegroundColor DarkGray
}

function Write-Pass {
    param([string]$Msg)
    Write-Host "  ✅ $Msg" -ForegroundColor Green
    $script:Passed++
    $script:Results += [PSCustomObject]@{
        Step = $Msg; Status = "PASS"; Time = (Get-Date -Format 'HH:mm:ss')
    }
}

function Write-Fail {
    param([string]$Msg)
    Write-Host "  ❌ $Msg" -ForegroundColor Red
    $script:Failed++
    $script:Results += [PSCustomObject]@{
        Step = $Msg; Status = "FAIL"; Time = (Get-Date -Format 'HH:mm:ss')
    }
}

function Write-Info {
    param([string]$Msg)
    Write-Host "  ℹ  $Msg" -ForegroundColor Gray
}

# ═══════════════════════════════════════════════════════════════
# Header
# ═══════════════════════════════════════════════════════════════
Clear-Host
Write-Banner "🧪 MPN AI + EA — Test Suite (v2)" "Cyan"
Write-Host "  Mode:      $Mode"           -ForegroundColor White
Write-Host "  Endpoint:  $AiBase"        -ForegroundColor White
Write-Host "  Analyze:   $AnalyzeUrl"     -ForegroundColor White
Write-Host "  Log file:  $LogFile"        -ForegroundColor White
Write-Host "  Skip EA:   $SkipEA"         -ForegroundColor White
Write-Host "  Started:   $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor White

"=== MPN AI + EA Test v2 ===" | Out-File $LogFile -Encoding utf8
"Mode: $Mode | Endpoint: $AiBase | Started: $(Get-Date)" | Add-Content $LogFile

# ═══════════════════════════════════════════════════════════════
# STEP 0: ตรวจสอบสภาพแวดล้อม
# ═══════════════════════════════════════════════════════════════
Write-Step "Step 0: ตรวจสอบสภาพแวดล้อม"

try {
    $pyVer = & python --version 2>&1
    Write-Info "Python: $pyVer"

    $requiredFiles = @(
        "MPN.py", "MPN_CONFIG.py", "MPN_EA.py",
        "ai_signal_client.py", "ai_context_loader.py", "ai_bridge.py"
    )
    $missing = @()
    foreach ($f in $requiredFiles) {
        if (Test-Path $f) {
            Write-Info "✓ $f"
        } else {
            $missing += $f
            Write-Info "✗ $f (missing)"
        }
    }
    if ($missing.Count -gt 0) {
        Write-Fail "ไม่พบไฟล์: $($missing -join ', ')"
    } else {
        Write-Pass "สภาพแวดล้อมพร้อม (มีไฟล์ครบ $($requiredFiles.Count))"
    }
} catch {
    Write-Fail "Step 0 error: $_"
}

# ═══════════════════════════════════════════════════════════════
# STEP 1: AI Server Health
# ═══════════════════════════════════════════════════════════════
Write-Step "Step 1: AI Server Health — $HealthUrl"

try {
    $r = Invoke-RestMethod -Uri $HealthUrl -Method GET -TimeoutSec 5
    Write-Info "Status:  $($r.status)"
    if ($r.version) { Write-Info "Version: $($r.version)" }
    if ($r.status -eq "ok") {
        Write-Pass "AI Server ตอบสนอง"
    } else {
        Write-Fail "status != ok (ได้: $($r.status))"
    }
} catch {
    Write-Fail "AI Server ไม่ตอบ — เปิด server: python local_ai_server.py"
    Write-Info "Error: $_"
}

# ═══════════════════════════════════════════════════════════════
# STEP 2: /analyze — เคส BUY setup ดี (ควรได้ BUY)
# ═══════════════════════════════════════════════════════════════
Write-Step "Step 2: /analyze — เคส BUY setup ดี"

$payloadBuy = @'
{
  "market": {
    "symbol": "XAUUSD",
    "direction": "BUY",
    "timeframe": "M1",
    "indicators": {
      "rsi": 28.5,
      "macd": 0.00120,
      "macdSignal": 0.00090,
      "ema50": 2650.0,
      "ema200": 2600.0,
      "atr": 5.5,
      "price": 2680.0
    }
  },
  "base_confidence": 65,
  "mpn_analysis": {
    "signal": 1,
    "confidence": 65,
    "htf_trend": "bullish",
    "reasons": ["HTF Bull", "RSI OS", "MACD+"],
    "weighted_score": 55
  },
  "config": {
    "min_confidence": 50,
    "weighted_buy_threshold": 50
  }
}
'@

try {
    $r = Invoke-RestMethod -Uri $AnalyzeUrl -Method POST `
        -ContentType "application/json" -Body $payloadBuy -TimeoutSec 15

    Write-Info "Action:      $($r.action)"
    Write-Info "Confidence:  $($r.confidence)"
    Write-Info "AI action:   $($r.ai_action)"
    Write-Info "AI conf:     $($r.ai_confidence)"
    Write-Info "AI mode:     $($r.ai_mode)"
    if ($r.rule_score)  { Write-Info "Rule score:  $($r.rule_score)" }
    if ($r.ai_score)    { Write-Info "AI score:    $($r.ai_score)" }
    if ($r.elapsed_ms)  { Write-Info "Latency:     $($r.elapsed_ms) ms" }
    if ($r.row_id)      { Write-Info "D1 row_id:   $($r.row_id)" }
    if ($r.context) {
        Write-Info "Context:     has_source=$($r.context.has_source), chars=$($r.context.source_chars)"
    }

    if ($r.votes) {
        Write-Info "Votes:"
        foreach ($v in $r.votes) {
            $model = if ($v.model) { $v.model } else { $v.m }
            $act   = if ($v.action) { $v.action } else { $v.a }
            $conf  = if ($null -ne $v.confidence) { $v.confidence } else { $v.c }
            Write-Host "      • $model → $act ($conf)" -ForegroundColor DarkGray
        }
    }

    if ($r.action) {
        Write-Pass "/analyze ตอบถูกต้อง — action=$($r.action)"
    } else {
        Write-Fail "Response ไม่มี field 'action'"
    }
} catch {
    Write-Fail "/analyze ล้มเหลว — $_"
}

# ═══════════════════════════════════════════════════════════════
# STEP 3: /analyze — เคส indicators สวนทาง (ควรได้ NEUTRAL/HOLD)
# ═══════════════════════════════════════════════════════════════
Write-Step "Step 3: /analyze — เคส indicators สวนทาง"

$payloadReject = @'
{
  "market": {
    "symbol": "XAUUSD",
    "direction": "BUY",
    "timeframe": "M1",
    "indicators": {
      "rsi": 75.0,
      "macd": -0.0005,
      "macdSignal": 0.0002,
      "ema50": 2600.0,
      "ema200": 2650.0,
      "atr": 5.5,
      "price": 2580.0
    }
  },
  "base_confidence": 65,
  "mpn_analysis": {
    "signal": 1,
    "confidence": 55,
    "htf_trend": "bearish",
    "reasons": ["RSI OB", "MACD-"],
    "weighted_score": -20
  },
  "config": {
    "min_confidence": 50
  }
}
'@

try {
    $r = Invoke-RestMethod -Uri $AnalyzeUrl -Method POST `
        -ContentType "application/json" -Body $payloadReject -TimeoutSec 15

    Write-Info "Action:    $($r.action)"
    Write-Info "AI mode:   $($r.ai_mode)"
    Write-Info "AI action: $($r.ai_action)"
    Write-Info "AI conf:   $($r.ai_confidence)"

    # คาดหวัง: ai_mode = ai_rejected หรือ action = HOLD/NEUTRAL
    if ($r.action -eq "BUY" -and $r.ai_mode -ne "ai_rejected") {
        Write-Fail "AI ควร reject แต่กลับ confirm BUY (mode=$($r.ai_mode))"
    } else {
        Write-Pass "AI จัดการ conflict ได้ — action=$($r.action) mode=$($r.ai_mode)"
    }
} catch {
    Write-Fail "/analyze reject-case ล้มเหลว — $_"
}

# ═══════════════════════════════════════════════════════════════
# STEP 4: ai_context_loader.py — โหลด source + config
# ═══════════════════════════════════════════════════════════════
Write-Step "Step 4: ai_context_loader.py"

try {
    $output = & python ai_context_loader.py 2>&1 | Out-String
    Write-Host $output -ForegroundColor DarkGray

    if ($output -match "MPN.*chars" -or $output -match "hash=") {
        Write-Pass "Context loader ทำงาน"
    } else {
        Write-Fail "Output ไม่ตรงตามคาด"
    }
} catch {
    Write-Fail "รัน loader ไม่ได้ — $_"
}

# ═══════════════════════════════════════════════════════════════
# STEP 5: Merge logic (ai_bridge.merge_with_signal)
# ═══════════════════════════════════════════════════════════════
Write-Step "Step 5: Merge logic — ai_bridge.merge_with_signal"

$mergeScript = @'
import sys
try:
    from ai_bridge import merge_with_signal
except ImportError as e:
    print(f"ImportError: {e}")
    sys.exit(1)

cases = [
    ("AI Confirms", "BUY",  65, {"ok": True,  "action": "BUY",     "confidence": 0.75, "reasoning": "strong"}),
    ("AI Rejects",  "BUY",  65, {"ok": True,  "action": "NEUTRAL", "confidence": 0.20, "reasoning": "weak"}),
    ("AI Override", "HOLD",  0, {"ok": True,  "action": "SELL",    "confidence": 0.85, "reasoning": "strong sell"}),
    ("AI Down",     "BUY",  65, {"ok": False, "error": "connection refused"}),
]

print(f"{'Case':<15} {'Decision':<10} {'Conf':<8} {'Mode':<15}")
print("-" * 55)
all_ok = True
for name, dec, conf, ai in cases:
    r = merge_with_signal(dec, conf, ai)
    print(f"{name:<15} {r['decision']:<10} {r['confidence']:<8.1f} {r['mode']:<15}")
    if not r.get("mode"):
        all_ok = False
print("MERGE_OK" if all_ok else "MERGE_FAIL")
'@

$mergeScript | Out-File -Encoding utf8 _tmp_merge_test.py
try {
    $output = & python _tmp_merge_test.py 2>&1 | Out-String
    Write-Host $output -ForegroundColor DarkGray

    if ($output -match "MERGE_OK") {
        Write-Pass "Merge logic ทำงานครบ 4 case"
    } else {
        Write-Fail "Merge output ไม่ครบ"
    }
} catch {
    Write-Fail "รัน merge test ไม่ได้ — $_"
} finally {
    Remove-Item _tmp_merge_test.py -ErrorAction SilentlyContinue
}

# ═══════════════════════════════════════════════════════════════
# STEP 6: End-to-End (จำลอง DataFrame + เรียก AI)
# ═══════════════════════════════════════════════════════════════
Write-Step "Step 6: End-to-End — จำลอง DataFrame + เรียก AI"

$e2eScript = @"
import os
import json
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

MODE = os.getenv('TEST_MODE', 'local')

# เลือก endpoint ตาม mode
try:
    import ai_signal_client
    if MODE == 'production':
        ai_signal_client.AI_ENDPOINT = 'https://api.vihokai.com/analyze'
    else:
        ai_signal_client.AI_ENDPOINT = 'http://localhost:8080/analyze'
except Exception as e:
    print(f'FAIL import ai_signal_client: {e}')
    raise SystemExit(1)

try:
    from ai_signal_client import compute_indicators_from_df
    from ai_context_loader import build_ai_payload
    from ai_bridge import call_ai, merge_with_signal
    from MPN_CONFIG import CONFIG
except ImportError as e:
    print(f'FAIL import: {e}')
    raise SystemExit(1)

# สร้าง DataFrame 300 bars
np.random.seed(42)
n = 300
price = 2680 + np.cumsum(np.random.randn(n) * 0.5)
df = pd.DataFrame({
    'open':   price,
    'high':   price + np.abs(np.random.randn(n) * 0.3),
    'low':    price - np.abs(np.random.randn(n) * 0.3),
    'close':  price + np.random.randn(n) * 0.2,
    'volume': np.random.randint(100, 1000, n),
})
df.index = [datetime.now() - timedelta(minutes=n - i) for i in range(n)]

# คำนวณ indicators
ind = compute_indicators_from_df(df, CONFIG)
print('Indicators:')
for k, v in ind.items():
    print(f'  {k:<12} = {v}')

# สร้าง payload
payload = build_ai_payload(
    symbol='XAUUSD',
    direction='BUY',
    indicators=ind,
    include_source=False,
)
print(f'Payload keys: {list(payload.keys())}')

# เรียก AI
result = call_ai(payload)
print(f'AI result: action={result.get(\"action\")} conf={result.get(\"confidence\", 0):.3f} ok={result.get(\"ok\")}')

if not result.get('ok'):
    print(f'FAIL: {result.get(\"error\")}')
    raise SystemExit(1)

merged = merge_with_signal('BUY', 65.0, result)
print(f'Merged: decision={merged[\"decision\"]} conf={merged[\"confidence\"]:.1f}% mode={merged[\"mode\"]}')
print('E2E_OK')
"@

$e2eScript | Out-File -Encoding utf8 _tmp_e2e_test.py
$env:TEST_MODE = $Mode
try {
    $output = & python _tmp_e2e_test.py 2>&1 | Out-String
    Write-Host $output -ForegroundColor DarkGray

    if ($output -match "E2E_OK") {
        Write-Pass "End-to-End ทำงาน"
    } else {
        Write-Fail "E2E ไม่ผ่าน"
    }
} catch {
    Write-Fail "E2E error — $_"
} finally {
    Remove-Item _tmp_e2e_test.py -ErrorAction SilentlyContinue
}

# ═══════════════════════════════════════════════════════════════
# STEP 7: R2 Source List (เฉพาะ production + ไม่ SkipSource)
# ═══════════════════════════════════════════════════════════════
if ($Mode -eq "production" -and -not $SkipSource) {
    Write-Step "Step 7: R2 Source List — $SourceUrl"
    try {
        $src = Invoke-RestMethod -Uri $SourceUrl -Method GET -TimeoutSec 10
        if ($src.files) {
            Write-Info "Files: $($src.files.Count)"
            foreach ($f in $src.files) {
                Write-Host "      • $($f.key) ($($f.size) bytes)" -ForegroundColor DarkGray
            }
            if ($src.files.Count -gt 0) {
                Write-Pass "R2 source accessible ($($src.files.Count) files)"
            } else {
                Write-Fail "R2 ไม่มีไฟล์ — อัปโหลด source ขึ้น R2"
            }
        } else {
            Write-Fail "Response ไม่มี field 'files'"
        }
    } catch {
        Write-Fail "R2 source list failed — $_"
    }
}

# ═══════════════════════════════════════════════════════════════
# STEP 8: ตรวจสอบ MT5 Terminal
# ═══════════════════════════════════════════════════════════════
if (-not $SkipEA) {
    Write-Step "Step 8: ตรวจสอบ MT5 Terminal"
    $mt5 = Get-Process -Name "terminal64" -ErrorAction SilentlyContinue
    if (-not $mt5) {
        Write-Fail "MT5 Terminal ไม่ได้เปิด — เปิดก่อนรัน EA"
    } else {
        Write-Info "MT5 PID: $($mt5.Id)"
        Write-Info "Started: $($mt5.StartTime)"
        Write-Pass "MT5 ทำงานอยู่"
    }
}

# ═══════════════════════════════════════════════════════════════
# STEP 9: รัน EA 30 วินาที (เฉพาะเมื่อไม่ SkipEA)
# ═══════════════════════════════════════════════════════════════
if (-not $SkipEA) {
    Write-Step "Step 9: รัน MPN_EA.py — ทดสอบ 30 วินาที"

    $eaLog = "ea_test_run.log"
    Remove-Item $eaLog -ErrorAction SilentlyContinue

    Write-Info "กำลังรัน EA 30 วินาที..."

    $job = Start-Job -ScriptBlock {
        param($dir, $log)
        Set-Location $dir
        $env:PYTHONUNBUFFERED = "1"
        & python MPN_EA.py *>&1 | Out-File $log -Encoding utf8
    } -ArgumentList $ScriptDir, $eaLog

    Start-Sleep -Seconds 30
    Stop-Job $job -ErrorAction SilentlyContinue
    Remove-Job $job -Force -ErrorAction SilentlyContinue

    if (-not (Test-Path $eaLog)) {
        Write-Fail "ไม่มี log จาก EA"
    } else {
        $log = Get-Content $eaLog -ErrorAction SilentlyContinue
        if (-not $log) {
            Write-Fail "Log ว่าง"
        } else {
            Write-Info "Log excerpt (AI-related):"
            $log | Select-String -Pattern "AI|MPN|Combined|SIGNAL|Bridge|Client" |
                Select-Object -First 20 |
                ForEach-Object { Write-Host "    $($_.Line)" -ForegroundColor DarkGray }

            $aiEvents = $log | Select-String -Pattern "AI\[|AI CONFIRMS|AI REJECTS|AI WEAK|AI unavailable|AI bridge" |
                Measure-Object

            if ($aiEvents.Count -gt 0) {
                Write-Pass "EA + AI ทำงานร่วมกัน ($($aiEvents.Count) AI events)"
            } else {
                Write-Fail "ไม่เห็น AI log ใน EA output"
            }
        }
    }
}

# ═══════════════════════════════════════════════════════════════
# สรุปผล
# ═══════════════════════════════════════════════════════════════
Write-Banner "📊 สรุปผลการทดสอบ" "Magenta"

$total = $script:Passed + $script:Failed
$passRate = if ($total -gt 0) {
    [math]::Round($script:Passed / $total * 100, 1)
} else { 0 }

Write-Host ""
Write-Host "  Total:    $total"        -ForegroundColor White
Write-Host "  ✅ Pass:  $script:Passed" -ForegroundColor Green
Write-Host "  ❌ Fail:  $script:Failed" -ForegroundColor Red

$rateColor = if ($passRate -ge 80) { "Green" } elseif ($passRate -ge 50) { "Yellow" } else { "Red" }
Write-Host "  Rate:     $passRate%"    -ForegroundColor $rateColor
Write-Host ""

Write-Host "  รายละเอียด:" -ForegroundColor Cyan
$script:Results | Format-Table -AutoSize | Out-String | Write-Host

# บันทึก log
$script:Results | Format-Table -AutoSize | Out-File $LogFile -Append
"" | Add-Content $LogFile
"Summary: Total=$total Pass=$script:Passed Fail=$script:Failed Rate=$passRate%" | Add-Content $LogFile

Write-Info "Log saved: $LogFile"

# Exit code
Write-Host ""
if ($script:Failed -gt 0) {
    Write-Host "  ⚠️  มีข้อผิดพลาด $($script:Failed) รายการ — ตรวจสอบ log" -ForegroundColor Yellow
    exit 1
} else {
    Write-Host "  🎉 ทดสอบผ่านทั้งหมด!" -ForegroundColor Green
    exit 0
}