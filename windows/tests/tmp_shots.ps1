param([string] $Setup, [string] $Out)
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
Add-Type @"
using System; using System.Runtime.InteropServices;
public class W { [StructLayout(LayoutKind.Sequential)] public struct R { public int L,T,Ri,B; }
[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out R r);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h); }
"@
New-Item -ItemType Directory -Force $Out | Out-Null
function Shot($handle, $name) {
  [W]::SetForegroundWindow($handle) | Out-Null; Start-Sleep 1
  $r = New-Object W+R; [W]::GetWindowRect($handle, [ref]$r) | Out-Null
  $w = $r.Ri - $r.L; $h = $r.B - $r.T
  $b = New-Object Drawing.Bitmap $w, $h
  $g = [Drawing.Graphics]::FromImage($b); $g.CopyFromScreen($r.L, $r.T, 0, 0, $b.Size)
  $b.Save("$Out\$name.png"); "$name ${w}x${h}"
}
function Win($pattern) { Get-Process | Where-Object { $_.MainWindowTitle -like $pattern } | Select-Object -First 1 }
if (-not $Setup) { return }
$p = Start-Process $Setup -PassThru
Start-Sleep 12
$keys = @("", "%c%s", "%s", "%s", "%s")
for ($i = 0; $i -lt $keys.Count; $i++) {
  $win = Win "Instalar*"; if (-not $win) { "no wizard"; Get-Process | ? MainWindowTitle | % { $_.MainWindowTitle }; break }
  if ($keys[$i]) { [W]::SetForegroundWindow($win.MainWindowHandle) | Out-Null; [Windows.Forms.SendKeys]::SendWait($keys[$i]); Start-Sleep 2 }
  Shot $win.MainWindowHandle "wizard$i"
}
Get-Process | Where-Object { $_.MainWindowTitle -like "Instalar*" -or $_.Path -like "*Nebula*Setup*" } | Stop-Process -Force
