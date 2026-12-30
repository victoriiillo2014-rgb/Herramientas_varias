from __future__ import annotations
import json, os, queue, shutil, sys, threading, zipfile
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP_NAME = "Traslador"
STATE_FILES = (
    "fotos_ya_analizadas.json",
    ".catalogador_registro.json",
    ".catalogador_recortes.json",
    "fotos_hash_visuales.json",
    ".catalogador_historial_limpiado_v1",
)
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}

def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default

def merge_state(name, source, target):
    if name in ("fotos_ya_analizadas.json", ".catalogador_registro.json", "fotos_hash_visuales.json"):
        a = read_json(source, [])
        b = read_json(target, [])
        if isinstance(a, list) and isinstance(b, list):
            merged = list(dict.fromkeys([str(x) for x in b] + [str(x) for x in a]))
            target.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
            return len(merged) - len(b)
    if name == ".catalogador_recortes.json":
        a, b = read_json(source, {}), read_json(target, {})
        if isinstance(a, dict) and isinstance(b, dict):
            merged = dict(b)
            merged.update(a)
            target.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
            return len(set(merged) - set(b))
    if name == ".catalogador_historial_limpiado_v1":
        if source.exists() and not target.exists():
            shutil.copy2(source, target)
            return 1
        return 0
    return 0

class Traslador:
    def __init__(self, root):
        self.root = root
        root.title("Traslador")
        root.geometry("690x590")
        root.minsize(620, 520)
        root.configure(bg="#f3f5f8")
        self.exe = None
        self.armario = None
        self.events = queue.Queue()
        self.busy = False
        self._ui()
        self.root.after(100, self._poll)

    def _ui(self):
        style = ttk.Style()
        try: style.theme_use("clam")
        except tk.TclError: pass
        style.configure("TFrame", background="#f3f5f8")
        style.configure("Panel.TFrame", background="white")
        style.configure("TLabel", background="#f3f5f8", foreground="#202938", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 23, "bold"), foreground="#172033")
        style.configure("TButton", font=("Segoe UI", 10), padding=9)
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=11)
        outer = ttk.Frame(self.root, padding=26); outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Traslador", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Copia y recupera armarios de Catalogador.", foreground="#667085").pack(anchor="w", pady=(4,18))
        panel = ttk.Frame(outer, style="Panel.TFrame", padding=18); panel.pack(fill="x")
        ttk.Label(panel, text="1. Localiza Catalogador.exe", background="white", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        row = ttk.Frame(panel, style="Panel.TFrame"); row.pack(fill="x", pady=(10,5))
        self.exe_label = ttk.Label(row, text="Todavía no has seleccionado Catalogador.", background="white", foreground="#667085")
        self.exe_label.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Buscar EXE", command=self.choose_exe).pack(side="right")
        self.confirm = ttk.Label(panel, text="Catalogador pendiente de confirmar.", background="white", foreground="#8a5a00")
        self.confirm.pack(anchor="w", pady=(5,0))
        actions = ttk.Frame(outer); actions.pack(fill="x", pady=16)
        self.backup_btn = ttk.Button(actions, text="Crear copia ZIP", style="Primary.TButton", command=self.choose_backup)
        self.backup_btn.pack(side="left", fill="x", expand=True, padx=(0,7))
        self.restore_btn = ttk.Button(actions, text="Restaurar desde ZIP", style="Primary.TButton", command=self.choose_restore)
        self.restore_btn.pack(side="left", fill="x", expand=True, padx=(7,0))
        stats = ttk.Frame(outer, style="Panel.TFrame", padding=18); stats.pack(fill="both", expand=True)
        ttk.Label(stats, text="Progreso", background="white", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.progress = ttk.Progressbar(stats, maximum=100, mode="determinate"); self.progress.pack(fill="x", pady=(12,8))
        self.percent = ttk.Label(stats, text="0 %", background="white", font=("Segoe UI", 10, "bold")); self.percent.pack(anchor="e")
        self.lines = {}
        for key, title in (("photos","Fotos"),("other","Otros archivos / recortes"),("records","Registros"),("same","Idénticos conservados"),("errors","Errores")):
            line = ttk.Frame(stats, style="Panel.TFrame"); line.pack(fill="x", pady=3)
            ttk.Label(line, text=title, background="white").pack(side="left")
            value = ttk.Label(line, text="0 de 0", background="white", font=("Consolas", 10, "bold"))
            value.pack(side="right"); self.lines[key] = value
        self.status = ttk.Label(outer, text="Selecciona Catalogador para empezar.", foreground="#667085")
        self.status.pack(anchor="w", pady=(12,0))

    def choose_exe(self):
        selected = filedialog.askopenfilename(title="Selecciona Catalogador.exe", filetypes=[("Catalogador.exe","Catalogador.exe"),("Ejecutables","*.exe")])
        if not selected: return
        path = Path(selected)
        if path.name.lower() != "catalogador.exe":
            messagebox.showerror("Archivo incorrecto", "Selecciona el ejecutable Catalogador.exe.")
            return
        self.exe = path
        app = path.parent
        config = read_json(app / ".catalogador_config.json", {})
        dest = config.get("destination") if isinstance(config, dict) else None
        self.armario = Path(dest).expanduser() if dest else app / "Repositorio de fotos"
        if not self.armario.is_absolute(): self.armario = (app / self.armario).resolve()
        if not self.armario.exists():
            messagebox.showerror("No encuentro el armario", f"La carpeta configurada no existe:\n{self.armario}")
            self.exe = self.armario = None
            return
        self.exe_label.configure(text=str(path))
        self.confirm.configure(text=f"Catalogador encontrado y confirmado · Armario: {self.armario}", foreground="#247344")
        self.status.configure(text="Ya puedes crear una copia o restaurar otra.")
        self._enable(True)

    def _enable(self, enabled):
        state = "normal" if enabled and not self.busy else "disabled"
        self.backup_btn.configure(state=state); self.restore_btn.configure(state=state)

    def choose_backup(self):
        if not self.armario: return
        out = filedialog.asksaveasfilename(title="Guardar copia del armario", defaultextension=".zip", filetypes=[("Archivo ZIP","*.zip")], initialfile="Copia_Catalogador.zip")
        if out: self._start(self._backup, Path(out))

    def choose_restore(self):
        if not self.armario: return
        archive = filedialog.askopenfilename(title="Selecciona una copia ZIP", filetypes=[("Archivo ZIP","*.zip")])
        if archive and messagebox.askyesno("Confirmar restauración", "Se fusionará la copia con el armario actual. Los archivos coincidentes se actualizarán; los demás se conservarán.\n\n¿Continuar?"):
            self._start(self._restore, Path(archive))

    def _start(self, fn, arg):
        if self.busy: return
        self.busy = True; self._enable(False)
        for k in self.lines: self.lines[k].configure(text="0 de 0")
        self.progress["value"] = 0; self.percent.configure(text="0 %")
        self.status.configure(text="Preparando…")
        threading.Thread(target=fn, args=(arg,), daemon=True).start()

    def _emit(self, **data): self.events.put(data)

    def _backup(self, output):
        try:
            files = [p for p in self.armario.rglob("*") if p.is_file()]
            state = [self.exe.parent / n for n in STATE_FILES if (self.exe.parent / n).is_file()]
            total = len(files) + len(state); done = errors = photos = other = records = 0
            self._emit(init=True, photos=sum(p.suffix.lower() in IMAGE_EXTS for p in files), other=sum(p.suffix.lower() not in IMAGE_EXTS for p in files), records=len(state), total=total)
            output.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                z.writestr("traslador_manifest.json", json.dumps({"format":1,"app":"Catalogador","created":__import__("datetime").datetime.now().isoformat()}, ensure_ascii=False))
                for p in files + state:
                    try:
                        arc = "armario/" + p.relative_to(self.armario).as_posix() if p in files else "registros/" + p.name
                        z.write(p, arc)
                        if p in files:
                            if p.suffix.lower() in IMAGE_EXTS: photos += 1
                            else: other += 1
                        else: records += 1
                    except Exception: errors += 1
                    done += 1
                    self._emit(done=done,total=total,photos_done=photos,other_done=other,records_done=records,errors=errors)
            self._emit(finished=True, ok=errors==0, message=f"Copia creada correctamente:\n{output}", errors=errors)
        except Exception as e: self._emit(finished=True, ok=False, message=f"No se pudo crear la copia:\n{e}")

    def _restore(self, archive):
        try:
            with zipfile.ZipFile(archive, "r") as z:
                members = [i for i in z.infolist() if not i.is_dir() and (i.filename.startswith("armario/") or i.filename.startswith("registros/"))]
                files = [i for i in members if i.filename.startswith("armario/")]
                states = [i for i in members if i.filename.startswith("registros/")]
                total = len(files) + len(states)
                self._emit(init=True, photos=sum(Path(i.filename).suffix.lower() in IMAGE_EXTS for i in files), other=sum(Path(i.filename).suffix.lower() not in IMAGE_EXTS for i in files), records=len(states), total=total)
                done = photos = other = records = same = errors = 0
                for item in members:
                    try:
                        if item.filename.startswith("armario/"):
                            rel = Path(item.filename[len("armario/"):])
                            if rel.is_absolute() or ".." in rel.parts: raise ValueError("Ruta no válida en el ZIP")
                            dest = self.armario / rel
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            data = z.read(item)
                            if dest.exists() and dest.read_bytes() == data:
                                same += 1
                            else:
                                dest.write_bytes(data)
                            if dest.suffix.lower() in IMAGE_EXTS: photos += 1
                            else: other += 1
                        else:
                            name = Path(item.filename).name
                            if name not in STATE_FILES: raise ValueError("Registro desconocido")
                            src_tmp = self.exe.parent / (".traslador_tmp_" + name.replace("/", "_"))
                            src_tmp.write_bytes(z.read(item))
                            try:
                                records += merge_state(name, src_tmp, self.exe.parent / name)
                            finally:
                                src_tmp.unlink(missing_ok=True)
                    except Exception: errors += 1
                    done += 1
                    self._emit(done=done,total=total,photos_done=photos,other_done=other,records_done=records,same=same,errors=errors)
            self._emit(finished=True, ok=errors==0, message=f"Restauración completada correctamente.\nArchivos idénticos conservados: {same}\nErrores: {errors}", errors=errors)
        except Exception as e: self._emit(finished=True, ok=False, message=f"No se pudo restaurar la copia:\n{e}")

    def _poll(self):
        try:
            while True:
                d = self.events.get_nowait()
                if d.get("init"):
                    self.total = d["total"]
                    self.total_photos = d["photos"]; self.total_other = d["other"]; self.total_records = d["records"]
                    self.lines["photos"].configure(text=f"0 de {self.total_photos}")
                    self.lines["other"].configure(text=f"0 de {self.total_other}")
                    self.lines["records"].configure(text=f"0 de {self.total_records}")
                    self.lines["same"].configure(text=f"0 de {self.total}")
                    self.lines["errors"].configure(text=f"0 de {self.total}")
                if "done" in d:
                    total = max(1,d["total"]); done = d["done"]
                    self.progress["value"] = done / total * 100
                    self.percent.configure(text=f"{done} de {total} · {done/total:.0%}")
                    self.lines["photos"].configure(text=f"{d.get('photos_done',0)} de {getattr(self,'total_photos',0)}")
                    self.lines["other"].configure(text=f"{d.get('other_done',0)} de {getattr(self,'total_other',0)}")
                    self.lines["records"].configure(text=f"{d.get('records_done',0)} de {getattr(self,'total_records',0)}")
                    self.lines["same"].configure(text=f"{d.get('same',0)} de {total}")
                    self.lines["errors"].configure(text=f"{d.get('errors',0)} de {total}")
                    self.status.configure(text=f"Procesando: {done} de {total}")
                if d.get("finished"):
                    self.busy = False; self._enable(bool(self.armario))
                    self.status.configure(text="Proceso terminado." if d.get("ok") else "El proceso terminó con errores.")
                    if d.get("ok"): messagebox.showinfo("Traslador",d["message"])
                    else: messagebox.showerror("Traslador",d["message"])
        except queue.Empty: pass
        self.root.after(100,self._poll)

if __name__ == "__main__":
    root=tk.Tk()
    app=Traslador(root)
    root.mainloop()
