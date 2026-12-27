"""End to end test of an assembled or installed Nebula for Windows.

    python smoke.py APP_DIR DATA_DIR [PYTHON]

DATA_DIR must not exist. Uses the standard library only, and runs on Linux
too with an equivalent tree of programs.
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Any

WINDOWS = sys.platform == "win32"
APP, DATA = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
PYTHON = sys.argv[3] if len(sys.argv) > 3 else str(APP / "python" / "python.exe")
LAUNCHER = str(APP / "launcher" / "nebula_launcher.py")
# Las máquinas de CI no tienen GPU: se prueba con el CasparCG falso de abajo.
# El motor CasparCG de verdad se prueba en un equipo con tarjeta gráfica.
ENV = os.environ | {
    "NEBULA_DATA_DIR": str(DATA),
    "PYTHONUTF8": "1",
    "NEBULA_CASPAR_DISABLED": "1",
}
MEDIA = DATA / "storages" / "nebula_01" / "media.dir"
URL = "http://127.0.0.1:4455"

token = ""


def step(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def wait(what: str, check: Callable[[], Any], timeout: float = 90) -> Any:
    step(f"waiting: {what}")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if result := check():
                return result
        except OSError:
            pass
        time.sleep(1)
    raise AssertionError(f"Timeout: {what}")


def request(
    path: str,
    data: Any = None,
    *,
    headers: dict[str, str] | None = None,
    method: str | None = None,
) -> tuple[int, dict[str, str], bytes]:
    headers = dict(headers or {})
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None and not isinstance(data, bytes):
        data = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def api(path: str, data: Any = None, **kwargs: Any) -> Any:
    status, _, body = request(path, data, **kwargs)
    assert status < 300, (path, status, body[:500])
    return json.loads(body) if body else None


def tool(name: str) -> str:
    return str(APP / "ffmpeg" / "bin" / (name + (".exe" if WINDOWS else "")))


def make_video(path: Path, seconds: int, size: str = "1280x720") -> None:
    cmd = [tool("ffmpeg"), "-v", "error", "-y"]
    cmd += ["-f", "lavfi", "-i", f"testsrc=s={size}:r=25:d={seconds}"]
    cmd += ["-f", "lavfi", "-i", f"sine=1000:d={seconds}"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)]
    subprocess.run(cmd, check=True)


def launcher(command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [PYTHON, LAUNCHER, command],
        env=ENV,
        capture_output=True,
        encoding="utf-8",
        timeout=180,
        check=False,
    )


def start() -> subprocess.Popen[bytes]:
    proc = subprocess.Popen([PYTHON, LAUNCHER, "run"], env=ENV)

    def ready() -> bool:
        assert proc.poll() is None, f"The launcher ended with {proc.returncode}"
        return launcher("status").returncode == 0

    wait("Nebula ready", ready, 300)
    return proc


def login(password: str = "nebula") -> int:
    global token
    token = ""
    status, _, body = request("/api/login", {"username": "admin", "password": password})
    if status == 200:
        token = json.loads(body)["access_token"]
    return status


def find(title: str) -> list[dict[str, Any]]:
    assets: list[dict[str, Any]] = api("/api/v2/assets?limit=100")["items"]
    return [a for a in assets if a["title"] == title]


def online(title: str) -> dict[str, Any] | None:
    found = find(title)
    assert len(found) <= 1, f"{title} is duplicated: {found}"
    return found[0] if found and found[0].get("status") == 1 else None


def services() -> dict[str, int]:
    return {s["name"]: s["status"] for s in api("/api/services", {})["services"]}


def start_conv() -> None:
    """conv no arranca solo; el smoke lo inicia para probar los proxies."""
    if services().get("conv") != 1:
        api("/api/services", {"start": 4})
    wait("conv", lambda: services().get("conv") == 1)


def port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def nothing_left() -> bool:
    config = json.loads((DATA / "config.json").read_text("utf-8"))
    ports = [config[k] for k in ("http_port", "postgres_port", "redis_port")]
    return not any(port_open(port) for port in [*ports, 42101])


def check_proxy(id_asset: int) -> None:
    status, headers, body = request(f"/proxy/{id_asset}")
    assert status in (200, 206) and len(body) > 1000, (status, headers)
    path = DATA.parent / "proxy-check.mp4"
    path.write_bytes(body)
    cmd = [tool("ffprobe"), "-v", "error", "-of", "json", "-show_streams", str(path)]
    streams = json.loads(subprocess.check_output(cmd))["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    assert (video["width"], video["height"]) == (640, 360), video
    assert any(s["codec_type"] == "audio" for s in streams)
    path.unlink()


class FakeCaspar:
    """A CasparCG server that says yes to everything."""

    def __init__(self) -> None:
        self.commands: list[str] = []
        self.connected = False
        self.server = socket.create_server(("127.0.0.1", 5250))
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self) -> None:
        while True:
            connection, _ = self.server.accept()
            self.connected = True
            threading.Thread(target=self.talk, args=(connection,), daemon=True).start()

    def talk(self, connection: socket.socket) -> None:
        # Windows resets the connection of a program that is killed
        with suppress(ConnectionError), connection, connection.makefile("rb") as lines:
            for line in lines:
                command = line.decode("utf-8").strip()
                self.commands.append(command)
                connection.sendall(b"202 " + command.split()[0].encode() + b" OK\r\n")


def main() -> None:
    assert not DATA.exists(), f"{DATA} exists"
    DATA.parent.mkdir(parents=True, exist_ok=True)
    proc = start()

    step("web")
    status, headers, body = request("/")
    assert status == 200 and b"<script" in body, (status, body[:300])
    script = body.split(b'src="', 1)[1].split(b'"', 1)[0].decode()
    status, headers, _ = request(script)
    content_type = {k.lower(): v for k, v in headers.items()}["content-type"]
    assert status == 200 and "javascript" in content_type, (script, content_type)
    assert login("wrong") == 401
    assert login() == 200
    # play arranca solo: el CasparCG integrado es quien da la señal.
    wait(
        "core services",
        lambda: all(
            services().get(name) == 1 for name in ("broker", "watch", "meta", "play")
        ),
    )
    assert services()["play"] == 1, services()
    # conv ya no arranca solo: se inicia aquí para poder probar los proxies.
    start_conv()

    step("watch folder, metadata, proxy and thumbnail")
    source = DATA.parent / "smoke-source.mp4"
    make_video(source, 8)
    title = "Película de prueba Ñ 1"
    shutil.copy(source, MEDIA / "movies" / f"{title}.mp4")
    asset = wait("asset online", lambda: online(title), 180)
    assert asset["path"] == f"media.dir/movies/{title}.mp4", asset
    assert abs(asset["duration"] - 8) < 0.2, asset
    wait("proxy", lambda: request(f"/proxy/{asset['id']}")[0] in (200, 206), 180)
    check_proxy(asset["id"])
    thumbnail = f"/api/v2/assets/{asset['id']}/thumbnail"
    wait("thumbnail", lambda: request(thumbnail)[0] == 200)

    step("asset made in the web, and its upload")
    operation = {"object_type": "asset", "data": {"title": "Subida", "id_folder": 5}}
    result = api("/api/ops", {"operations": [operation]})
    assert result["success"], result
    id_asset = result["operations"][0]["id"]
    for _ in range(2):  # the second replaces the file
        upload = {"X-Nebula-Extension": "mp4"}
        api(f"/upload/{id_asset}", source.read_bytes(), headers=upload)
        wait("uploaded asset online", lambda: online("Subida"), 180)
    assert (MEDIA / "fill" / f"{id_asset:06d}.mp4").exists()
    time.sleep(12)  # the watch service passes again
    assert len(api("/api/v2/assets?limit=100")["items"]) == 2
    api("/api/v2/assets?limit=100")
    for path in ("/metrics", "/api/v2/users"):
        assert request(path)[0] == 200, (path, request(path))

    # El CasparCG real va incluido en el instalador. En esta prueba se
    # desactiva con NEBULA_CASPAR_DISABLED=1 (las máquinas de CI no tienen GPU)
    # y se usa uno falso que habla AMCP. El motor real se prueba en una máquina
    # con tarjeta gráfica.
    step("playout with a fake CasparCG; the real CasparCG is disabled for the test")
    wait("play service", lambda: services()["play"] == 1 and port_open(42101))
    caspar = FakeCaspar()
    wait("connection to CasparCG", lambda: caspar.connected)
    noon = time.time() // 86400 * 86400 + 12 * 3600
    date = time.strftime("%Y-%m-%d", time.gmtime(noon))
    event = {"start": int(noon), "id_asset": asset["id"]}
    api("/api/scheduler", {"id_channel": 1, "date": date, "events": [event]})
    rows = api("/api/rundown", {"id_channel": 1, "date": date})["rows"]
    item = next(r for r in rows if r["type"] == "item" and r["id_asset"] == asset["id"])
    cue = {"id_channel": 1, "action": "cue", "payload": {"id_item": item["id"]}}
    api("/api/playout", cue)
    api("/api/playout", {"id_channel": 1, "action": "take", "payload": {}})
    # Not AUTO: with nothing on air, CasparCG would play it before the take
    expected = [f'LOADBG 1-10 "movies/{title}"', "PLAY 1-10"]
    assert caspar.commands == expected, caspar.commands

    step("restart asked in the web")
    api("/api/v2/server/restart", {})
    time.sleep(3)
    wait("server back", lambda: request("/")[0] == 200)
    assert online(title), "The session or the asset is lost"

    step("a server that is killed starts again")
    # (on Windows, taskkill /T would do more than a real crash)
    pid = wait("server pid", server_pid)
    os.kill(pid, 9)
    time.sleep(1)
    wait("server back", lambda: request("/")[0] == 200)

    step("stop")
    result = launcher("stop")
    assert result.returncode == 0, result
    assert proc.wait(60) == 0
    assert nothing_left(), "Something is still running"

    step("second start")
    proc = start()
    assert login() == 200
    assert online(title) and online("Subida")
    wait(
        "core services",
        lambda: all(
            services().get(name) == 1 for name in ("broker", "watch", "meta", "play")
        ),
    )
    start_conv()

    step("the launcher is killed")
    proc.kill()
    proc.wait()
    if WINDOWS:  # the job objects end the rest, but not PostgreSQL
        wait("server and worker ended", lambda: not port_open(4455), 30)
    else:
        subprocess.run(["pkill", "-9", "-f", f"{APP}/"], check=False)
        subprocess.run(["pkill", "-9", "redis-server"], check=False)
        subprocess.run(["pkill", "-9", "-f", "manage run"], check=False)
    proc = start()
    assert login() == 200
    assert online(title)
    assert launcher("stop").returncode == 0
    assert proc.wait(60) == 0
    assert nothing_left(), "Something is still running"
    step("ALL OK")


def server_pid() -> int | None:
    """The process that has the port of the server."""
    if WINDOWS:
        output = subprocess.check_output(["netstat", "-ano", "-p", "TCP"], text=True)
        for line in output.splitlines():
            columns = line.split()
            if len(columns) == 5 and columns[1] == "127.0.0.1:4455":
                if columns[3] == "LISTENING" or columns[2] == "0.0.0.0:0":
                    return int(columns[4])
        return None
    output = subprocess.run(
        ["pgrep", "-f", "launcher/serve.py"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    return int(output.split()[0]) if output else None


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        if (DATA / "logs").exists():
            for log in sorted((DATA / "logs").glob("*.log")):
                print(f"===== {log.name}")
                print("\n".join(log.read_text("utf-8", "replace").splitlines()[-60:]))
        raise
