"""Builds the installer of Nebula for Windows. Runs on Windows.

    python windows/build.py VERSION            e.g. 6.2.0-windows.1

Needs git, uv and the built frontend (frontend/dist). Everything else is
downloaded, always the same files: the checksums are below. The result is
windows/dist/Nebula-VERSION-Setup.exe and its .sha256.
"""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

WINDOWS_DIR = Path(__file__).resolve().parent
ROOT = WINDOWS_DIR.parent
BUILD = WINDOWS_DIR / "build"
CACHE = BUILD / "downloads"
APP = BUILD / "app"
DIST = WINDOWS_DIR / "dist"

WORKER_REPOSITORY = "https://github.com/nebulabroadcast/nebula-worker"
WORKER_COMMIT = "f80d4dddfab410f9bef31edeca5be5263976dce6"


@dataclass(frozen=True)
class Download:
    url: str
    sha256: str

    def get(self) -> Path:
        path = CACHE / self.url.rsplit("/", 1)[1]
        if not path.exists():
            print(f"Downloading {self.url}", flush=True)
            temp = path.with_suffix(".part")
            request = urllib.request.Request(self.url, headers={"User-Agent": "nebula"})
            with urllib.request.urlopen(request) as response, temp.open("wb") as f:
                shutil.copyfileobj(response, f, 1024 * 1024)
            temp.replace(path)
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        if digest != self.sha256:
            path.unlink()
            raise SystemExit(f"Wrong checksum of {self.url}: {digest}")
        return path


GITHUB = "https://github.com"
PYTHON = Download(
    f"{GITHUB}/astral-sh/python-build-standalone/releases/download/20261215/"
    "cpython-3.14.11+20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz",
    "2f672c11688b2da2978d8cdad544ae6b8260e015a913f0890b57855da0d7a69d",
)
POSTGRESQL = Download(
    "https://get.enterprisedb.com/postgresql/"
    "postgresql-18.7-4-windows-x64-binaries.zip",
    "c9bf7cec5fc3943bd89a3212db22d23394b1b14fa021432395bd1cbd05e77347",
)
REDIS = Download(
    f"{GITHUB}/redis-windows/redis-windows/releases/download/7.2.16/"
    "Redis-7.2.16-Windows-x64-msys2.zip",
    "bcbfda1dda027beaea4d616f8992f9b6353613c1b1f4d0e4a6776940bb036347",
)
FFMPEG = Download(
    f"{GITHUB}/BtbN/FFmpeg-Builds/releases/download/autobuild-2026-11-30-12-45/"
    "ffmpeg-n8.1.3-1018-g945159fc5b-win64-gpl-shared-8.1.zip",
    "c857d67074b27ebbe31f22aaffea840dbf471d199c141b7fa89f1f18c28c4022",
)
# El motor de emisión. El zip incluye sus DLL; el explorador de medios
# (casparcg-scanner) no se usa y se quita al montar la carpeta.
CASPARCG = Download(
    f"{GITHUB}/CasparCG/server/releases/download/v2.5.1-stable/"
    "casparcg-server-v2.5.1-windows.zip",
    "c0756f53f49908fba94f17a43b83d45fd275201e24ab1676530d7bb26832efc6",
)
INNO_SETUP = Download(
    f"{GITHUB}/jrsoftware/issrc/releases/download/is-7_1_1/innosetup-7.1.1-x64.exe",
    "8a5a6711c3766a6e5fb74f280ba0e3551e719ce94538d901fdbd1f8f9920b3f0",
)


def run(*cmd: str | Path, cwd: Path = ROOT) -> None:
    print("+", *cmd, flush=True)
    subprocess.run([str(c) for c in cmd], cwd=cwd, check=True)


def extract(download: Download) -> Path:
    """Extract to a new directory. If it has only a directory, returns that."""
    archive = download.get()
    target = BUILD / "extracted" / hashlib.sha256(archive.name.encode()).hexdigest()[:8]
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            z.extractall(target)
    else:
        with tarfile.open(archive) as t:
            t.extractall(target, filter="data")
    entries = list(target.iterdir())
    return entries[0] if len(entries) == 1 and entries[0].is_dir() else target


def remove(directory: Path, *patterns: str) -> None:
    for pattern in patterns:
        for path in list(directory.glob(pattern)):
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()


#
# Components
#


def add_python() -> None:
    shutil.move(extract(PYTHON), APP / "python")
    remove(
        APP / "python",
        "include",
        "libs",
        "Scripts",
        "Lib/test",
        "Lib/idlelib",
        "Lib/ensurepip",
        "Lib/site-packages/*",
    )


def add_postgresql() -> None:
    source = extract(POSTGRESQL)
    target = APP / "pgsql"
    for name in ("bin", "lib", "share"):
        shutil.copytree(source / name, target / name)
    remove(
        target,
        "bin/stackbuilder*",
        "bin/wx*",
        "lib/*.lib",
        "lib/*.a",
        "lib/pkgconfig",
        "lib/cmake",
        # They need Perl, Python and Tcl
        "lib/*plperl*",
        "lib/*plpython*",
        "lib/pltcl*",
        "share/doc",
        "share/man",
    )
    for path in source.glob("*licen*"):
        add_license("PostgreSQL", path)


def add_redis() -> None:
    source = extract(REDIS)
    program = next(source.rglob("redis-server.exe"))
    (APP / "redis").mkdir()
    for path in program.parent.iterdir():
        if path.suffix == ".dll" or path.name in ("redis-server.exe", "redis-cli.exe"):
            shutil.copy2(path, APP / "redis")
    for path in source.rglob("*"):
        if path.is_file() and re.match(r"(COPYING|LICENSE)", path.name, re.I):
            add_license("Redis", path)


def add_ffmpeg() -> None:
    source = extract(FFMPEG)
    (APP / "ffmpeg" / "bin").mkdir(parents=True)
    for path in (source / "bin").iterdir():
        if path.suffix == ".dll" or path.name in ("ffmpeg.exe", "ffprobe.exe"):
            shutil.copy2(path, APP / "ffmpeg" / "bin")
    add_license("FFmpeg", next(source.glob("LICENSE*")))


def add_casparcg() -> None:
    """El motor de emisión que usa el servicio play, dentro de la instalación."""
    source = extract(CASPARCG)
    target = APP / "casparcg"
    shutil.copytree(source, target)
    remove(
        target,
        "casparcg-scanner-*.exe",  # Nebula no usa su explorador de medios
        "casparcg_auto_restart.bat",
        "casparcg.config",  # Nebula escribe el suyo (casparcg.config.template)
        "casparcg.exp",
        "casparcg.lib",
        "CHANGELOG.md",
        "README.md",
        "cef-cache",
    )
    add_license("CasparCG", source / "LICENSE")


def install_requirements(project: Path, target: Path, *options: str) -> None:
    """The versions of uv.lock, checked with its hashes."""
    requirements = BUILD / f"{target.name}.txt"
    python = APP / "python" / "python.exe"
    export = ["uv", "export", "--quiet", "--frozen", "--no-dev", "--no-emit-project"]
    run(*export, *options, "--python", python, "-o", requirements, cwd=project)
    install = ["uv", "pip", "install", "--python", python, "--target", target]
    # Only wheels: nothing is compiled
    run(*install, "--require-hashes", "--only-binary", ":all:", "-r", requirements)
    remove(target, "bin", "**/tests")


def add_server() -> None:
    ignore = shutil.ignore_patterns("tests", "__pycache__", ".*", "manage", "dist")
    shutil.copytree(ROOT / "backend", APP / "server", ignore=ignore)
    install_requirements(ROOT / "backend", APP / "server-libs", "--group", "server")
    frontend = ROOT / "frontend" / "dist"
    if not (frontend / "index.html").exists():
        raise SystemExit("Build the frontend first: yarn install && yarn build")
    shutil.copytree(frontend, APP / "frontend")
    add_license("Nebula", ROOT / "LICENSE")


def add_worker() -> None:
    source = BUILD / "nebula-worker"
    shutil.rmtree(source, onexc=make_writable)
    source.mkdir()
    git = ("git", "-c", "core.autocrlf=false", "-c", "advice.detachedHead=false")
    run(*git, "init", "--quiet", cwd=source)
    run(
        *git,
        "fetch",
        "--quiet",
        "--depth=1",
        WORKER_REPOSITORY,
        WORKER_COMMIT,
        cwd=source,
    )
    run(*git, "checkout", "--quiet", "FETCH_HEAD", cwd=source)
    patch = WINDOWS_DIR / "patches" / "nebula-worker.patch"
    run(*git, "apply", "--whitespace=nowarn", patch, cwd=source)
    ignore = shutil.ignore_patterns("tests", "__pycache__", ".*", "Dockerfile")
    shutil.copytree(source, APP / "worker", ignore=ignore)
    install_requirements(source, APP / "worker-libs")
    add_license("nebula-worker", source / "LICENSE")


def make_writable(function: object, path: str, error: BaseException) -> None:
    """The files of .git are read only, and Windows doesn't delete them."""
    if isinstance(error, FileNotFoundError):
        return
    os.chmod(path, 0o700)
    os.remove(path)


def add_license(name: str, path: Path) -> None:
    target = APP / "licenses" / name
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target / (path.stem + ".txt"))


def add_own_files(version: str) -> None:
    ignore = shutil.ignore_patterns("__pycache__")
    for name in ("launcher", "defaults", "overlays"):
        shutil.copytree(WINDOWS_DIR / name, APP / name, ignore=ignore)
    shutil.copy2(
        WINDOWS_DIR / "casparcg.config",
        APP / "casparcg" / "casparcg.config.template",
    )
    shutil.copy2(WINDOWS_DIR / "nebula.ico", APP)
    (APP / "version.txt").write_text(version, "utf-8")
    (APP / "licenses" / "LEEME.txt").write_text(
        "\r\n".join(
            [
                "Programas que incluye este instalador, sin modificar salvo el "
                "worker, y dónde está su código fuente:",
                "",
                f"Nebula: {GITHUB}/TalaveraSama/TVPLAYOUT-PROPY (tag v{version})",
                f"nebula-worker: {WORKER_REPOSITORY}/tree/{WORKER_COMMIT}, con el "
                "parche windows/patches/nebula-worker.patch de Nebula",
                *(d.url for d in (PYTHON, POSTGRESQL, REDIS, FFMPEG, CASPARCG)),
                f"FFmpeg: {GITHUB}/BtbN/FFmpeg-Builds y https://ffmpeg.org",
                f"CasparCG Server 2.5.1 (GPLv3): {GITHUB}/CasparCG/server",
                "",
            ]
        ),
        "utf-8-sig",
    )


#
# Microsoft Visual C++ runtime
#

VC_RUNTIME = re.compile(r"(vcruntime|msvcp|concrt|vccorlib|vcomp|mfc)\d.*\.dll")


def add_vc_runtime() -> None:
    """Many computers don't have it. Next to the programs, it isn't needed."""
    program_files = Path(os.environ["ProgramFiles"])
    found = sorted(
        program_files.glob(
            "Microsoft Visual Studio/*/*/VC/Redist/MSVC/*/x64/Microsoft.VC*.CRT"
        )
    )
    if not found:
        raise SystemExit("The runtime of Visual C++ isn't in this computer")
    print(f"Visual C++ runtime: {found[-1]}")
    for dll in found[-1].glob("*.dll"):
        for directory in (APP / "python", APP / "pgsql" / "bin", APP / "casparcg"):
            shutil.copy2(dll, directory)


def check_dlls() -> None:
    """Every DLL a program needs is included or part of Windows."""
    import pefile

    system = Path(os.environ["SystemRoot"]) / "System32"
    components = {
        "python": ("python", "server-libs", "worker-libs"),
        "pgsql": ("pgsql",),
        "redis": ("redis",),
        "ffmpeg": ("ffmpeg",),
        "casparcg": ("casparcg",),
    }
    missing = set()
    for directories in components.values():
        files = [f for d in directories for f in (APP / d).rglob("*")]
        included = {f.name.lower() for f in files}
        for file in files:
            if file.suffix.lower() not in (".exe", ".dll", ".pyd"):
                continue
            pe = pefile.PE(str(file), fast_load=True)
            pe.parse_data_directories(
                pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]
            )
            for entry in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
                name = entry.dll.decode().lower()
                if name in included or name.startswith(("api-ms-win-", "ext-ms-")):
                    continue
                if VC_RUNTIME.fullmatch(name) or not (system / name).exists():
                    missing.add(f"{file.relative_to(APP)} needs {name}")
            pe.close()
    if missing:
        raise SystemExit("Missing DLLs:\n" + "\n".join(sorted(missing)))


#
# Installer
#


def compile_python() -> None:
    """The directory of the program can't be written later."""
    for name in (
        "python/Lib",
        "server",
        "server-libs",
        "worker",
        "worker-libs",
        "launcher",
    ):
        run(
            APP / "python" / "python.exe",
            *("-m", "compileall", "-q", "-j", "0"),
            *("--invalidation-mode", "unchecked-hash", "-s", APP, APP / name),
        )


def make_installer(version: str) -> Path:
    inno = BUILD / "innosetup"
    if not (inno / "ISCC.exe").exists():
        silent = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER")
        run(INNO_SETUP.get(), *silent, f"/DIR={inno}")
    numbers = re.fullmatch(r"(\d+\.\d+\.\d+)-windows\.(\d+)", version)
    file_version = ".".join(numbers.groups()) if numbers else "0.0.0.0"
    run(
        inno / "ISCC.exe",
        "/Qp",
        f"/DVersion={version}",
        f"/DFileVersion={file_version}",
        WINDOWS_DIR / "nebula.iss",
    )
    setup = DIST / f"Nebula-{version}-Setup.exe"
    with setup.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    checksum = setup.with_name(setup.name + ".sha256")
    checksum.write_bytes(f"{digest}  {setup.name}\n".encode())
    return setup


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("version")
    version = parser.parse_args().version
    if not re.fullmatch(r"[0-9A-Za-z.-]+", version):
        raise SystemExit(f"Invalid version: {version}")

    shutil.rmtree(APP, ignore_errors=True)
    shutil.rmtree(DIST, ignore_errors=True)
    for path in (CACHE, APP, DIST):
        path.mkdir(parents=True, exist_ok=True)

    add_python()
    add_postgresql()
    add_redis()
    add_ffmpeg()
    add_casparcg()
    add_server()
    add_worker()
    add_own_files(version)
    add_vc_runtime()
    check_dlls()
    compile_python()
    setup = make_installer(version)
    print(f"{setup}: {setup.stat().st_size / 1024 / 1024:.0f} MB")


if __name__ == "__main__":
    main()
