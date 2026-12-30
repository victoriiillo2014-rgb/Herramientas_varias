from __future__ import annotations

import json
import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

APP_NAME = "VickIA"
BG = "#dceeff"
PANEL = "#f4f9ff"
NAVY = "#102b4e"
CYAN = "#28c7e8"
CORAL = "#ff806f"
TEXT = "#183451"

TOOLS = {
    "Cambiador": "cambiador",
    "Catalogador": "catalogador",
    "Compositor": "compositor",
    "Traslador": "traslador",
    "Reparación de armario": "reparacion_armario",
    "Recortadora Convertible": "recortadora_convertible",
}

def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent

def resource_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", app_dir()))
    candidate = base / name
    return candidate if candidate.exists() else app_dir() / name

CONFIG_PATH = app_dir() / "vickia_config.json"

def load_config() -> dict:
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return {key: str(data.get(key, "")) for key in TOOLS.values()}
    except (OSError, ValueError, TypeError):
        return {key: "" for key in TOOLS.values()}

def save_config(data: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

class VickIA:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.config = load_config()
        self.root.title(APP_NAME)
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.set_icon()
        self.show_main()

    def set_icon(self):
        icon = resource_path("icono.ico")
        if icon.exists():
            try:
                self.root.iconbitmap(default=str(icon))
            except tk.TclError:
                pass

    def center_window(self, window, width, height):
        window.update_idletasks()
        screen_w = window.winfo_screenwidth()
        screen_h = window.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        window.geometry(f"{width}x{height}+{x}+{y}")

    def clear(self):
        for child in self.root.winfo_children():
            child.destroy()

    def frame(self, width=390):
        outer = tk.Frame(self.root, bg=BG, padx=24, pady=20)
        outer.pack(fill="both", expand=True)
        outer.configure(width=width)
        outer.pack_propagate(False)
        return outer

    def heading(self, parent, subtitle=None):
        tk.Label(parent, text="Suite VickIA", font=("Segoe UI", 27, "bold"),
                 fg=NAVY, bg=BG).pack(pady=(0, 2))
        tk.Frame(parent, bg=CYAN, height=3, width=72).pack(pady=(0, 8))
        if subtitle:
            tk.Label(parent, text=subtitle, font=("Segoe UI", 11, "bold"),
                     fg=TEXT, bg=BG).pack(pady=(0, 12))

    def make_button(self, parent, label, command, *, accent=False):
        color = "#d5f4fb" if accent else PANEL
        b = tk.Button(parent, text=label, command=command,
                      font=("Segoe UI", 12, "bold"), fg=NAVY, bg=color,
                      activebackground="#b9eefa", activeforeground=NAVY,
                      relief="flat", bd=0, cursor="hand2",
                      highlightthickness=1, highlightbackground="#a9cce6",
                      padx=12, pady=11)
        b.pack(fill="x", pady=5)
        return b

    def footer(self, parent, left_text, left_command):
        row = tk.Frame(parent, bg=BG)
        row.pack(side="bottom", fill="x", pady=(14, 0))
        tk.Button(row, text=left_text, command=left_command, font=("Segoe UI", 9),
                  fg=NAVY, bg=BG, activebackground=BG, relief="flat",
                  cursor="hand2").pack(side="left")
        tk.Button(row, text="Salir", command=self.root.destroy, font=("Segoe UI", 9),
                  fg="#a64b4b", bg=BG, activebackground=BG, relief="flat",
                  cursor="hand2").pack(side="right")

    def show_main(self):
        self.clear()
        self.center_window(self.root, 390, 565)
        p = self.frame()
        self.heading(p, "escoge la aplicación que deseas iniciar")
        for label in ("Cambiador", "Catalogador", "Compositor"):
            self.make_button(p, label, lambda n=label: self.launch(n))
        self.make_button(p, "Herramientas varias", self.show_extras, accent=True)
        self.footer(p, "Ajustes", self.open_settings)

    def show_extras(self):
        self.clear()
        self.root.geometry("390x565")
        p = self.frame()
        self.heading(p, "Herramientas varias")
        for label in ("Traslador", "Reparación de armario", "Recortadora Convertible"):
            self.make_button(p, label, lambda n=label: self.launch(n))
        self.footer(p, "Volver", self.show_main)

    def launch(self, label):
        key = TOOLS[label]
        raw_path = self.config.get(key, "").strip().strip('"')
        if not raw_path:
            messagebox.showwarning(APP_NAME, f"Aún no has indicado dónde está «{label}».\n\nPuedes configurarlo desde Ajustes.", parent=self.root)
            return
        path = Path(os.path.expandvars(raw_path)).expanduser()
        if not path.is_file():
            messagebox.showerror(APP_NAME, f"No encuentro el ejecutable de «{label}»:\n\n{path}\n\nRevisa su ubicación en Ajustes.", parent=self.root)
            return
        try:
            subprocess.Popen([str(path)], cwd=str(path.parent))
            self.root.iconify()
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"No se pudo abrir «{label}»:\n{exc}", parent=self.root)

    def open_settings(self):
        win = tk.Toplevel(self.root)
        win.title("VickIA · Ajustes")
        win.configure(bg=BG)
        win.resizable(False, False)
        win.geometry("920x500")
        try:
            icon = resource_path("icono.ico")
            if icon.exists():
                win.iconbitmap(default=str(icon))
        except tk.TclError:
            pass

        tk.Label(win, text="Ajustes de VickIA", font=("Segoe UI", 19, "bold"),
                 fg=NAVY, bg=BG).pack(pady=(16, 2))
        tk.Label(win, text="Selecciona el ejecutable de cada herramienta. Las rutas se guardan junto a VickIA.",
                 font=("Segoe UI", 9), fg=TEXT, bg=BG).pack(pady=(0, 12))

        body = tk.Frame(win, bg=BG, padx=18)
        body.pack(fill="both", expand=True)
        entries = {}
        status = {}

        for index, (label, key) in enumerate(TOOLS.items()):
            col, row = index % 2, index // 2
            cell = tk.Frame(body, bg=PANEL, padx=10, pady=8,
                            highlightthickness=1, highlightbackground="#c5dced")
            cell.grid(row=row, column=col, sticky="ew", padx=7, pady=6)
            body.grid_columnconfigure(col, weight=1)
            tk.Label(cell, text=label, font=("Segoe UI", 10, "bold"),
                     fg=NAVY, bg=PANEL, anchor="w").pack(fill="x")
            line = tk.Frame(cell, bg=PANEL)
            line.pack(fill="x", pady=(5, 0))
            var = tk.StringVar(value=self.config.get(key, ""))
            entry = tk.Entry(line, textvariable=var, font=("Segoe UI", 9),
                             relief="solid", bd=1, width=47)
            entry.pack(side="left", fill="x", expand=True)
            entries[key] = var
            def browse(v=var):
                selected = filedialog.askopenfilename(
                    parent=win, title="Seleccionar ejecutable",
                    filetypes=[("Aplicaciones", "*.exe"), ("Todos los archivos", "*.*")]
                )
                if selected:
                    v.set(selected)
            tk.Button(line, text="Examinar…", command=browse, font=("Segoe UI", 9),
                      fg=NAVY, bg="#d5f4fb", relief="flat", padx=8).pack(side="left", padx=(7, 0))
            stat = tk.Label(cell, text="", font=("Segoe UI", 8), bg=PANEL, anchor="w")
            stat.pack(fill="x", pady=(3, 0))
            status[key] = stat

        def refresh_status(*_):
            for key, var in entries.items():
                value = var.get().strip().strip('"')
                valid = bool(value) and Path(os.path.expandvars(value)).is_file()
                status[key].configure(text=("● Ruta válida" if valid else ("○ Sin configurar" if not value else "● No se encuentra el archivo")),
                                      fg=("#16804a" if valid else "#a16b36"))

        for var in entries.values():
            var.trace_add("write", refresh_status)
        refresh_status()

        bottom = tk.Frame(win, bg=BG, padx=20, pady=12)
        bottom.pack(fill="x")
        def save_and_close():
            self.config = {key: var.get().strip().strip('"') for key, var in entries.items()}
            try:
                save_config(self.config)
            except OSError as exc:
                messagebox.showerror(APP_NAME, f"No se pudo guardar la configuración:\n{exc}", parent=win)
                return
            win.destroy()
        tk.Button(bottom, text="Guardar", command=save_and_close,
                  font=("Segoe UI", 10, "bold"), fg="white", bg=NAVY,
                  activebackground="#24496e", relief="flat", padx=22, pady=7).pack(side="right")
        tk.Button(bottom, text="Volver", command=win.destroy,
                  font=("Segoe UI", 10), fg=NAVY, bg=BG, relief="flat",
                  padx=16, pady=7).pack(side="right", padx=8)
        win.transient(self.root)
        self.center_window(win, 920, 500)
        win.lift()
        win.grab_set()

def main():
    root = tk.Tk()
    VickIA(root)
    root.mainloop()

if __name__ == "__main__":
    main()
