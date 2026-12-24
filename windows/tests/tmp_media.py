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
    own = Path("C:/Mis películas")
    for p in ("Suelta.mp4", "Acción/Rambo (1982)/Rambo.mp4", "Acción/Años 80/Saga/Parte 1/Uno.mkv", "Comedia/Con espacios y ñ/película.mp4", "Drama/Otra/película.mp4"):
        (own / p).parent.mkdir(parents=True, exist_ok=True); shutil.copy(src, own / p)
    (own / "Acción/Rambo (1982)/Rambo.srt").write_text("x"); (own / "Acción/Rambo (1982)/info.nfo").write_text("x")
    subprocess.run([str(APP / "ffmpeg/bin/ffmpeg.exe"), "-v", "error", "-y", "-i", src, "-frames:v", "1", str(own / "Acción/Rambo (1982)/poster.jpg")], check=True)
    # 1: drop the whole folder in movies
    shutil.copytree(own, MEDIA / "movies" / own.name); say("copied tree")
    # 2: junction to another disk, no copy
    disk = Path("D:/Peliculas"); 
    for p in ("Terror/Alien/Alien.mp4", "Terror/Drácula 1931/Drácula.mp4"):
        (disk / p).parent.mkdir(parents=True, exist_ok=True); shutil.copy(src, disk / p)
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(MEDIA / "movies" / "Disco D"), str(disk)], capture_output=True, text=True, errors="replace"); say("mklink", r.returncode, r.stdout, r.stderr)
    for _ in range(80):
        a = assets()
        if len(a) >= 8 and all(x["status"] == 1 for x in a): break
        time.sleep(3)
    say("online", len(assets())); table()
    # proxies
    def proxied(i):
        r = urllib.request.Request(f"{URL}/proxy/{i}", headers={"Authorization": f"Bearer {token}", "Range": "bytes=0-10"})
        try:
            with urllib.request.urlopen(r) as f: return f.status in (200, 206)
        except Exception: return False
    vids = [x for x in assets() if not x["path"].endswith("jpg")]
    for _ in range(60):
        n = sum(proxied(x["id"]) for x in vids)
        if n == len(vids): break
        time.sleep(3)
    say("proxies", n, "of", len(vids))
    # 3: rename a folder
    os.rename(MEDIA / "movies" / own.name / "Drama", MEDIA / "movies" / own.name / "Dramas"); time.sleep(30); say("after rename"); table()
    # 4: remove the link: the originals stay
    r = subprocess.run(["cmd", "/c", "rmdir", str(MEDIA / "movies" / "Disco D")], capture_output=True, text=True); say("rmdir link", r.returncode, "original kept", (disk / "Terror/Alien/Alien.mp4").exists())
    time.sleep(20); table()
except BaseException as e:
    import traceback; say(traceback.format_exc())
    for log in Path("C:/Nebula/logs").glob("*.log"): say(log.name, log.read_text("utf-8", "replace")[-1500:])
text = "\n".join(lines).replace("%", "%25").replace("\r", "").replace("\n", "%0A")
print("::notice title=media::" + text.encode("utf-8").decode("utf-8"))
