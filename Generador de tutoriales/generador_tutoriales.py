from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
import tkinter as tk

APP_NAME = "Generador de tutoriales"
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "Configuracion" / "ajustes.json"
DEFAULT_PROJECTS = APP_DIR / "Proyectos"
DEFAULT_TESTS = APP_DIR / "Carpeta de pruebas"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".heic", ".heif", ".avif"}
CATEGORIES = ("BASE", "ROPA", "PEINADO", "UÑAS", "POSE", "FONDO", "ACCESORIOS", "OTROS")


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def new_project(name="Mi tutorial"):
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    return {
        "schema_version": 1,
        "app": "Cambiador",
        "name": name,
        "created_at": now,
        "updated_at": now,
        "target_executable": "",
        "window": {"message_position": "center", "message_x": 0.72, "message_y": 0.18},
        "resources": [],
        "steps": [{
            "id": "paso-001",
            "title": "Bienvenida",
            "message": "¡Vamos a hacer tu primera creación!",
            "action": "Lee el mensaje y continúa.",
            "target_control": "",
            "position": "derecha",
            "advance": "manual",
            "completion": "",
            "next_step": "",
            "events": [],
            "resources": []
        }]
    }


class ClickRecorder:
    """Captura eventos globales de entrada mientras se está grabando."""
    def __init__(self, callback):
        self.callback = callback
        self.mouse_listener = None
        self.keyboard_listener = None
        self.started = None
        self.active = False

    def start(self):
        try:
            from pynput import mouse, keyboard
        except Exception as exc:
            raise RuntimeError(f"No se pudo iniciar la grabación de entrada: {exc}") from exc
        self.started = time.monotonic()
        self.active = True

        def mouse_click(x, y, button, pressed):
            if self.active and pressed:
                self.callback({
                    "type": "click", "x": int(x), "y": int(y),
                    "button": str(button), "t": round(time.monotonic() - self.started, 3),
                    "window": self._foreground_title()
                })

        def key_press(key):
            if not self.active:
                return
            try:
                value = key.char
            except AttributeError:
                value = str(key)
            self.callback({
                "type": "key", "key": value,
                "t": round(time.monotonic() - self.started, 3),
                "window": self._foreground_title()
            })

        self.mouse_listener = mouse.Listener(on_click=mouse_click)
        self.keyboard_listener = keyboard.Listener(on_press=key_press)
        self.mouse_listener.start()
        self.keyboard_listener.start()

    @staticmethod
    def _foreground_title():
        if os.name != "nt":
            return ""
        try:
            import win32gui
            hwnd = win32gui.GetForegroundWindow()
            return win32gui.GetWindowText(hwnd)
        except Exception:
            return ""

    def stop(self):
        self.active = False
        for listener in (self.mouse_listener, self.keyboard_listener):
            if listener:
                listener.stop()
        self.mouse_listener = self.keyboard_listener = None


class GuideWindow:
    """Panel de prueba externo; no modifica ni inyecta código en Cambiador."""
    def __init__(self, master, project):
        self.project = project
        self.steps = project.get("steps", [])
        self.index = 0
        self.window = tk.Toplevel(master)
        self.window.title("Prueba del tutorial · Cambiador")
        self.window.geometry("430x300+80+80")
        self.window.minsize(360, 240)
        self.window.attributes("-topmost", True)
        self.window.configure(bg="#14243d")
        body = tk.Frame(self.window, bg="#14243d", padx=20, pady=18)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="VICKIA · TUTORIAL", bg="#14243d", fg="#73d9ff",
                 font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.title_label = tk.Label(body, text="", bg="#14243d", fg="white",
                                    font=("Segoe UI", 17, "bold"), wraplength=380, justify="left")
        self.title_label.pack(anchor="w", pady=(12, 8))
        self.message_label = tk.Label(body, text="", bg="#14243d", fg="#e7eef9",
                                      font=("Segoe UI", 11), wraplength=380, justify="left")
        self.message_label.pack(anchor="w", fill="both", expand=True)
        self.action_label = tk.Label(body, text="", bg="#14243d", fg="#9db3d1",
                                     font=("Segoe UI", 9), wraplength=380, justify="left")
        self.action_label.pack(anchor="w", pady=(8, 12))
        row = tk.Frame(body, bg="#14243d")
        row.pack(fill="x")
        self.back_btn = ttk.Button(row, text="Anterior", command=self.back)
        self.back_btn.pack(side="left")
        self.next_btn = ttk.Button(row, text="Siguiente", command=self.next)
        self.next_btn.pack(side="right")
        self.window.protocol("WM_DELETE_WINDOW", self.window.destroy)
        self.render()

    def render(self):
        if not self.steps:
            self.title_label.configure(text="Este tutorial no tiene pasos")
            self.message_label.configure(text="Vuelve al editor y añade al menos un paso.")
            self.action_label.configure(text="")
            self.next_btn.configure(state="disabled")
            self.back_btn.configure(state="disabled")
            return
        step = self.steps[self.index]
        self.title_label.configure(text=f"{self.index + 1}/{len(self.steps)} · {step.get('title', 'Paso')}")
        self.message_label.configure(text=step.get("message", ""))
        self.action_label.configure(text="Acción: " + (step.get("action") or "Sin acción descrita"))
        self.back_btn.configure(state="normal" if self.index else "disabled")
        self.next_btn.configure(text="Finalizar" if self.index == len(self.steps) - 1 else "Siguiente")

    def back(self):
        self.index = max(0, self.index - 1)
        self.render()

    def next(self):
        if self.index + 1 >= len(self.steps):
            self.window.destroy()
            return
        self.index += 1
        self.render()


class TutorialGenerator:
    def __init__(self, root):
        self.root = root
        root.title(APP_NAME)
        root.geometry("1180x780")
        root.minsize(980, 660)
        root.configure(bg="#0d192c")
        self.config = read_json(CONFIG_PATH, {})
        self.projects_dir = Path(self.config.get("projects_dir", DEFAULT_PROJECTS))
        self.tests_dir = Path(self.config.get("tests_dir", DEFAULT_TESTS))
        self.target_exe = self.config.get("target_exe", "")
        self.project = None
        self.project_path = None
        self.selected_step = None
        self.recorder = None
        self._build_ui()
        self._ensure_folders()
        self._refresh_resources()
        self._set_status("Crea un tutorial nuevo o abre un proyecto existente.")

    def _ensure_folders(self):
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.tests_dir.mkdir(parents=True, exist_ok=True)
        for category in CATEGORIES:
            (self.tests_dir / category).mkdir(parents=True, exist_ok=True)

    def _build_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#0d192c")
        style.configure("Panel.TFrame", background="#172944")
        style.configure("TLabel", background="#0d192c", foreground="#eaf2ff", font=("Segoe UI", 10))
        style.configure("Panel.TLabel", background="#172944", foreground="#eaf2ff")
        style.configure("Title.TLabel", font=("Segoe UI", 24, "bold"), foreground="#ffffff")
        style.configure("TButton", font=("Segoe UI", 10), padding=8)
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=10)
        style.configure("TEntry", padding=5)
        outer = ttk.Frame(root, padding=20)
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 14))
        ttk.Label(header, text=APP_NAME, style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="Diseña recorridos guiados para Cambiador", foreground="#9eb1ce").pack(side="left", padx=18, pady=(10, 0))
        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=(0, 14))
        ttk.Button(actions, text="Nuevo tutorial", style="Accent.TButton", command=self.new).pack(side="left", padx=(0, 7))
        ttk.Button(actions, text="Abrir tutorial…", command=self.open_project).pack(side="left", padx=7)
        ttk.Button(actions, text="Guardar", command=self.save).pack(side="left", padx=7)
        ttk.Button(actions, text="Probar tutorial", style="Accent.TButton", command=self.test).pack(side="left", padx=7)
        ttk.Button(actions, text="Preparar entrega ZIP", command=self.export).pack(side="right", padx=(7, 0))
        ttk.Button(actions, text="Ajustes", command=self.settings).pack(side="right", padx=7)

        body = ttk.Frame(outer)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body, style="Panel.TFrame", padding=12, width=290)
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)
        ttk.Label(left, text="PASOS DEL TUTORIAL", style="Panel.TLabel", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.steps_list = tk.Listbox(left, bg="#102039", fg="#edf4ff", selectbackground="#176b91",
                                     activestyle="none", borderwidth=0, font=("Segoe UI", 10))
        self.steps_list.pack(fill="both", expand=True, pady=10)
        self.steps_list.bind("<<ListboxSelect>>", self._select_step)
        step_buttons = ttk.Frame(left, style="Panel.TFrame")
        step_buttons.pack(fill="x")
        ttk.Button(step_buttons, text="+ Añadir", command=self.add_step).pack(side="left", fill="x", expand=True, padx=(0, 3))
        ttk.Button(step_buttons, text="Eliminar", command=self.delete_step).pack(side="left", fill="x", expand=True, padx=3)
        ttk.Button(step_buttons, text="↑", width=3, command=lambda: self.move_step(-1)).pack(side="left", padx=3)
        ttk.Button(step_buttons, text="↓", width=3, command=lambda: self.move_step(1)).pack(side="left", padx=(3, 0))

        right = ttk.Frame(body, style="Panel.TFrame", padding=16)
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(right, text="EDITOR DEL PASO", style="Panel.TLabel", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        form = ttk.Frame(right, style="Panel.TFrame")
        form.pack(fill="both", expand=True, pady=(12, 0))
        self.title_var = tk.StringVar()
        self.action_var = tk.StringVar()
        self.control_var = tk.StringVar()
        self.position_var = tk.StringVar(value="derecha")
        self.advance_var = tk.StringVar(value="manual")
        self.completion_var = tk.StringVar()
        self.next_var = tk.StringVar()
        self.message_text = tk.Text(form, height=5, wrap="word", bg="#102039", fg="#edf4ff",
                                    insertbackground="white", relief="flat", padx=9, pady=8)
        self._field(form, "Título del paso", self.title_var)
        ttk.Label(form, text="Mensaje exacto que verá el usuario", style="Panel.TLabel").pack(anchor="w", pady=(10, 4))
        self.message_text.pack(fill="x")
        self._field(form, "Acción que debe realizar", self.action_var)
        self._field(form, "Control / elemento que se resalta", self.control_var)
        grid = ttk.Frame(form, style="Panel.TFrame")
        grid.pack(fill="x", pady=(8, 0))
        self._choice(grid, "Posición del mensaje", self.position_var, ("izquierda", "derecha", "arriba", "abajo", "centro", "libre"))
        self._choice(grid, "Avance", self.advance_var, ("manual", "al detectar acción"))
        self._field(form, "Condición de finalización (descripción)", self.completion_var)
        self._field(form, "Siguiente paso / destino", self.next_var)
        rec_row = ttk.Frame(form, style="Panel.TFrame")
        rec_row.pack(fill="x", pady=(12, 4))
        ttk.Button(rec_row, text="Grabar acciones reales", command=self.start_recording).pack(side="left")
        ttk.Button(rec_row, text="Detener grabación", command=self.stop_recording).pack(side="left", padx=8)
        ttk.Button(rec_row, text="Ver eventos", command=self.show_events).pack(side="left")
        ttk.Button(rec_row, text="Recursos del paso", command=self.attach_resource).pack(side="left", padx=8)
        self.event_info = ttk.Label(form, text="Sin eventos grabados.", style="Panel.TLabel")
        self.event_info.pack(anchor="w", pady=(5, 0))
        self.status = ttk.Label(outer, text="", foreground="#9eb1ce")
        self.status.pack(anchor="w", pady=(12, 0))
        self._refresh_steps()

    def _field(self, parent, label, variable):
        ttk.Label(parent, text=label, style="Panel.TLabel").pack(anchor="w", pady=(9, 3))
        ttk.Entry(parent, textvariable=variable).pack(fill="x")

    def _choice(self, parent, label, variable, values):
        box = ttk.Frame(parent, style="Panel.TFrame")
        box.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=8)
        ttk.Label(box, text=label, style="Panel.TLabel").pack(anchor="w")
        ttk.Combobox(box, textvariable=variable, values=values, state="readonly").pack(fill="x", pady=(4, 0))

    def _set_status(self, text):
        self.status.configure(text=text)

    def _require_project(self):
        if self.project is None:
            messagebox.showinfo(APP_NAME, "Crea un tutorial nuevo o abre uno existente.")
            return False
        return True

    def new(self):
        if self.project and not messagebox.askyesno(APP_NAME, "¿Crear un tutorial nuevo? Guarda antes los cambios que quieras conservar."):
            return
        name = simpledialog.askstring("Nuevo tutorial", "Nombre del tutorial:", initialvalue="Primera creación Cambiador")
        if not name:
            return
        self.project = new_project(name.strip())
        self.project["target_executable"] = self.target_exe
        self.project_path = None
        self.selected_step = 0
        self._refresh_steps()
        self._load_step(0)
        self._set_status(f"Nuevo proyecto: {name}")

    def open_project(self):
        path = filedialog.askopenfilename(title="Abrir proyecto de tutorial", initialdir=self.projects_dir,
                                           filetypes=[("Proyecto de tutorial", "*.json"), ("Todos", "*.*")])
        if not path:
            return
        data = read_json(Path(path), None)
        if not isinstance(data, dict) or not isinstance(data.get("steps"), list):
            messagebox.showerror(APP_NAME, "El archivo no contiene un proyecto de tutorial válido.")
            return
        self.project = data
        self.project_path = Path(path)
        self.target_exe = data.get("target_executable", self.target_exe)
        self.selected_step = 0 if data["steps"] else None
        self._refresh_steps()
        if self.selected_step is not None:
            self._load_step(0)
        self._set_status(f"Proyecto abierto: {path}")

    def save(self):
        if not self._require_project():
            return
        self._commit_step()
        if self.project_path is None:
            path = filedialog.asksaveasfilename(title="Guardar proyecto", initialdir=self.projects_dir,
                                                 initialfile=self._safe_name(self.project.get("name", "tutorial")) + ".json",
                                                 defaultextension=".json", filetypes=[("Proyecto JSON", "*.json")])
            if not path:
                return
            self.project_path = Path(path)
        self.project["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
        self.project["target_executable"] = self.target_exe
        write_json(self.project_path, self.project)
        self._set_status(f"Guardado: {self.project_path}")

    @staticmethod
    def _safe_name(value):
        return "".join(c if c.isalnum() or c in "-_ " else "_" for c in value).strip().replace(" ", "_") or "tutorial"

    def _refresh_steps(self):
        self.steps_list.delete(0, "end")
        if not self.project:
            return
        for i, step in enumerate(self.project.get("steps", []), 1):
            self.steps_list.insert("end", f"{i:02d}. {step.get('title') or 'Paso sin título'}")
        if self.selected_step is not None and self.selected_step < self.steps_list.size():
            self.steps_list.selection_set(self.selected_step)
            self.steps_list.activate(self.selected_step)

    def _select_step(self, _event=None):
        selection = self.steps_list.curselection()
        if not selection:
            return
        self._commit_step()
        self._load_step(selection[0])

    def _load_step(self, index):
        if not self.project or not (0 <= index < len(self.project.get("steps", []))):
            return
        self.selected_step = index
        step = self.project["steps"][index]
        self.title_var.set(step.get("title", ""))
        self.action_var.set(step.get("action", ""))
        self.control_var.set(step.get("target_control", ""))
        self.position_var.set(step.get("position", "derecha"))
        self.advance_var.set(step.get("advance", "manual"))
        self.completion_var.set(step.get("completion", ""))
        self.next_var.set(step.get("next_step", ""))
        self.message_text.delete("1.0", "end")
        self.message_text.insert("1.0", step.get("message", ""))
        self.event_info.configure(text=f"{len(step.get('events', []))} eventos grabados · {len(step.get('resources', []))} recursos")
        self._refresh_steps()

    def _commit_step(self):
        if not self.project or self.selected_step is None:
            return
        steps = self.project.get("steps", [])
        if not (0 <= self.selected_step < len(steps)):
            return
        step = steps[self.selected_step]
        step.update({
            "title": self.title_var.get().strip(),
            "message": self.message_text.get("1.0", "end-1c"),
            "action": self.action_var.get().strip(),
            "target_control": self.control_var.get().strip(),
            "position": self.position_var.get(),
            "advance": self.advance_var.get(),
            "completion": self.completion_var.get().strip(),
            "next_step": self.next_var.get().strip()
        })
        self._refresh_steps()

    def add_step(self):
        if not self._require_project():
            return
        self._commit_step()
        n = len(self.project["steps"]) + 1
        step = {
            "id": f"paso-{n:03d}", "title": f"Paso {n}", "message": "",
            "action": "", "target_control": "", "position": "derecha",
            "advance": "manual", "completion": "", "next_step": "",
            "events": [], "resources": []
        }
        self.project["steps"].append(step)
        self._refresh_steps()
        self._load_step(n - 1)

    def delete_step(self):
        if not self._require_project() or self.selected_step is None:
            return
        if not messagebox.askyesno(APP_NAME, "¿Eliminar este paso y sus eventos?"):
            return
        self.project["steps"].pop(self.selected_step)
        self.selected_step = min(self.selected_step, len(self.project["steps"]) - 1) if self.project["steps"] else None
        self._refresh_steps()
        if self.selected_step is not None:
            self._load_step(self.selected_step)
        else:
            self._clear_editor()

    def _clear_editor(self):
        for var in (self.title_var, self.action_var, self.control_var, self.completion_var, self.next_var):
            var.set("")
        self.message_text.delete("1.0", "end")
        self.event_info.configure(text="Sin eventos grabados.")

    def move_step(self, direction):
        if not self._require_project() or self.selected_step is None:
            return
        self._commit_step()
        target = self.selected_step + direction
        steps = self.project["steps"]
        if not 0 <= target < len(steps):
            return
        steps[self.selected_step], steps[target] = steps[target], steps[self.selected_step]
        self._refresh_steps()
        self._load_step(target)

    def start_recording(self):
        if not self._require_project() or self.selected_step is None:
            return
        if self.recorder:
            messagebox.showinfo(APP_NAME, "Ya hay una grabación activa.")
            return
        self._commit_step()
        step = self.project["steps"][self.selected_step]
        try:
            self.recorder = ClickRecorder(lambda event: self.root.after(0, self._record_event, event))
            self.recorder.start()
            self._set_status("GRABANDO entradas globales. No escribas contraseñas ni datos privados. Detén la grabación al terminar.")
            self.event_info.configure(text="Grabación activa…")
        except Exception as exc:
            self.recorder = None
            messagebox.showerror("No se pudo grabar", str(exc))

    def _record_event(self, event):
        if not self.recorder or not self.project or self.selected_step is None:
            return
        self.project["steps"][self.selected_step].setdefault("events", []).append(event)
        count = len(self.project["steps"][self.selected_step]["events"])
        self.event_info.configure(text=f"Grabación activa · {count} eventos capturados")

    def stop_recording(self):
        if not self.recorder:
            return
        self.recorder.stop()
        self.recorder = None
        self._set_status("Grabación detenida. Revisa los eventos antes de exportar.")
        if self.project and self.selected_step is not None:
            self.event_info.configure(text=f"{len(self.project['steps'][self.selected_step].get('events', []))} eventos grabados")

    def show_events(self):
        if not self._require_project() or self.selected_step is None:
            return
        events = self.project["steps"][self.selected_step].get("events", [])
        win = tk.Toplevel(self.root)
        win.title("Eventos grabados")
        win.geometry("650x420")
        text = tk.Text(win, wrap="none")
        text.pack(fill="both", expand=True)
        text.insert("1.0", json.dumps(events, ensure_ascii=False, indent=2))
        text.configure(state="disabled")

    def settings(self):
        win = tk.Toplevel(self.root)
        win.title("Ajustes del Generador")
        win.geometry("760x310")
        win.transient(self.root)
        frame = ttk.Frame(win, padding=18)
        frame.pack(fill="both", expand=True)
        project_var = tk.StringVar(value=str(self.projects_dir))
        tests_var = tk.StringVar(value=str(self.tests_dir))
        exe_var = tk.StringVar(value=self.target_exe)

        def folder_row(label, var):
            row = ttk.Frame(frame)
            row.pack(fill="x", pady=8)
            ttk.Label(row, text=label, width=24).pack(side="left")
            ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True, padx=8)
            ttk.Button(row, text="Elegir…", command=lambda: var.set(filedialog.askdirectory() or var.get())).pack(side="right")

        folder_row("Carpeta de proyectos", project_var)
        folder_row("Carpeta de pruebas", tests_var)
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=8)
        ttk.Label(row, text="Cambiador.exe", width=24).pack(side="left")
        ttk.Entry(row, textvariable=exe_var).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(row, text="Buscar…", command=lambda: exe_var.set(filedialog.askopenfilename(filetypes=[("Cambiador.exe", "Cambiador.exe"), ("Ejecutables", "*.exe")]) or exe_var.get())).pack(side="right")

        def save_settings():
            self.projects_dir = Path(project_var.get()).expanduser()
            self.tests_dir = Path(tests_var.get()).expanduser()
            self.target_exe = exe_var.get().strip()
            self.config = {"projects_dir": str(self.projects_dir), "tests_dir": str(self.tests_dir), "target_exe": self.target_exe}
            write_json(CONFIG_PATH, self.config)
            self._ensure_folders()
            self._refresh_resources()
            if self.project:
                self.project["target_executable"] = self.target_exe
            win.destroy()
            self._set_status("Ajustes guardados.")

        ttk.Button(frame, text="Guardar ajustes", command=save_settings).pack(anchor="e", pady=(12, 0))

    def _refresh_resources(self):
        # Crea la estructura de clasificación sin alterar archivos existentes.
        for category in CATEGORIES:
            (self.tests_dir / category).mkdir(parents=True, exist_ok=True)

    def attach_resource(self):
        if not self._require_project() or self.selected_step is None:
            return
        path = filedialog.askopenfilename(title="Añadir recurso al paso", initialdir=self.tests_dir,
                                          filetypes=[("Imágenes y recursos", "*.jpg *.jpeg *.png *.webp *.bmp *.gif *.tif *.tiff *.heic *.heif *.avif *.pdf *.txt"), ("Todos", "*.*")])
        if not path:
            return
        source = Path(path)
        category = simpledialog.askstring("Clasificar recurso", "Categoría (BASE, ROPA, PEINADO, UÑAS, POSE, FONDO, ACCESORIOS u OTROS):", initialvalue="BASE")
        if not category:
            return
        category = category.strip().upper()
        if category not in CATEGORIES:
            messagebox.showerror(APP_NAME, "Categoría no reconocida.")
            return
        dest_dir = self.tests_dir / category
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / source.name
        if source.resolve() != dest.resolve():
            if dest.exists():
                dest = dest_dir / f"{source.stem}_{int(time.time())}{source.suffix}"
            shutil.copy2(source, dest)
        rel = dest.relative_to(self.tests_dir).as_posix()
        item = {"category": category, "path": rel, "include_in_export": True}
        self.project.setdefault("resources", []).append(item)
        self.project["steps"][self.selected_step].setdefault("resources", []).append(rel)
        self.event_info.configure(text=f"Recurso añadido: {category} · {dest.name}")

    def test(self):
        if not self._require_project():
            return
        self._commit_step()
        target = self.target_exe or self.project.get("target_executable", "")
        if target and Path(target).is_file():
            try:
                subprocess.Popen([target], cwd=str(Path(target).parent))
            except Exception as exc:
                messagebox.showerror(APP_NAME, f"No se pudo abrir Cambiador:\n{exc}")
                return
        elif target:
            messagebox.showwarning(APP_NAME, "La ruta configurada de Cambiador no existe. Se abrirá el panel de prueba sin iniciar la aplicación.")
        else:
            messagebox.showinfo(APP_NAME, "Configura Cambiador.exe en Ajustes para abrir la aplicación real. Se abrirá el panel de prueba.")
        GuideWindow(self.root, self.project)

    def export(self):
        if not self._require_project():
            return
        self._commit_step()
        if self.recorder:
            self.stop_recording()
        if not self.project_path:
            messagebox.showinfo(APP_NAME, "Guarda primero el proyecto.")
            return
        output = filedialog.asksaveasfilename(title="Preparar entrega del tutorial", initialdir=self.projects_dir,
                                               initialfile=self._safe_name(self.project.get("name", "tutorial")) + "_entrega.zip",
                                               defaultextension=".zip", filetypes=[("Archivo ZIP", "*.zip")])
        if not output:
            return
        project_copy = json.loads(json.dumps(self.project))
        project_copy["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
        included = []
        for resource in project_copy.get("resources", []):
            if not resource.get("include_in_export", True):
                continue
            rel = Path(resource.get("path", ""))
            source = (self.tests_dir / rel).resolve()
            try:
                source.relative_to(self.tests_dir.resolve())
            except ValueError:
                continue
            if source.is_file():
                included.append((resource, source))
        manifest = {
            "format": "vickia-tutorial-project",
            "format_version": 1,
            "application": "Cambiador",
            "project_name": project_copy.get("name", ""),
            "created_at": project_copy.get("created_at"),
            "exported_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "files": ["tutorial.json", "manifest.json"] + [f"recursos/{r['path']}" for r, _ in included],
            "notes": ["No se incluye Cambiador.exe.", "Los eventos globales son referencias de grabación; la prueba guiada actual avanza manualmente."]
        }
        try:
            with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
                archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
                archive.writestr("tutorial.json", json.dumps(project_copy, ensure_ascii=False, indent=2))
                for resource, source in included:
                    archive.write(source, f"recursos/{resource['path']}")
            self._set_status(f"Entrega preparada: {output}")
            messagebox.showinfo(APP_NAME, f"ZIP creado correctamente:\n{output}\n\nRecursos incluidos: {len(included)}")
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"No se pudo crear el ZIP:\n{exc}")


if __name__ == "__main__":
    root = tk.Tk()
    app = TutorialGenerator(root)
    root.mainloop()
