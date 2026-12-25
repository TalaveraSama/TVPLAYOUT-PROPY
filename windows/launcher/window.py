"""The window of Nebula for Windows."""

import ctypes
import os
import socket
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk

from supervisor import (
    APP_DIR,
    FAILED,
    RUNNING,
    STARTING,
    STOPPED,
    Nebula,
    app_version,
)

TITLES = {
    "postgres": "Base de datos (PostgreSQL)",
    "redis": "Mensajería (Redis)",
    "caspar": "Motor de emisión (CasparCG)",
    "server": "Servidor web",
    "worker": "Procesamiento de medios",
}
STATUS = {
    STOPPED: ("Detenido", "#8a8a8a"),
    STARTING: ("Iniciando…", "#b26a00"),
    RUNNING: ("Funcionando", "#1a7f37"),
    FAILED: ("Error", "#c62828"),
}
LAN_WARNING = (
    "Cualquier equipo de tu red podrá abrir Nebula en:\n\n{url}\n\n"
    "Antes, cambia la contraseña inicial del usuario admin. "
    "Si Windows pregunta por el cortafuegos, permite el acceso solo en "
    "redes privadas.\n\n¿Permitir el acceso?"
)


class Window:
    def __init__(self, nebula: Nebula, *, background: bool) -> None:
        self.nebula = nebula
        self.open_when_ready = not background
        self.error_shown = False

        self.root = tk.Tk()
        self.root.title(f"Nebula {app_version()}")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        icon = APP_DIR / "nebula.ico"
        if icon.exists():
            self.root.iconbitmap(default=str(icon))

        frame = ttk.Frame(self.root, padding=16)
        frame.grid()
        ttk.Label(frame, text="Nebula", font=("Segoe UI", 18, "bold")).grid(
            columnspan=2, sticky="w"
        )
        self.message = ttk.Label(frame, wraplength=400)
        self.message.grid(columnspan=2, sticky="w", pady=(0, 10))

        self.status_labels: dict[str, tk.Label] = {}
        for name, title in TITLES.items():
            row = frame.grid_size()[1]
            ttk.Label(frame, text=title).grid(row=row, column=0, sticky="w", pady=2)
            label = tk.Label(frame, font=("Segoe UI", 9, "bold"))
            label.grid(row=row, column=1, sticky="e")
            self.status_labels[name] = label

        self.lan = tk.BooleanVar(value=False)
        self.lan_check = ttk.Checkbutton(
            frame,
            text="Permitir el acceso desde otros equipos de la red",
            variable=self.lan,
            command=self.toggle_lan,
            state="disabled",
        )
        self.lan_check.grid(columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(
            frame,
            text="Primer acceso: usuario admin, contraseña nebula. "
            "Cámbiala en cuanto entres.",
            foreground="#555555",
            wraplength=400,
        ).grid(columnspan=2, sticky="w", pady=(8, 12))

        buttons = ttk.Frame(frame)
        buttons.grid(columnspan=2, sticky="ew")
        self.open_button = ttk.Button(
            buttons, text="Abrir Nebula", command=self.open_browser, state="disabled"
        )
        self.open_button.grid(row=0, column=0, padx=(0, 6))
        ttk.Button(
            buttons,
            text="Carpeta de medios",
            command=lambda: self.open_folder(nebula.media_dir),
        ).grid(row=0, column=1, padx=6)
        ttk.Button(
            buttons,
            text="Datos y registros",
            command=lambda: self.open_folder(nebula.data_dir),
        ).grid(row=0, column=2, padx=6)
        self.stop_button = ttk.Button(buttons, text="Detener", command=self.quit)
        self.stop_button.grid(row=0, column=3, padx=(6, 0))

        if background:
            self.root.iconify()
        nebula.on_show = self.show
        self.show_requested = threading.Event()
        self.refresh()

    # Called from other threads: tkinter is only used in refresh()

    def show(self) -> None:
        self.show_requested.set()

    # Window

    def refresh(self) -> None:
        nebula = self.nebula
        for name, label in self.status_labels.items():
            text, color = STATUS[nebula.status[name]]
            label.config(text=text, foreground=color)
        self.message.config(text=nebula.error or nebula.message)
        self.open_button.config(state="normal" if nebula.ready else "disabled")
        self.lan_check.config(state="normal" if nebula.ready else "disabled")
        if nebula.ready:
            self.lan.set(nebula.config.lan_access)
            if self.open_when_ready:
                self.open_when_ready = False
                self.open_browser()
        if self.show_requested.is_set():
            self.show_requested.clear()
            self.root.deiconify()
            self.root.lift()
            if nebula.ready:
                self.open_browser()
        if nebula.stopped.is_set():
            self.root.destroy()
            return
        if nebula.error and not self.error_shown:
            self.error_shown = True
            self.root.deiconify()
            messagebox.showerror("Nebula", nebula.error, parent=self.root)
        self.root.after(300, self.refresh)

    def open_browser(self) -> None:
        webbrowser.open(self.nebula.url)

    @staticmethod
    def open_folder(path: Path) -> None:
        if path.exists():
            os.startfile(path)

    def toggle_lan(self) -> None:
        enabled = self.lan.get()
        url = f"http://{socket.gethostname()}:{self.nebula.config.http_port}"
        if enabled and not messagebox.askyesno(
            "Nebula", LAN_WARNING.format(url=url), icon="warning", parent=self.root
        ):
            self.lan.set(False)
            return
        # Waits for the server to stop: not in the thread of the window
        threading.Thread(
            target=self.nebula.set_lan_access, args=(enabled,), daemon=True
        ).start()

    def quit(self) -> None:
        if self.nebula.ready and not messagebox.askyesno(
            "Nebula",
            "Se detendrán el servidor, las conversiones en curso y el control "
            "de emisión.\n\n¿Detener Nebula?",
            parent=self.root,
        ):
            return
        self.stop_button.config(state="disabled")
        self.nebula.stop()

    def run(self) -> None:
        self.root.mainloop()


def run_window(nebula: Nebula, *, background: bool) -> None:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)  # not blurred on 4K screens
    # Its own button in the taskbar, not Python's
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Nebula.Windows")
    window = Window(nebula, background=background)
    nebula.start()
    window.run()


def show_error(message: str) -> None:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("Nebula", message)
    root.destroy()
