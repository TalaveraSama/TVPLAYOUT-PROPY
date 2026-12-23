param([string] $Setup, [string] $Out)
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
Add-Type @"
using System; using System.Text; using System.Runtime.InteropServices;
public class W {
public delegate bool P(IntPtr h, IntPtr l);
[DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr h, P p, IntPtr l);
[DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
[DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
[DllImport("user32.dll")] public static extern IntPtr PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
public static string Click(IntPtr top, string text) {
  string seen = ""; bool done = false;
  EnumChildWindows(top, (h, l) => { var s = new StringBuilder(300); GetWindowText(h, s, 300);
    if (!IsWindowVisible(h)) return true;
    string t = s.ToString().Replace("&", ""); if (t != "") seen += "[" + t + "]";
    if (!done && t == text) { PostMessage(h, 0xF5, IntPtr.Zero, IntPtr.Zero); done = true; }
    return true; }, IntPtr.Zero);
  return (done ? "clicked " : "NOT FOUND ") + text + " in " + seen; } }
"@
New-Item -ItemType Directory -Force $Out | Out-Null
function Shot($name) {
  $r = [Windows.Forms.Screen]::PrimaryScreen.Bounds
  $b = New-Object Drawing.Bitmap $r.Width, $r.Height
  [Drawing.Graphics]::FromImage($b).CopyFromScreen(0, 0, 0, 0, $b.Size)
  $b.Save("$Out\$name.png"); "shot $name $($r.Width)x$($r.Height)"
}
function Top { Get-Process | Where-Object { $_.MainWindowTitle -like "Instalar*" } | Select-Object -First 1 }
Start-Process $Setup
Start-Sleep 12
$steps = "Acepto el acuerdo", "Siguiente", "Siguiente", "Siguiente", "Siguiente", "Instalar", "WAIT", "Finalizar"
$i = 0
foreach ($s in $steps) {
  $i++
  try {
    if ($s -eq "WAIT") {
      foreach ($n in 1..60) { Start-Sleep 3; $x = [W]::Click((Top).MainWindowHandle, "nothing"); if ($x -like "*Finalizar*") { break } }
      $x
    } else {
      $top = Top; if (-not $top) { "no wizard"; break }
      [W]::SetForegroundWindow($top.MainWindowHandle) | Out-Null
      [W]::Click($top.MainWindowHandle, $s)
    }
    Start-Sleep 3
    Shot "w$i"
  } catch { "$s : $_" }
}
Start-Sleep 60
Shot "w9"
Get-Process | Where-Object MainWindowTitle | ForEach-Object { "$($_.ProcessName): $($_.MainWindowTitle)" }
& "$env:ProgramFiles\Nebula\python\python.exe" "$env:ProgramFiles\Nebula\launcher\nebula_launcher.py" status
Get-Content "$env:ProgramFiles\Nebula\data-dir.txt"
exit 0
