"""Starts, watches and stops everything Nebula needs on one Windows computer:
PostgreSQL, Redis, the server and the worker.

The user interface is in window.py, the command line in nebula_launcher.py.
"""

import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, fields
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

WINDOWS = sys.platform == "win32"
if WINDOWS:
    from winjob import Job

APP_DIR = Path(__file__).resolve().parent.parent
LOCALHOST = "127.0.0.1"
CASPAR_AMCP_PORT = 5250
CASPAR_DEFAULT_SETTINGS: dict[str, Any] = {
    "video_mode": "1080p2500",
    "ndi_enabled": True,
    "ndi_name": "Nebula",
    "ndi_allow_fields": False,
    "udp_enabled": True,
    "udp_path": "udp://127.0.0.1:9710?pkt_size=1316",
    "video_codec": "libx264",
    "video_preset": "veryfast",
    "video_tune": "zerolatency",
    "video_bitrate": "8000k",
    "video_gop": 25,
    "pixel_format": "yuv420p",
    "audio_codec": "aac",
    "audio_bitrate": "192k",
    "audio_stereo_downmix": True,
    "ffmpeg_args_override": "",
    "screen_enabled": False,
    "screen_windowed": True,
    "screen_always_on_top": False,
    "screen_borderless": False,
    "screen_stretch": "fill",
    "screen_device": 1,
    "amcp_port": CASPAR_AMCP_PORT,
    "osc_address": "127.0.0.1",
    "osc_port": 5253,
    "lock_clear_phrase": "secret",
}
NO_WINDOW = subprocess.CREATE_NO_WINDOW if WINDOWS else 0

STOPPED, STARTING, RUNNING, FAILED = "stopped", "starting", "running", "failed"

MEDIA_FOLDERS = (
    "movies",
    "episodes",
    "stories",
    "songs",
    "fill",
    "trailers",
    "jingles",
    "graphics",
    "commercials",
    "other",
)


class StartError(Exception):
    """Shown to the user as is."""


def app_version() -> str:
    try:
        return (APP_DIR / "version.txt").read_text("utf-8").strip()
    except OSError:
        return "dev"


def find_data_dir() -> Path:
    if from_env := os.environ.get("NEBULA_DATA_DIR"):
        return Path(from_env)
    try:  # written by the installer
        chosen = (APP_DIR / "data-dir.txt").read_text("utf-8-sig").strip()
    except OSError:
        chosen = ""
    return Path(chosen) if chosen else Path.home() / "Nebula"


def port_is_free(port: int, host: str = LOCALHOST) -> bool:
    with socket.socket() as probe:
        if not WINDOWS:  # there, it would allow a port that is in use
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
        except OSError:
            return False
    return True


def free_port(preferred: int) -> int:
    for port in range(preferred, preferred + 50):
        if port_is_free(port):
            return port
    with socket.socket() as probe:
        probe.bind((LOCALHOST, 0))
        return int(probe.getsockname()[1])


#
# Configuration
#


@dataclass
class Config:
    """config.json in the data directory. Made on the first start."""

    http_port: int = 4455
    lan_access: bool = False
    postgres_port: int = 45432
    redis_port: int = 46379
    postgres_password: str = field(default_factory=lambda: secrets.token_hex(16))
    redis_password: str = field(default_factory=lambda: secrets.token_hex(16))
    session_secret: str = field(default_factory=lambda: secrets.token_hex(32))

    @classmethod
    def load(cls, path: Path) -> Config:
        data: dict[str, Any] = {}
        if path.exists():
            try:
                data = json.loads(path.read_text("utf-8-sig"))
            except ValueError as e:
                raise StartError(f"El archivo {path} no es un JSON válido: {e}") from e
        known = {f.name for f in fields(cls)}
        config = cls(**{k: v for k, v in data.items() if k in known})
        if asdict(config) != data:
            config.save(path)
        return config

    def save(self, path: Path) -> None:
        # Written aside: a power cut can't leave half a file (and the
        # password of the database is only here)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(asdict(self), indent=2), "utf-8")
        os.replace(temp, path)


class InstanceLock:
    """Held while Nebula runs, so the same data can't be started twice."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.file: Any = None

    def acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        file = open(self.path, "a+b")
        try:
            if WINDOWS:
                import msvcrt

                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            file.close()
            return False
        self.file = file
        return True

    def release(self) -> None:
        if self.file:
            self.file.close()
            self.file = None


#
# Processes
#


def rotating_log(path: Path) -> logging.Logger:
    logger = logging.Logger(path.stem)
    handler = RotatingFileHandler(
        path, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    logger.addHandler(handler)
    return logger


class Child:
    """A process that is started again when it ends."""

    def __init__(
        self,
        cmd: list[str],
        cwd: Path,
        env: dict[str, str],
        log: logging.Logger,
    ) -> None:
        self.cmd = cmd
        self.cwd = cwd
        self.env = env
        self.log = log
        self.proc: subprocess.Popen[bytes] | None = None
        self.job: Any = None
        self.started_at = 0.0
        self.crashes = 0

    def start(self) -> None:
        self.log.info("--- %s", " ".join(self.cmd))
        self.proc = subprocess.Popen(
            self.cmd,
            cwd=self.cwd,
            env=self.env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=NO_WINDOW,
            start_new_session=not WINDOWS,
        )
        if WINDOWS:
            self.job = Job()
            self.job.assign(self.proc)
        self.started_at = time.monotonic()
        threading.Thread(target=self._copy_log, args=(self.proc,), daemon=True).start()

    def _copy_log(self, proc: subprocess.Popen[bytes]) -> None:
        assert proc.stdout
        for line in proc.stdout:
            self.log.info("%s", line.decode("utf-8", "replace").rstrip())

    @property
    def is_running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    @property
    def is_stable(self) -> bool:
        """Running, and not only because it has just been started again."""
        return self.is_running and (
            self.crashes == 0 or time.monotonic() - self.started_at > 10
        )

    def stop(self) -> None:
        """Ends the process and everything it started."""
        if self.proc is None:
            return
        if WINDOWS:
            self.job.close()
        else:  # only for the tests; there are no job objects
            try:
                self.proc.terminate()
                self.proc.wait(15)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
        self.proc.wait()
        self.proc = None

    def restart_delay(self) -> float:
        """Seconds to wait before the next start: 1, 2, 4... 30."""
        if time.monotonic() - self.started_at > 60:
            self.crashes = 0
        self.crashes += 1
        return min(2.0 ** (self.crashes - 1), 30.0)


#
# Nebula
#


class Nebula:
    COMPONENTS = ("postgres", "redis", "caspar", "server", "worker")

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.logs_dir = data_dir / "logs"
        self.config_path = data_dir / "config.json"
        self.config = Config()
        self.status = dict.fromkeys(self.COMPONENTS, STOPPED)
        self.message = ""
        self.error = ""
        self.caspar_error = ""
        self.ready = False
        self.stopped = threading.Event()  # everything has ended
        self.on_show: Callable[[], None] | None = None
        self._stopping = threading.Event()
        self._lock = threading.RLock()  # starting and stopping children
        self._children: dict[str, Child] = {}
        self._control: socket.socket | None = None
        self._logs: dict[str, logging.Logger] = {}

    # Paths

    @property
    def storages_dir(self) -> Path:
        return self.data_dir / "storages"

    @property
    def media_dir(self) -> Path:
        return self.storages_dir / "nebula_01" / "media.dir"

    @property
    def url(self) -> str:
        return f"http://localhost:{self.config.http_port}"

    @staticmethod
    def program(*parts: str) -> str:
        path = APP_DIR.joinpath(*parts)
        return str(path.with_suffix(".exe") if WINDOWS else path)

    @property
    def python(self) -> str:
        # Not sys.executable: that is pythonw.exe when there is a window
        return self.program("python", "python") if WINDOWS else sys.executable

    def log(self, name: str) -> logging.Logger:
        if name not in self._logs:
            self._logs[name] = rotating_log(self.logs_dir / f"{name}.log")
        return self._logs[name]

    def say(self, message: str) -> None:
        self.message = message
        self.log("nebula").info(message)

    # Life cycle

    def start(self) -> None:
        """Start in the background. Follow `status`, `ready` and `error`."""
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self) -> None:
        """Ask to stop. `stopped` is set when everything has ended."""
        self._stopping.set()

    def _run(self) -> None:
        try:
            self._start_all()
            self._watch()
        except StartError as e:
            self._fail(str(e))
        except Exception as e:
            self.log("nebula").exception("Unexpected error")
            self._fail(f"{type(e).__name__}: {e}")
        finally:
            self._stopping.wait()
            self.ready = False
            self.say("Deteniendo Nebula…")
            self._stop_all()
            self.say("Nebula está detenido")
            self.stopped.set()

    def _fail(self, error: str) -> None:
        self.ready = False
        self.error = error
        self.log("nebula").error(error)
        failed = [n for n, status in self.status.items() if status == STARTING]
        self._stop_all()
        self.status |= dict.fromkeys(failed, FAILED)

    def _check_stop(self) -> None:
        if self._stopping.is_set():
            raise StartError("El arranque se ha cancelado")

    @staticmethod
    def caspar_enabled() -> bool:
        """Las pruebas del instalador pueden desactivar el motor de emisión."""
        value = os.environ.get("NEBULA_CASPAR_DISABLED", "").strip().lower()
        return value not in ("1", "true", "yes", "on")

    def _start_all(self) -> None:
        self._prepare_files()
        steps = [
            ("postgres", "Iniciando la base de datos…", self._start_postgres),
            ("redis", "Iniciando Redis…", self._start_redis),
        ]
        if self.caspar_enabled():
            steps.append(
                (
                    "caspar",
                    "Iniciando el motor de emisión (CasparCG)…",
                    self._start_caspar,
                )
            )
        steps += [
            ("server", "Aplicando la configuración…", self._start_server),
            ("worker", "Iniciando el procesamiento de medios…", self._start_worker),
        ]
        for name, message, step in steps:
            self._check_stop()
            self.status[name] = STARTING
            self.say(message)
            step()
            self.status[name] = RUNNING
        self.ready = True
        self.say("Nebula está funcionando")

    def _stop_all(self) -> None:
        with self._lock:
            for name in ("worker", "server", "caspar"):
                if child := self._children.pop(name, None):
                    child.stop()
                    self.status[name] = STOPPED
            if child := self._children.pop("redis", None):
                self._shutdown_redis(child)
                self.status["redis"] = STOPPED
            if self.status["postgres"] in (RUNNING, STARTING):
                if self._postgres_is_running():
                    self._pg_ctl("stop", "-m", "fast", "-w", "-t", "60")
                self.status["postgres"] = STOPPED

    def _watch(self) -> None:
        next_postgres_check = 0.0
        while not self._stopping.wait(1):
            with self._lock:
                for name, child in self._children.items():
                    if child.is_running:
                        if child.is_stable:
                            self.status[name] = RUNNING
                        continue
                    code = child.proc.returncode if child.proc else None
                    delay = child.restart_delay()
                    # Once is an incident (or a restart asked in the web)
                    self.status[name] = STARTING if child.crashes < 3 else FAILED
                    self.log("nebula").warning(
                        "%s ended with code %s, starting it again in %d s",
                        name,
                        code,
                        delay,
                    )
                    child.stop()  # what it may have left running
                    if self._stopping.wait(delay):
                        return
                    child.start()
            if time.monotonic() >= next_postgres_check:
                next_postgres_check = time.monotonic() + 10
                if not self._postgres_is_running():
                    self.status["postgres"] = STARTING
                    self.log("nebula").warning("postgres isn't running, starting it")
                    self._launch_postgres()
                    self.status["postgres"] = RUNNING

    def set_lan_access(self, enabled: bool) -> None:
        """Listen for other computers too, or only for this one."""
        self.config.lan_access = enabled
        self.config.save(self.config_path)
        with self._lock:
            if child := self._children.get("server"):
                child.stop()
                child.cmd = self._server_cmd()
                child.start()

    # Files

    def _prepare_files(self) -> None:
        try:
            for path in (
                self.logs_dir,
                self.data_dir / "redis",
                self.data_dir / "worker-plugins",
                *(self.media_dir / name for name in MEDIA_FOLDERS),
            ):
                path.mkdir(parents=True, exist_ok=True)
            # The user's from now on: an update doesn't touch what is there
            for name in ("settings", "plugins"):
                if not (self.data_dir / name).exists():
                    shutil.copytree(APP_DIR / "defaults" / name, self.data_dir / name)
            self._migrate_play_autostart()
            self._prioritize_commercials()
            self.config = Config.load(self.config_path)
        except OSError as e:
            raise StartError(
                f"No se puede escribir en la carpeta de datos {self.data_dir}: {e}"
            ) from e

    def _migrate_play_autostart(self) -> None:
        """Con CasparCG integrado, el servicio play tiene que arrancar solo.

        Las instalaciones nuevas ya traen autostart=True en sus ajustes.
        Las anteriores guardan su propia copia de services.py; a esa copia se
        le activa una vez (la marca «CasparCG integrado» evita repetirlo).
        """
        path = self.data_dir / "settings" / "services.py"
        try:
            text = path.read_text("utf-8")
        except OSError:
            return
        if "CasparCG integrado" in text:
            return
        updated = re.sub(
            r'(type\s*=\s*"play"[^)]*?autostart\s*=\s*)False',
            r"\1True",
            text,
            count=1,
        )
        if updated == text:
            return
        updated = updated.rstrip("\n") + (
            "\n\n# CasparCG integrado: el servicio play arranca con Nebula.\n"
        )
        path.write_text(updated, "utf-8")
        self.log("nebula").info("Activado el arranque automático del servicio play")

    def _prioritize_commercials(self) -> None:
        """Los comerciales primero en el orden de carpetas que recorre watch.

        Watch visita las carpetas en el orden del archivo. Si las películas
        están en una carpeta de red lenta puede tirarse mucho tiempo allí
        antes de llegar a los comerciales, que normalmente son locales.
        """
        path = self.data_dir / "settings" / "services.py"
        try:
            lines = path.read_text("utf-8").splitlines(keepends=True)
        except OSError:
            return
        if any(line.strip() == "# watch: commercials first" for line in lines):
            return
        index = next(
            (
                i
                for i, line in enumerate(lines)
                if 'path="media.dir/commercials"' in line
            ),
            None,
        )
        if index is None:
            return
        commercial = lines.pop(index)
        service_line = next(
            (i for i, line in enumerate(lines) if line.strip() == "<service>"),
            None,
        )
        if service_line is None:
            return
        lines.insert(service_line + 1, commercial)
        lines.append("# watch: commercials first\n")
        path.write_text("".join(lines), "utf-8")

    def _env(self, *python_path: Path) -> dict[str, str]:
        config = self.config
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.upper().startswith(("PYTHON", "NEBULA_", "PG"))
        }
        postgres = (
            f"postgresql://nebula:{config.postgres_password}"
            f"@{LOCALHOST}:{config.postgres_port}/postgres"
        )
        redis = f"redis://:{config.redis_password}@{LOCALHOST}:{config.redis_port}/0"
        path_key = next((k for k in env if k.upper() == "PATH"), "PATH")
        env[path_key] = os.pathsep.join(
            [str(APP_DIR / "ffmpeg" / "bin"), env.get(path_key, "")]
        )
        return env | {
            "PYTHONPATH": os.pathsep.join(str(p) for p in python_path),
            "PYTHONUTF8": "1",
            "PYTHONUNBUFFERED": "1",
            "PYTHONNOUSERSITE": "1",
            "NEBULA_SITE_NAME": "nebula",
            "NEBULA_POSTGRES_URL": postgres,
            "NEBULA_POSTGRES": postgres,
            "NEBULA_REDIS_URL": redis,
            "NEBULA_REDIS": redis,
            "NEBULA_MOUNT_DIR": self.storages_dir.as_posix(),
            "NEBULA_SETTINGS_DIR": str(self.data_dir / "settings"),
        }

    # PostgreSQL

    def _run_tool(self, cmd: list[str], timeout: float = 180) -> int:
        """Run to the end, with the output in postgres-tools.log.

        Not through a pipe: the database server that pg_ctl leaves running
        would inherit it, and reading it would never end.
        """
        env = self._env()
        with open(self.logs_dir / "postgres-tools.log", "ab") as log:
            return subprocess.run(
                cmd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                timeout=timeout,
                creationflags=NO_WINDOW,
                check=False,
            ).returncode

    @property
    def _postgres_dir(self) -> Path:
        return self.data_dir / "postgres"

    def _pg_ctl(self, *args: str) -> int:
        cmd = [self.program("pgsql", "bin", "pg_ctl"), "-D", str(self._postgres_dir)]
        return self._run_tool([*cmd, *args])

    def _postgres_is_running(self) -> bool:
        return self._pg_ctl("status") == 0

    def _start_postgres(self) -> None:
        if not (self._postgres_dir / "PG_VERSION").exists():
            self._create_postgres()
        if self._postgres_is_running():  # left by a launcher that was killed
            self._pg_ctl("stop", "-m", "fast", "-w")
        if (port := free_port(self.config.postgres_port)) != self.config.postgres_port:
            self.config.postgres_port = port
            self.config.save(self.config_path)
        self._launch_postgres()

    def _create_postgres(self) -> None:
        self.say("Creando la base de datos (solo la primera vez)…")
        # In another directory until it is complete
        new_dir = self.data_dir / "postgres.new"
        shutil.rmtree(new_dir, ignore_errors=True)
        password_file = self.data_dir / "postgres-password.tmp"
        password_file.write_text(self.config.postgres_password, "utf-8")
        try:
            code = self._run_tool(
                [
                    self.program("pgsql", "bin", "initdb"),
                    "-D",
                    str(new_dir),
                    "--username=nebula",
                    "--auth=scram-sha-256",
                    f"--pwfile={password_file}",
                    "--encoding=UTF8",
                    # The same on every computer, whatever its language
                    "--locale=C",
                    "--locale-provider=builtin",
                    "--builtin-locale=C.UTF-8",
                    "--no-instructions",
                ]
            )
        finally:
            password_file.unlink(missing_ok=True)
        if code != 0:
            raise StartError(
                "No se pudo crear la base de datos. "
                f"Consulta {self.logs_dir / 'postgres-tools.log'}"
            )
        new_dir.rename(self._postgres_dir)

    def _launch_postgres(self) -> None:
        code = self._pg_ctl(
            "start",
            "-w",
            "-t",
            "120",
            "-l",
            str(self.logs_dir / "postgres.log"),
            "-o",
            f"-p {self.config.postgres_port} -c listen_addresses={LOCALHOST}",
        )
        if code != 0:
            raise StartError(
                "La base de datos no arranca. "
                f"Consulta {self.logs_dir / 'postgres.log'}"
            )

    # Redis

    def _start_redis(self) -> None:
        if (port := free_port(self.config.redis_port)) != self.config.redis_port:
            self.config.redis_port = port
            self.config.save(self.config_path)
        redis_dir = self.data_dir / "redis"
        (redis_dir / "redis.conf").write_text(
            "\n".join(
                [
                    f"bind {LOCALHOST}",
                    f"port {self.config.redis_port}",
                    f"requirepass {self.config.redis_password}",
                    "dir ./",
                    "save 300 1",
                    # Sessions and other temporary data: not being able to
                    # save them is no reason to stop
                    "stop-writes-on-bgsave-error no",
                    "",
                ]
            ),
            "utf-8",
        )
        child = Child(
            [self.program("redis", "redis-server"), "redis.conf"],
            cwd=redis_dir,
            env=self._env(),
            log=self.log("redis"),
        )
        self._children["redis"] = child
        child.start()
        self._wait_for(child, self._redis_answers, "Redis", 30)

    def _redis_command(self, *commands: str) -> bytes:
        with socket.create_connection(
            (LOCALHOST, self.config.redis_port), timeout=3
        ) as connection:
            lines = [f"AUTH {self.config.redis_password}", *commands, ""]
            connection.sendall("\r\n".join(lines).encode())
            return connection.recv(1024)

    def _redis_answers(self) -> bool:
        try:
            return self._redis_command("PING").startswith(b"+OK")
        except OSError:
            return False

    def _shutdown_redis(self, child: Child) -> None:
        if child.proc and child.is_running:
            try:
                self._redis_command("SHUTDOWN SAVE")
                child.proc.wait(10)
            except OSError, subprocess.TimeoutExpired:
                pass
        child.stop()

    # CasparCG (motor de emisión)

    def _ndi_runtime_available(self) -> bool:
        """¿Está instalado el runtime de NDI? Sin él no se pide salida NDI."""
        candidates = [
            value
            for name, value in os.environ.items()
            if name.upper().startswith("NDI_RUNTIME_DIR") and value
        ]
        for variable in ("ProgramFiles", "ProgramFiles(x86)"):
            base = os.environ.get(variable)
            if base:
                candidates.append(str(Path(base) / "NDI"))
        for candidate in candidates:
            path = Path(candidate)
            if path.is_dir() and any(path.rglob("Processing.NDI.Lib.x64.dll")):
                return True
        return False

    def _load_caspar_settings(self) -> dict[str, Any]:
        """Carga casparcg/settings.json si existe; si no, usa los valores base."""
        settings = dict(CASPAR_DEFAULT_SETTINGS)
        path = self.data_dir / "casparcg" / "settings.json"
        if not path.exists():
            return settings
        try:
            raw = json.loads(path.read_text("utf-8-sig"))
        except (OSError, ValueError):
            self.log("nebula").warning("No se pudo leer %s; usando valores base", path)
            return settings
        if not isinstance(raw, dict):
            return settings
        for key in CASPAR_DEFAULT_SETTINGS:
            if key in raw and raw[key] is not None:
                settings[key] = raw[key]
        return settings

    @staticmethod
    def _build_ffmpeg_args(settings: dict[str, Any]) -> str:
        override = str(settings.get("ffmpeg_args_override") or "").strip()
        if override:
            return override
        parts = [
            "-format mpegts",
            f"-codec:v {settings['video_codec']}",
        ]
        preset = str(settings.get("video_preset") or "").strip()
        if preset and preset != "none":
            parts.append(f"-preset:v {preset}")
        tune = str(settings.get("video_tune") or "").strip()
        if tune and tune != "none":
            parts.append(f"-tune:v {tune}")
        parts.extend(
            [
                f"-b:v {settings['video_bitrate']}",
                f"-g:v {Nebula._safe_int(settings.get('video_gop'), 25, 1, 600)}",
                f"-filter:v format={settings['pixel_format']}",
                f"-codec:a {settings['audio_codec']}",
                f"-b:a {settings['audio_bitrate']}",
            ]
        )
        if settings.get("audio_stereo_downmix"):
            parts.append("-filter:a aformat=channel_layouts=stereo")
        return " ".join(parts)

    @staticmethod
    def _safe_int(value: Any, default: int, minimum: int, maximum: int) -> int:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            return default
        return parsed if minimum <= parsed <= maximum else default

    def _caspar_amcp_port(self) -> int:
        raw = self._load_caspar_settings().get("amcp_port")
        return self._safe_int(raw, CASPAR_AMCP_PORT, 1024, 65535)

    def _write_caspar_config(self) -> Path:
        """Escribe la configuración de CasparCG desde settings.json y rutas."""
        base = self.data_dir / "casparcg"
        paths = {
            "media_path": self.media_dir,
            "log_path": self.logs_dir / "casparcg",
            "data_path": base / "data",
            "template_path": base / "template",
        }
        for path in paths.values():
            path.mkdir(parents=True, exist_ok=True)
        values = {
            key: xml_escape(path.as_posix().rstrip("/") + "/")
            for key, path in paths.items()
        }
        settings = self._load_caspar_settings()
        consumers: list[str] = []
        if settings.get("ndi_enabled") and self._ndi_runtime_available():
            allow_fields = "true" if settings.get("ndi_allow_fields") else "false"
            ndi_name = xml_escape(str(settings.get("ndi_name") or "Nebula"))
            consumers.extend(
                [
                    "                <!-- vMix / OBS DistroAV (NDI Runtime) -->",
                    "                <ndi>",
                    f"                    <name>{ndi_name}</name>",
                    f"                    <allow-fields>{allow_fields}</allow-fields>",
                    "                </ndi>",
                ]
            )
        udp_path = str(settings.get("udp_path") or "").strip()
        if settings.get("udp_enabled") and udp_path:
            ffmpeg_args = self._build_ffmpeg_args(settings)
            consumers.extend(
                [
                    "                <!-- OBS Fuente multimedia: URL UDP -->",
                    "                <ffmpeg>",
                    f"                    <path>{xml_escape(udp_path)}</path>",
                    f"                    <args>{xml_escape(ffmpeg_args)}</args>",
                    "                </ffmpeg>",
                ]
            )
        if settings.get("screen_enabled"):
            windowed = "true" if settings.get("screen_windowed") else "false"
            always_on_top = "true" if settings.get("screen_always_on_top") else "false"
            borderless = "true" if settings.get("screen_borderless") else "false"
            stretch = xml_escape(str(settings.get("screen_stretch") or "fill"))
            device = self._safe_int(settings.get("screen_device"), 1, 1, 16)
            consumers.extend(
                [
                    "                <!-- Vista previa en pantalla -->",
                    "                <screen>",
                    f"                    <device>{device}</device>",
                    f"                    <windowed>{windowed}</windowed>",
                    f"                    <always-on-top>{always_on_top}</always-on-top>",
                    f"                    <borderless>{borderless}</borderless>",
                    f"                    <stretch>{stretch}</stretch>",
                    "                </screen>",
                ]
            )
        amcp_port = self._caspar_amcp_port()
        osc_address = xml_escape(str(settings.get("osc_address") or LOCALHOST))
        osc_port = self._safe_int(settings.get("osc_port"), 5253, 1024, 65535)
        lock_phrase = xml_escape(str(settings.get("lock_clear_phrase") or "secret"))
        video_mode = xml_escape(str(settings.get("video_mode") or "1080p2500"))
        lines = [
            '<?xml version="1.0" encoding="utf-8"?>',
            "<!--",
            "  Generado por Nebula desde casparcg/settings.json.",
            "  Puedes editar estas propiedades desde el panel: Sistema → CasparCG.",
            "-->",
            "<configuration>",
            "    <paths>",
            f"        <media-path>{values['media_path']}</media-path>",
            f'        <log-path disable="false">{values["log_path"]}</log-path>',
            f"        <data-path>{values['data_path']}</data-path>",
            f"        <template-path>{values['template_path']}</template-path>",
            "    </paths>",
            f"    <lock-clear-phrase>{lock_phrase}</lock-clear-phrase>",
            "    <channels>",
            "        <channel>",
            f"            <video-mode>{video_mode}</video-mode>",
            "            <consumers>",
        ]
        if consumers:
            lines.append("\n".join(consumers))
        lines.extend(
            [
                "            </consumers>",
                "        </channel>",
                "    </channels>",
                "    <controllers>",
                "        <tcp>",
                f"            <port>{amcp_port}</port>",
                "            <protocol>AMCP</protocol>",
                "        </tcp>",
                "    </controllers>",
                "    <osc>",
                "        <predefined-clients>",
                "            <predefined-client>",
                f"                <address>{osc_address}</address>",
                f"                <port>{osc_port}</port>",
                "            </predefined-client>",
                "        </predefined-clients>",
                "    </osc>",
                "</configuration>",
                "",
            ]
        )
        config = base / "casparcg.config"
        temp = config.with_suffix(".config.tmp")
        temp.write_text("\n".join(lines), "utf-8")
        os.replace(temp, config)
        return config

    def _caspar_answers(self) -> bool:
        try:
            with socket.create_connection(
                (LOCALHOST, self._caspar_amcp_port()), timeout=2
            ) as connection:
                connection.sendall(b"VERSION\r\n")
                return bool(connection.recv(1024))
        except OSError:
            return False

    def _start_caspar(self) -> None:
        if not (APP_DIR / "casparcg" / "casparcg.exe").exists():
            raise StartError(
                "No se encuentra CasparCG en la instalación. Vuelve a instalar Nebula."
            )
        port = self._caspar_amcp_port()
        if not port_is_free(port):
            raise StartError(
                f"El puerto {port} del motor de emisión ya está ocupado. "
                "Cierra el casparcg.exe que esté abierto y vuelve a iniciar Nebula."
            )
        config = self._write_caspar_config()
        child = Child(
            [self.program("casparcg", "casparcg"), str(config)],
            cwd=self.data_dir / "casparcg",
            env=self._env(),
            log=self.log("casparcg"),
        )
        self._children["caspar"] = child
        child.start()
        self._wait_for(child, self._caspar_answers, "El motor de emisión CasparCG", 120)
        self.caspar_error = ""

    def restart_caspar(self) -> None:
        """Detiene CasparCG, regenera casparcg.config y lo vuelve a arrancar."""
        if not self.caspar_enabled():
            return
        with self._lock:
            self.caspar_error = ""
            if child := self._children.pop("caspar", None):
                child.stop()
            self.status["caspar"] = STARTING
            port = self._caspar_amcp_port()
            deadline = time.monotonic() + 5
            while not port_is_free(port) and time.monotonic() < deadline:
                time.sleep(0.2)
            try:
                self._start_caspar()
                self.status["caspar"] = RUNNING
                self.log("nebula").info("CasparCG reiniciado con la nueva configuración")
            except StartError as exc:
                self.caspar_error = str(exc)
                self.status["caspar"] = FAILED
                self.log("nebula").error("No se pudo reiniciar CasparCG: %s", exc)
            except Exception as exc:
                self.caspar_error = f"{type(exc).__name__}: {exc}"
                self.status["caspar"] = FAILED
                self.log("nebula").exception("Error inesperado al reiniciar CasparCG")

    # Server and worker
    def _server_env(self) -> dict[str, str]:
        return self._env(APP_DIR / "server", APP_DIR / "server-libs") | {
            "NEBULA_LOG_LEVEL": "INFO",
            "NEBULA_FRONTEND_DIR": str(APP_DIR / "frontend"),
            "NEBULA_PLUGIN_DIR": str(self.data_dir / "plugins"),
            "NEBULA_PID_FILE": str(self.data_dir / "server.pid"),
            "NEBULA_DATA_DIR": str(self.data_dir),
            "NEBULA_SESSION_SECRET": self.config.session_secret,
            "NEBULA_SUPERVISED": "true",
        }

    def _server_cmd(self) -> list[str]:
        host = "0.0.0.0" if self.config.lan_access else LOCALHOST
        script = str(APP_DIR / "launcher" / "serve.py")
        return [self.python, script, host, str(self.config.http_port)]

    def _start_server(self) -> None:
        port = self.config.http_port
        if not port_is_free(port):
            raise StartError(
                f"Otro programa usa el puerto {port}. Ciérralo o cambia "
                f'"http_port" en {self.config_path}'
            )
        # Not every time: it would undo the autostart set in the web
        fingerprint = self._setup_fingerprint()
        stamp = self.data_dir / "setup-done.txt"
        if not stamp.exists() or stamp.read_text("utf-8") != fingerprint:
            self._run_setup()
            stamp.write_text(fingerprint, "utf-8")
        self._check_stop()
        self.say("Iniciando el servidor…")
        child = Child(
            self._server_cmd(),
            cwd=APP_DIR / "server",
            env=self._server_env(),
            log=self.log("server"),
        )
        self._children["server"] = child
        child.start()
        self._wait_for(child, self.server_answers, "El servidor", 120)

    def _setup_fingerprint(self) -> str:
        """Changes when setup has something to apply."""
        digest = hashlib.sha256(f"{app_version()}\0{socket.gethostname()}".encode())
        settings = self.data_dir / "settings"
        for path in sorted(p for p in settings.rglob("*") if p.is_file()):
            if path.suffix != ".pyc":
                digest.update(f"\0{path.relative_to(settings)}\0".encode())
                digest.update(path.read_bytes())
        return digest.hexdigest()

    def _run_setup(self) -> None:
        """Create or update the tables and apply the settings directory."""
        child = Child(
            [self.python, "-m", "setup"],
            cwd=APP_DIR / "server",
            env=self._server_env(),
            log=self.log("setup"),
        )
        self._children["setup"] = child
        try:
            child.start()
            while child.is_running:
                self._check_stop()
                time.sleep(0.2)
            assert child.proc
            if child.proc.returncode != 0:
                raise StartError(
                    "No se pudo aplicar la configuración. Revisa la carpeta "
                    f"{self.data_dir / 'settings'} y {self.logs_dir / 'setup.log'}"
                )
        finally:
            self._children.pop("setup")
            child.stop()

    def server_answers(self) -> bool:
        url = f"http://{LOCALHOST}:{self.config.http_port}/"
        try:
            # No proxy: a system one doesn't know this computer's localhost
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(url, timeout=5) as response:
                return bool(response.status == 200)
        except OSError:
            return False

    def _start_worker(self) -> None:
        worker = APP_DIR / "worker"
        # winjob, which the worker uses, is in launcher
        python_path = (worker, APP_DIR / "worker-libs", APP_DIR / "launcher")
        child = Child(
            [self.python, "-m", "dispatch"],
            cwd=worker,
            env=self._env(*python_path)
            | {
                "NEBULA_LOG_LEVEL": "info",
                "NEBULA_NEBULA_ROOT": str(worker),
                "NEBULA_PLUGIN_DIR": str(self.data_dir / "worker-plugins"),
            },
            log=self.log("worker"),
        )
        self._children["worker"] = child
        child.start()
        # It has no port to ask; what fails, does it in the first seconds
        deadline = time.monotonic() + 5
        self._wait_for(child, lambda: time.monotonic() > deadline, "El worker", 30)

    def _wait_for(
        self, child: Child, check: Callable[[], bool], name: str, timeout: float
    ) -> None:
        deadline = time.monotonic() + timeout
        while not check():
            self._check_stop()
            if not child.is_running:
                raise StartError(
                    f"{name} se cerró al arrancar. "
                    f"Consulta los registros en {self.logs_dir}"
                )
            if time.monotonic() > deadline:
                raise StartError(
                    f"{name} no responde. Consulta los registros en {self.logs_dir}"
                )
            time.sleep(0.3)

    # Control: lets a second launcher (and the installer) talk to this one

    def state(self) -> dict[str, Any]:
        return {
            "version": app_version(),
            "ready": self.ready,
            "message": self.message,
            "error": self.error,
            "caspar_error": self.caspar_error,
            "status": self.status,
            "url": self.url,
            "data_dir": str(self.data_dir),
        }

    def listen(self) -> None:
        self._control = socket.create_server((LOCALHOST, 0))
        token = secrets.token_hex(16)
        run_file = self.data_dir / "run.json"
        run_file.write_text(
            json.dumps({"port": self._control.getsockname()[1], "token": token}),
            "utf-8",
        )
        threading.Thread(target=self._serve_control, args=(token,), daemon=True).start()

    def _serve_control(self, token: str) -> None:
        assert self._control
        while True:
            try:
                connection, _ = self._control.accept()
            except OSError:
                return
            with connection:
                try:
                    connection.settimeout(3)
                    request = json.loads(connection.makefile("rb").readline())
                    if not secrets.compare_digest(str(request["token"]), token):
                        continue
                    if request["command"] == "stop":
                        self.stop()
                    elif request["command"] == "show" and self.on_show:
                        self.on_show()
                    elif request["command"] == "restart_caspar":
                        threading.Thread(target=self.restart_caspar, daemon=True).start()
                    connection.sendall(json.dumps(self.state()).encode() + b"\n")
                except OSError, ValueError, KeyError, TypeError:
                    continue

    def close_control(self) -> None:
        if self._control:
            self._control.close()
        (self.data_dir / "run.json").unlink(missing_ok=True)


def send_command(data_dir: Path, command: str) -> dict[str, Any] | None:
    """Ask the running launcher. None when there is none."""
    try:
        run = json.loads((data_dir / "run.json").read_text("utf-8"))
        address = (LOCALHOST, run["port"])
        with socket.create_connection(address, timeout=5) as connection:
            request = {"token": run["token"], "command": command}
            connection.sendall(json.dumps(request).encode() + b"\n")
            answer = connection.makefile("rb").readline()
        return dict(json.loads(answer))
    except OSError, ValueError, KeyError:
        return None
