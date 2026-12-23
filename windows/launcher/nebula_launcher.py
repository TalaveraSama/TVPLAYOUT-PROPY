"""Nebula for Windows.

    nebula_launcher.py                start, with a window
    nebula_launcher.py --background   the same, minimized and without a browser
    nebula_launcher.py run            start without a window, until `stop`
    nebula_launcher.py status         print the state; exit code 0 when ready
    nebula_launcher.py stop           stop it and wait for the end

The data directory is NEBULA_DATA_DIR, or the one chosen in the installer.
"""

import argparse
import json
import sys
import time

from supervisor import InstanceLock, Nebula, find_data_dir, send_command


def run_without_window(nebula: Nebula) -> int:
    nebula.start()
    message = ""
    try:
        while not nebula.stopped.wait(0.3):
            if message != (message := nebula.error or nebula.message):
                print(message, flush=True)
            if nebula.error:
                nebula.stop()
    except KeyboardInterrupt:
        nebula.stop()
        nebula.stopped.wait()
    return 1 if nebula.error else 0


def start(command: str, *, background: bool) -> int:
    data_dir = find_data_dir()
    lock = InstanceLock(data_dir / "launcher.lock")
    if not lock.acquire():
        state = send_command(data_dir, "show")
        if state and state["ready"] and command == "run":
            print(f"Nebula ya está funcionando en {state['url']}")
        return 0
    nebula = Nebula(data_dir)
    try:
        nebula.listen()
        if command == "run":
            return run_without_window(nebula)
        from window import run_window

        run_window(nebula, background=background)
        return 0
    finally:
        nebula.close_control()
        lock.release()


def status() -> int:
    state = send_command(find_data_dir(), "status")
    print(json.dumps(state, ensure_ascii=False, indent=2))
    return 0 if state and state["ready"] else 1


def stop() -> int:
    data_dir = find_data_dir()
    if send_command(data_dir, "stop") is None:
        return 0  # not running
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        time.sleep(0.5)
        if send_command(data_dir, "status") is None:
            return 0
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Nebula para Windows")
    parser.add_argument(
        "command",
        nargs="?",
        default="start",
        choices=("start", "run", "status", "stop"),
    )
    parser.add_argument("--background", action="store_true")
    args = parser.parse_args()
    if args.command == "status":
        return status()
    if args.command == "stop":
        return stop()
    try:
        return start(args.command, background=args.background)
    except OSError as e:
        if args.command == "run":
            raise
        from window import show_error

        show_error(f"Nebula no puede arrancar: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
