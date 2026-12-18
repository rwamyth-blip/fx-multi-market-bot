//+------------------------------------------------------------------+
//|                  BluesigmaEA.mq5                                 |
//|           MarketPulse Nexus / FX5 Python EA Launcher            |
//|           Direct cmd.exe call (no .bat file needed)            |
//+------------------------------------------------------------------+
#property copyright "MarketPulse Nexus EA Launcher v1.1"
#property version   "1.10"
#property strict

//+------------------------------------------------------------------+
//| Import WinAPI functions (ใช้ ShellExecuteW และ WinExec)          |
//+------------------------------------------------------------------+
#import "kernel32.dll"
   int GetFileAttributesW(string lpFileName);
   int GetLastError();
   int WinExec(string lpCmdLine, int nCmdShow);
   int GetEnvironmentVariableW(string lpName, ushort &lpBuffer[], int nSize);
#import

#import "shell32.dll"
   int ShellExecuteW(int hwnd, string lpOperation, string lpFile, string lpParameters, string lpDirectory, int nShowCmd);
#import

#import "user32.dll"
   int FindWindowW(string lpClassName, string lpWindowName);
   int IsWindow(int hWnd);
#import

//+------------------------------------------------------------------+
//| Input parameters (ตั้งตามของคุณ)                                 |
//+------------------------------------------------------------------+
input string   PythonPath  = "";              // "" = ใช้ python.exe จาก PATH
input string   ScriptPath  = "MPN_EA.py";     // ชื่อไฟล์หลักของบอท
input string   WorkingDir  = "";              // "" = อ่านจาก env MPN_DIR
input bool     ShowConsole = true;
input bool     AutoRestart = true;
input int      CheckInterval = 15;

//+------------------------------------------------------------------+
bool   isRunning = false;
string workDir = "";
string scriptFullPath = "";
string pythonExe = "";
string windowTitle = "MPN EA Terminal";

//+------------------------------------------------------------------+
//| ตรวจสอบไฟล์ด้วย GetFileAttributesW (Unicode)                    |
//+------------------------------------------------------------------+
bool FileExistsW(string filename)
{
   int attr = GetFileAttributesW(filename);
   if(attr != -1 && (attr & 0x10) == 0)
      return true;
   return false;
}

//+------------------------------------------------------------------+
//| รวม path กับชื่อไฟล์                                              |
//+------------------------------------------------------------------+
string CombinePath(string dir, string file)
{
   if(dir == "")
      return file;
   int len = StringLen(dir);
   if(StringSubstr(dir, len-1, 1) != "\\")
      dir = dir + "\\";
   return dir + file;
}

//+------------------------------------------------------------------+
//| อ่าน environment variable (Unicode)                              |
//+------------------------------------------------------------------+
string GetEnvVar(string name)
{
   ushort buf[2048];
   int n = GetEnvironmentVariableW(name, buf, 2048);
   if(n <= 0)
      return "";
   return ShortArrayToString(buf, 0, (uint)n);
}

//+------------------------------------------------------------------+
int OnInit()
{
   Print("BluesigmaEA launcher v1.10: Initializing...");
   Print("📌 Make sure: Allow DLL imports = ON, MT5 Run as Admin");

   pythonExe = PythonPath;
   if(pythonExe == "" || pythonExe == "python")
      pythonExe = "python.exe";

   workDir = WorkingDir;
   if(workDir == "")
      workDir = GetEnvVar("MPN_DIR");
   if(workDir == "")
      workDir = GetEnvVar("FX5_DIR");
   if(workDir == "")
   {
      Print("❌ WorkingDir is empty and MPN_DIR/FX5_DIR is not set.");
      Print("   Set the MPN_DIR (or FX5_DIR) environment variable to the folder that contains ", ScriptPath);
      Print("   (or fill the WorkingDir input with that absolute path).");
      return INIT_FAILED;
   }

   scriptFullPath = CombinePath(workDir, ScriptPath);

   Print("Python: ", pythonExe);
   Print("Working dir: ", workDir);
   Print("Script: ", scriptFullPath);

   // python.exe แบบไม่มี path จะถูกหาใน PATH จึงตรวจไฟล์เฉพาะเมื่อระบุ absolute path
   if(StringFind(pythonExe, "\\") >= 0 && !FileExistsW(pythonExe))
   {
      Print("⚠️ Python executable not found: ", pythonExe);
      Print("   Will still try to run (may work).");
   }
   else
   {
      Print("✅ Python exists (or resolved from PATH).");
   }
   
   if(!FileExistsW(scriptFullPath))
   {
      Print("❌ Script not found: ", scriptFullPath);
      Print("   Please check MPN_DIR / WorkingDir and ScriptPath.");
      return INIT_FAILED;
   }
   Print("✅ Script exists.");
   
   StartPythonEA();
   EventSetTimer(CheckInterval > 0 ? CheckInterval : 15);
   Print("✅ MPN Launcher ready. Press R to restart, S for status.");
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   isRunning = false;
   EventKillTimer();
}

//+------------------------------------------------------------------+
//| ตรวจว่าหน้าต่าง console ของ Python ยังเปิดอยู่จริงหรือไม่         |
//| (รองรับทั้ง classic console และ Windows Terminal)               |
//+------------------------------------------------------------------+
bool IsLauncherWindowAlive()
{
   int hWnd = FindWindowW("ConsoleWindowClass", windowTitle);
   if(hWnd == 0)
      hWnd = FindWindowW("CASCADIA_HOSTING_WINDOW_CLASS", windowTitle);
   return (hWnd != 0 && IsWindow(hWnd) != 0);
}

//+------------------------------------------------------------------+
void OnTimer()
{
   if(!AutoRestart) return;
   if(isRunning && !IsLauncherWindowAlive())
   {
      Print("⚠️ Python EA window not found - process may have stopped.");
      isRunning = false;
   }
   if(!isRunning)
   {
      Print("⚠️ EA stopped. Restarting...");
      StartPythonEA();
   }
}

//+------------------------------------------------------------------+
//| เริ่มรัน Python EA (ใช้ ShellExecuteW + cmd.exe /c start)        |
//+------------------------------------------------------------------+
void StartPythonEA()
{
   if(isRunning) { Print("⚠️ Already running."); return; }
   
   // สร้างคำสั่ง: cmd.exe /c start "title" python.exe -u "script.py"
   // -u = unbuffered log เพื่อให้เห็น output ในหน้าต่าง console ทันที
   string minFlag = ShowConsole ? "" : "/MIN ";
   string cmdLine = "/c start \"" + windowTitle + "\" " + minFlag +
                    "\"" + pythonExe + "\" -u \"" + scriptFullPath + "\"";
   Print("🚀 Launching: cmd.exe ", cmdLine);
   
   int showCmd = ShowConsole ? 1 : 0;
   
   // 1. ลองใช้ ShellExecuteW (Unicode)
   int result = ShellExecuteW(0, "open", "cmd.exe", cmdLine, workDir, showCmd);
   Print("ShellExecuteW returned: ", result);
   
   if(result > 32)
   {
      Print("✅ Launched via ShellExecuteW (handle: ", result, ")");
      isRunning = true;
      return;
   }
   
   // 2. ถ้า ShellExecuteW ล้มเหลว ลองใช้ WinExec
   Print("⚠️ ShellExecuteW failed, trying WinExec...");
   string fullCmd = "cmd.exe " + cmdLine;
   int result2 = WinExec(fullCmd, showCmd);
   Print("WinExec returned: ", result2);
   
   if(result2 > 31)
   {
      Print("✅ Launched via WinExec (handle: ", result2, ")");
      isRunning = true;
      return;
   }
   
   // 3. ถ้ายังล้มเหลว แจ้งให้ตรวจสอบ
   Print("❌ All launch attempts failed.");
   Print("   Please check:");
   Print("   1. Allow DLL imports is ON");
   Print("   2. MT5 is running as Administrator");
   Print("   3. Python path is correct: ", pythonExe);
   Print("   4. Working directory exists: ", workDir);
   isRunning = false;
}

//+------------------------------------------------------------------+
void OnChartEvent(const int id, const long &lparam, const double &dparam, const string &sparam)
{
   if(id == CHARTEVENT_KEYDOWN)
   {
      if(lparam == 82) // R
      {
         Print("🔄 Restart triggered");
         isRunning = false;
         Sleep(500);
         StartPythonEA();
      }
      if(lparam == 83) // S
      {
         bool alive = IsLauncherWindowAlive();
         Print("📊 Status: ", (isRunning && alive) ? "✅ Running" : "❌ Stopped",
               " (windowTitle=", windowTitle, ")");
      }
   }
}
//+------------------------------------------------------------------+