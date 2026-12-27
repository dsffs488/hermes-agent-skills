# Proves the OSD actually becomes a VISIBLE top-level window (no eyes needed).
# Fires a label into $cfg.osdReq, then EnumWindows-polls for a visible WindowsForms window of
# the OSD's size and prints its exstyle -- expect WS_EX_NOACTIVATE (0x8000000) so the popup
# never steals focus. Usage: powershell -File probe-osd-window.ps1
# Prove the tray's warm OSD window actually becomes a VISIBLE top-level window on a request.
# (The tray only logs "request handled"; that does not prove the form was painted.)
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class WEnum {
  public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern bool EnumWindows(EnumWindowsProc cb, IntPtr p);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr h, int i);
  public struct RECT { public int L, T, R, B; }
  public static string Dump() {
    var sb = new StringBuilder();
    EnumWindows(delegate(IntPtr h, IntPtr l) {
      if (!IsWindowVisible(h)) return true;
      var c = new StringBuilder(256); GetClassName(h, c, 256);
      string cls = c.ToString();
      if (cls.IndexOf("WindowsForms", StringComparison.OrdinalIgnoreCase) < 0) return true;
      var t = new StringBuilder(256); GetWindowText(h, t, 256);
      RECT r; GetWindowRect(h, out r);
      int ex = GetWindowLong(h, -20); // GWL_EXSTYLE
      sb.AppendLine("hwnd=" + h + " class=" + cls + " title='" + t + "' rect=" + r.L + "," + r.T + " size=" + (r.R - r.L) + "x" + (r.B - r.T) + " exstyle=0x" + ex.ToString("X"));
      return true;
    }, IntPtr.Zero);
    return sb.ToString();
  }
}
'@

$dst = Join-Path $env:LOCALAPPDATA 'GhostDeckFnF7'
$req = Join-Path $dst 'osd_request.txt'

Write-Output 'baseline (no request pending):'
$b = [WEnum]::Dump()
if ($b) { Write-Output $b } else { Write-Output '  (no visible WinForms window)' }

# fire a request, then poll hard for a visible OSD window
Set-Content -Path $req -Value 'Silent' -Encoding ASCII
$seen = $null
$t0 = Get-Date
for ($i = 0; $i -lt 25; $i++) {
  Start-Sleep -Milliseconds 80
  $d = [WEnum]::Dump()
  if ($d -and $d -match 'size=4(3[0-9]|4[0-9])x1(4[0-9]|5[0-9])') { $seen = $d; Write-Output ('VISIBLE after ' + [math]::Round(((Get-Date) - $t0).TotalMilliseconds) + ' ms'); Write-Output $d; break }
}
if (-not $seen) { Write-Output 'NO OSD WINDOW FOUND within 2s'; $d = [WEnum]::Dump(); if ($d) { Write-Output $d } }

Start-Sleep -Seconds 2
Write-Output 'after fade (should be gone):'
$d = [WEnum]::Dump()
if ($d) { Write-Output $d } else { Write-Output '  (no visible WinForms window -> hidden correctly)' }
Write-Output '--- tray.log ---'
Get-Content (Join-Path $dst 'tray.log') -Tail 3