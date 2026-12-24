import json, os, shutil, subprocess, time, urllib.request
from pathlib import Path
APP = Path(os.environ["ProgramFiles"]) / "Nebula"
PY, LAUNCH = str(APP / "python/python.exe"), str(APP / "launcher/nebula_launcher.py")
MEDIA = Path("C:/Nebula/storages/nebula_01/media.dir")
URL = "http://127.0.0.1:4455"
T0 = time.time()
lines = []
def say(*a):
    text = f"{time.time()-T0:.0f}s " + " ".join(str(x) for x in a)
    print(text, flush=True); lines.append(text)
token = ""
def api(path, data=None):
    h = {"Content-Type": "application/json"} | ({"Authorization": f"Bearer {token}"} if token else {})
    r = urllib.request.Request(URL + path, headers=h, data=None if data is None else json.dumps(data).encode())
    with urllib.request.urlopen(r, timeout=30) as f: return json.loads(f.read())
def assets(): return api("/api/v2/assets?limit=100")["items"]
def table(): 
    for a in sorted(assets(), key=lambda a: a["path"]): say(a["id"], a["status"], repr(a["title"]), a["path"], a.get("duration"))
try:
    subprocess.Popen([str(APP / "python/pythonw.exe"), LAUNCH, "start", "--background"])
    for _ in range(90):
        if subprocess.run([PY, LAUNCH, "status"], capture_output=True).returncode == 0: break
        time.sleep(2)
    else: raise SystemExit("not ready")
    say("ready")
    token = api("/api/login", {"username": "admin", "password": "nebula"})["access_token"]
    src = "C:/src.mp4"
    subprocess.run([str(APP / "ffmpeg/bin/ffmpeg.exe"), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=640x360:d=6:r=25", "-f", "lavfi", "-i", "sine=d=6", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac", src], check=True)
    SHARE = Path("D:/Compartida")
    for p in ("Suelta.mp4", "Acción/Rambo (1982)/Rambo.mp4", "Acción/Años 80/Saga/Parte 1/Uno.mkv", "Comedia/Con espacios y ñ/película.mp4"):
        (SHARE / p).parent.mkdir(parents=True, exist_ok=True); shutil.copy(src, SHARE / p)
    def ps(c):
        r = subprocess.run(["powershell", "-NoProfile", "-Command", c], capture_output=True, text=True, errors="replace"); say("PS", c[:70], r.returncode, r.stdout.strip()[:300], r.stderr.strip()[:400])
    me = subprocess.run(["whoami"], capture_output=True, text=True).stdout.strip()
    ps(f"New-SmbShare -Name Peliculas -Path D:\\Compartida -ReadAccess '{me}' | Out-Null")
    unc = r"\\localhost\Peliculas"
    try: Path(unc, "x.txt").write_text("x"); say("SHARE IS WRITABLE")
    except OSError as e: say("share is read only:", e)
    before = sorted(str(p) for p in SHARE.rglob("*"))
    link = MEDIA / "movies" / "Red"
    r = subprocess.run(f'cmd /c mklink /D "{link}" "{unc}"', capture_output=True, text=True, errors="replace"); say("mklink", r.returncode, r.stdout.strip(), r.stderr.strip())
    def settle(n, limit=100):
        t = time.time()
        while time.time() - t < limit:
            a = assets()
            if sum(x["status"] == 1 for x in a) >= n: return True
            time.sleep(2)
        return False
    say("online", settle(4)); table()
    def proxied(i):
        r = urllib.request.Request(f"{URL}/proxy/{i}", headers={"Authorization": f"Bearer {token}", "Range": "bytes=0-10"})
        try:
            with urllib.request.urlopen(r) as f: return f.status in (200, 206)
        except Exception: return False
    for _ in range(40):
        n = sum(proxied(x["id"]) for x in assets())
        if n == 4: break
        time.sleep(3)
    say("proxies", n); say("share untouched", before == sorted(str(p) for p in SHARE.rglob("*")))
    # playout
    import sys, re
    sys.argv = ["smoke.py", str(APP), "C:/Nebula"]; sys.path.insert(0, "windows/tests"); import smoke
    smoke.token = token
    api("/api/services", {"start": 5, "auto": 5}); caspar = smoke.FakeCaspar()
    smoke.wait("caspar", lambda: caspar.connected and smoke.port_open(42101)); 
    a = next(x for x in assets() if x["title"] == "Rambo"); noon = time.time() // 86400 * 86400 + 12 * 3600; date = time.strftime("%Y-%m-%d", time.gmtime(noon))
    api("/api/scheduler", {"id_channel": 1, "date": date, "events": [{"start": int(noon), "id_asset": a["id"]}]})
    rows = api("/api/rundown", {"id_channel": 1, "date": date})["rows"]
    item = next(r for r in rows if r["type"] == "item" and r["id_asset"] == a["id"])
    api("/api/playout", {"id_channel": 1, "action": "cue", "payload": {"id_item": item["id"]}}); api("/api/playout", {"id_channel": 1, "action": "take", "payload": {}})
    say("caspar", caspar.commands)
    # new file in the share
    shutil.copy(src, SHARE / "Nueva.mp4"); say("new file seen", settle(5))
    # network down
    ps("Remove-SmbShare -Name Peliculas -Force"); ps("Get-SmbSession | Close-SmbSession -Force")
    shutil.copy(src, MEDIA / "fill" / "Local.mp4"); shutil.copy(src, MEDIA / "movies" / "Alocal.mp4"); shutil.copy(src, MEDIA / "movies" / "Zlocal.mp4")
    say("link reachable", os.path.isdir(link))
    for _ in range(4): time.sleep(20); table(); say("services", [(x["name"], x["status"]) for x in api("/api/services", {})["services"]])
    ps(f"New-SmbShare -Name Peliculas -Path D:\\Compartida -ReadAccess '{me}' | Out-Null")
    say("back online", settle(8, 150)); table(); say("services", [(x["name"], x["status"]) for x in api("/api/services", {})["services"]])
    r = subprocess.run(f'cmd /c rmdir "{link}"', capture_output=True, text=True); say("rmdir", r.returncode, "original kept", (SHARE / "Suelta.mp4").exists())
    for log in Path("C:/Nebula/logs").glob("*.log"):
        t = log.read_text("utf-8", "replace"); i = [l for l in t.splitlines() if re.search("rror|WARN|raceback|xception|rash|offline", l)]
        say("LOG", log.name, len(t)); [say("   ", l[:220]) for l in i[:25]]
except BaseException as e:
    import traceback; say(traceback.format_exc())
    for log in Path("C:/Nebula/logs").glob("*.log"): say(log.name, log.read_text("utf-8", "replace")[-1500:])
text = "\n".join(lines).replace("%", "%25").replace("\r", "").replace("\n", "%0A")
print("::notice title=media::" + text.encode("utf-8").decode("utf-8"))
