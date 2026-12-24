import base64, json, os, re, shutil, socket, subprocess, sys, threading, time, traceback, urllib.request, zipfile
from pathlib import Path
APP = Path(os.environ["ProgramFiles"]) / "Nebula"
PY, LAUNCH = str(APP / "python/python.exe"), str(APP / "launcher/nebula_launcher.py")
FF = str(APP / "ffmpeg/bin/ffmpeg.exe"); FP = str(APP / "ffmpeg/bin/ffprobe.exe")
MEDIA = Path("C:/Nebula/storages/nebula_01/media.dir"); URL = "http://127.0.0.1:4455"; CC = Path("C:/caspar")
T0 = time.time(); lines = []; token = ""
def say(*a):
    text = f"{time.time()-T0:.0f}s " + " ".join(str(x) for x in a); print(text, flush=True); lines.append(text)
def notice(title, text):
    body = {"name": "tmp-" + title, "head_sha": os.environ["GITHUB_SHA"], "status": "completed", "conclusion": "neutral", "output": {"title": title, "summary": "tmp", "text": text[-60000:]}}
    r = subprocess.run(["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/check-runs", "--input", "-"], input=json.dumps(body).encode(), capture_output=True); print(title, r.returncode, r.stderr[:300])
def api(path, data=None):
    h = {"Content-Type": "application/json"} | ({"Authorization": f"Bearer {token}"} if token else {})
    r = urllib.request.Request(URL + path, headers=h, data=None if data is None else json.dumps(data).encode())
    try:
        with urllib.request.urlopen(r, timeout=30) as f: b = f.read(); return json.loads(b) if b else None
    except urllib.error.HTTPError as e: raise RuntimeError(f"{path} {e.code} {e.read()[:400]}")
def assets(): return api("/api/v2/assets?limit=100")["items"]
def amcp(cmd, wait=1.0):
    with socket.create_connection(("127.0.0.1", 5250), 5) as s:
        s.sendall(cmd.encode() + b"\r\n"); s.settimeout(wait); out = b""
        try:
            while True:
                d = s.recv(65536)
                if not d: break
                out += d
        except TimeoutError: pass
    return out.decode("utf-8", "replace").strip()
def run(*c, **k): return subprocess.run([str(x) for x in c], capture_output=True, text=True, encoding="utf-8", errors="replace", **k)
CONFIG = """<?xml version="1.0" encoding="utf-8"?>
<configuration>
    <paths>
        <media-path>C:/Nebula/storages/nebula_01/media.dir/</media-path>
        <log-path disable="false">log/</log-path>
        <data-path>data/</data-path>
        <template-path>template/</template-path>
    </paths>
    <lock-clear-phrase>secret</lock-clear-phrase>
    <channels>
        <channel>
            <video-mode>MODE</video-mode>
            <consumers>
                <ndi>
                    <name>Nebula</name>
                </ndi>
                <ffmpeg>
                    <path>udp://127.0.0.1:9710?pkt_size=1316</path>
                    <args>-format mpegts -codec:v libx264 -preset:v veryfast -tune:v zerolatency -b:v 8000k -g:v 25 -filter:v format=yuv420p -codec:a aac -b:a 192k -filter:a pan=stereo|c0=c0|c1=c1</args>
                </ffmpeg>
            </consumers>
        </channel>
        <channel>
            <video-mode>720p2500</video-mode>
        </channel>
    </channels>
    <controllers>
        <tcp>
            <port>5250</port>
            <protocol>AMCP</protocol>
        </tcp>
    </controllers>
    <osc>
        <predefined-clients>
            <predefined-client>
                <address>127.0.0.1</address>
                <port>5253</port>
            </predefined-client>
        </predefined-clients>
    </osc>
</configuration>
"""
def grab(url, name, secs=4):
    out = Path(f"C:/{name}.ts"); out.unlink(missing_ok=True)
    r = run(FF, "-v", "error", "-y", "-i", url, "-t", secs, "-c", "copy", out, timeout=40)
    if not out.exists(): return f"nothing: {r.stderr[-300:]}"
    p = run(FP, "-v", "error", "-count_frames", "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_read_frames,channels", "-of", "csv=p=0", out).stdout.replace("\n", " | ")
    v = run(FF, "-i", out, "-af", "volumedetect", "-vn", "-f", "null", "-").stderr; vol = re.search(r"mean_volume: (.*)", v)
    run(FF, "-v", "error", "-y", "-ss", 1, "-i", out, "-frames:v", 1, "-vf", "scale=480:-1", f"C:/{name}.jpg")
    return f"{p} volume {vol and vol[1]}"
try:
    say(run("powershell", "-c", "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).Caption").stdout.split("\n"))
    # CasparCG + software OpenGL + NDI
    top = [p for p in Path("C:/cc").rglob("casparcg.exe")][0].parent; shutil.move(str(top), CC); say("caspar", sorted(p.name for p in CC.iterdir())[:60])
    mode = os.environ.get("MODE", "1080p2500"); (CC / "casparcg.config").write_text(CONFIG.replace("MODE", mode), "utf-8")
    say("NDI env", {k: v for k, v in os.environ.items() if "NDI" in k}, run("powershell", "-c", "[Environment]::GetEnvironmentVariable('NDI_RUNTIME_DIR_V6','Machine')").stdout.strip())
    ctl = APP / "worker/services/play/casparcg/caspar_controller.py"; shutil.copy("windows/tests/tmp_controller.txt", ctl)
    for c in (ctl.parent / "__pycache__").glob("caspar_controller*"): c.unlink()
    subprocess.Popen([str(APP / "python/pythonw.exe"), LAUNCH, "start", "--background"])
    for _ in range(90):
        if run(PY, LAUNCH, "status").returncode == 0: break
        time.sleep(2)
    say("nebula ready"); token = api("/api/login", {"username": "admin", "password": "nebula"})["access_token"]
    share = Path("D:/Compartida"); share.mkdir()
    me = run("whoami").stdout.strip(); run("powershell", "-c", f"New-SmbShare -Name Peliculas -Path D:\\Compartida -ReadAccess '{me}'")
    r = subprocess.run(f'cmd /c mklink /D "{MEDIA}\\movies\\Red" "\\\\localhost\\Peliculas"', capture_output=True, text=True, errors="replace"); say(r.stdout, r.stderr)
    movies = [("Rojo", MEDIA / "movies/Acción/Rambo (1982)/Rambo.mp4", "red", 400), ("Verde", MEDIA / "movies/The.Matrix.1999.1080p.mp4", "green", 600),
              ("Azul", MEDIA / "movies/Con espacios y ñ.mkv", "blue", 800), ("Red", share / "Años 80/Película en red.mp4", "yellow", 1000)]
    for t, p, color, f in movies:
        p.parent.mkdir(parents=True, exist_ok=True)
        run(FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"color={color}:s=1280x720:r=25:d=14", "-f", "lavfi", "-i", f"sine={f}:d=14:r=48000", "-vf", "drawbox=x=mod(t*200\\,1280):y=300:w=80:h=80:c=white:t=fill", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-g", 25, "-c:a", "aac", "-ac", 2, "C:/tmpv" + p.suffix); shutil.copy("C:/tmpv" + p.suffix, p)
    for _ in range(60):
        a = assets()
        if len(a) == 4 and all(x["status"] == 1 for x in a): break
        time.sleep(2)
    say("assets", [(x["id"], x["path"], x["duration"]) for x in a])
    api("/api/services", {"stop": 4, "auto": None} if False else {"stop": 4}); 
    cc = subprocess.Popen([str(CC / "casparcg.exe")], cwd=CC, env=os.environ | {"GALLIUM_DRIVER": "llvmpipe"}, stdin=subprocess.PIPE, stdout=open("C:/cc.log", "wb"), stderr=subprocess.STDOUT)
    for _ in range(60):
        try: v = amcp("VERSION"); break
        except OSError: time.sleep(1)
    say("VERSION", v); say("INFO", amcp("INFO")[:300]); time.sleep(5); say("NDI LIST", amcp("NDI LIST", 3))
    api("/api/services", {"start": 5, "auto": 5}); time.sleep(12)
    noon = time.time() // 86400 * 86400 + 12 * 3600; date = time.strftime("%Y-%m-%d", time.gmtime(noon))
    by = {x["path"]: x["id"] for x in a}
    ids = [next(i for p, i in by.items() if k in p) for k in ("Rambo", "Matrix", "espacios", "/Red/")]
    api("/api/scheduler", {"id_channel": 1, "date": date, "events": [{"start": int(noon), "id_asset": ids[0]}]})
    rows = lambda: api("/api/rundown", {"id_channel": 1, "date": date})["rows"]
    item = next(r for r in rows() if r["type"] == "item"); 
    api("/api/order", {"id_channel": 1, "id_bin": item["id_bin"], "order": [{"type": "item", "id": item["id"]}] + [{"type": "asset", "id": i} for i in ids[1:]]})
    say("rundown", [(r["id"], r["type"], r["title"]) for r in rows()])
    act = lambda action, **p: api("/api/playout", {"id_channel": 1, "action": action, "payload": p})
    def stat():
        r = urllib.request.Request("http://127.0.0.1:42101/stat", data=b"{}", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=5) as f: d = json.loads(f.read())["data"]
        return {k: d.get(k) for k in ("current_title", "cued_title", "current_fname", "cued_fname", "position", "duration")}
    act("cue", id_item=item["id"]); time.sleep(3); say("cued", stat()); act("take"); time.sleep(1); say("taken", stat())
    say("UDP", grab("udp://127.0.0.1:9710", "udp"))
    last = None; t = time.time()
    while time.time() - t < 66:
        s = stat(); k = (s["current_title"], s["cued_title"], s["current_fname"], s["cued_fname"])
        if k != last: say("STATE", s); last = k
        time.sleep(.5)
    def tryit(n, **p):
        try: act(n, **p); time.sleep(1.5); say(n, "ok", stat())
        except Exception as e: say(n, "FAILED", e)
    its = [r for r in rows() if r["type"] == "item"]
    for name, i in (("spaces", 2), ("network", 3)):
        tryit("cue", id_item=its[i]["id"]); tryit("take"); tryit("retake"); say("UDP", grab("udp://127.0.0.1:9710", name, 2)); tryit("freeze"); tryit("freeze")
    tryit("cue", id_item=its[2]["id"]); tryit("abort"); tryit("take")
    say("clear", amcp("CLEAR 1-10")); time.sleep(1); say(stat()); tryit("cue", id_item=its[1]["id"]); tryit("take"); time.sleep(3); say(stat())
    name = re.findall(r'"([^"]*Nebula[^"]*)"', amcp("NDI LIST", 3))[0]
    say("NDI play", amcp(f'PLAY 2-10 [NDI] "{name}"', 3)); time.sleep(2); say(amcp("ADD 2 FILE C:/ndi.mp4 -codec:v libx264 -preset:v ultrafast -filter:v format=yuv420p -codec:a aac -filter:a pan=stereo|c0=c0|c1=c1", 2)); time.sleep(5); say(amcp("REMOVE 2 FILE C:/ndi.mp4", 3)); time.sleep(2); say("NDI", grab("C:/ndi.mp4", "ndi", 4), stat())
    src = re.findall(r'"([^"]*Nebula[^"]*)"', amcp("NDI LIST", 3)); say("NDI sources", src)
except BaseException: say(traceback.format_exc())
clog = Path("C:/cc.log").read_text("utf-8", "replace") if Path("C:/cc.log").exists() else "no log"
wl = Path("C:/Nebula/logs/worker.log"); w = "\n".join(l[:230] for l in wl.read_text("utf-8", "replace").splitlines() if " play " in l) if wl.exists() else ""
notice("result", "\n".join(lines)[:40000]); notice("caspar", clog[4000:50000]); notice("play", w[-50000:])
for n in ("udp", "spaces", "network", "ndi"):
    p = Path(f"C:/{n}.jpg")
    if p.exists(): notice("jpg-" + n, base64.b64encode(p.read_bytes()).decode())
