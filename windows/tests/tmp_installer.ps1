# Installs, uses, updates and uninstalls Nebula. Needs an administrator, and a
# computer where Nebula isn't installed: the tests of GitHub Actions run it.
param(
    [Parameter(Mandatory)] [string] $Setup,
    [Parameter(Mandatory)] [string] $Data
)
$ErrorActionPreference = "Stop"
$App = "$env:ProgramFiles\Nebula"
$Python = "$App\python\python.exe"
$Launcher = "$App\launcher\nebula_launcher.py"
$Smoke = "$PSScriptRoot\smoke.py"

function Step([string] $Text) { Write-Output "##### $Text" }

function Install([string[]] $Options) {
    $log = "$env:TEMP\nebula-setup.log"
    $arguments = @("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/LOG=`"$log`"") + $Options
    $process = Start-Process $Setup -ArgumentList $arguments -PassThru -Wait
    if ($process.ExitCode -ne 0) {
        Get-Content $log -Tail 40
        throw "The installer ended with $($process.ExitCode)"
    }
}

function Wait-Ready {
    foreach ($i in 1..90) {
        & $Python $Launcher status | Out-Null
        if ($LASTEXITCODE -eq 0) { return }
        Start-Sleep 2
    }
    & $Python $Launcher status
    Get-ChildItem "$Data\logs\*.log" | ForEach-Object { "== $_"; Get-Content $_ -Tail 40 }
    throw "Nebula isn't ready"
}

Step "Install"
Install @("/DATADIR=`"$Data`"", "/TASKS=desktopicon,firewall")
if ((Get-Content "$App\data-dir.txt" -Encoding utf8) -ne $Data) { throw "Wrong data-dir.txt" }
if (-not (Test-Path "$env:PUBLIC\Desktop\Nebula.lnk")) { throw "No shortcut" }

Step "Smoke test, as administrator"
& $Python $Smoke $App "$env:TEMP\smoke admin ñ\data"
if ($LASTEXITCODE -ne 0) { throw "The smoke test failed" }

Step "Smoke test, as a user without privileges"
$password = "Nb-$([guid]::NewGuid())"
$secure = ConvertTo-SecureString $password -AsPlainText -Force
New-LocalUser operador -Password $secure | Out-Null
Add-LocalGroupMember -SID S-1-5-32-545 -Member operador -ErrorAction SilentlyContinue
$credential = [pscredential]::new("$env:COMPUTERNAME\operador", $secure)
$work = "C:\operador"
New-Item -ItemType Directory $work | Out-Null
icacls $work /grant "operador:(OI)(CI)M" | Out-Null
Copy-Item $Smoke $work
$process = Start-Process $Python -Credential $credential -WorkingDirectory $work -PassThru -Wait `
    -ArgumentList "$work\smoke.py", "`"$App`"", "$work\data" `
    -RedirectStandardOutput "$work\out.log" -RedirectStandardError "$work\err.log"
Get-Content "$work\out.log", "$work\err.log" -Encoding utf8
if ($process.ExitCode -ne 0) { throw "The smoke test failed" }

Step "The window"
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut("$env:PUBLIC\Desktop\Nebula.lnk")
Start-Process $shortcut.TargetPath -ArgumentList $shortcut.Arguments
Wait-Ready
if (-not (Test-Path "$Data\postgres\PG_VERSION")) { throw "The data isn't in $Data" }
$window = Get-Process pythonw | Where-Object MainWindowTitle -like "Nebula *"
if (-not $window) { throw "There is no window" }
$keep = $Setup
. "$PSScriptRoot\tmp_shots.ps1" -Setup "" -Out "C:\shots"
$Setup = $keep
Start-Sleep 3
Shot $window.MainWindowHandle "window"
Start-Process "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" -Wait -ArgumentList "--headless=new","--disable-gpu","--window-size=1000,650","--virtual-time-budget=8000","--screenshot=C:\shots\web.png","http://localhost:4455/"

Step "Update while it runs"
Set-Content "$Data\settings\mine.txt" "mine"
Set-Content "$App\server\old.txt" "old"
Install @()
if (Get-Process pythonw -ErrorAction SilentlyContinue) { throw "It wasn't stopped" }
if (Test-Path "$App\server\old.txt") { throw "Files of the previous version are left" }
if (-not (Test-Path "$Data\settings\mine.txt")) { throw "The data was touched" }
if ((Get-Content "$App\data-dir.txt" -Encoding utf8) -ne $Data) { throw "It forgot the data directory" }
Start-Process $shortcut.TargetPath -ArgumentList "$($shortcut.Arguments) --background"
Wait-Ready

Step "Uninstall while it runs"
Start-Process "$App\unins000.exe" -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES" -Wait
foreach ($i in 1..30) { if (Test-Path $App) { Start-Sleep 1 } }
if (Test-Path $App) { Get-ChildItem $App -Recurse | Select-Object -First 20; throw "Files are left" }
if (-not (Test-Path "$Data\postgres\PG_VERSION")) { throw "The data was deleted" }
if (Get-Process postgres, redis-server, pythonw -ErrorAction SilentlyContinue) { throw "Something still runs" }

Step "ALL OK"
exit 0
