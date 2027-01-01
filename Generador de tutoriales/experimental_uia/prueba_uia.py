from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
import threading
import time


class UiaRecorderTest:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Prueba UIA · Pywinauto Recorder")
        self.root.geometry("560x260")
        self.root.minsize(500, 240)
        self.recorder = None
        self.recording = False
        self.output_dir = Path(__file__).resolve().parent / "grabaciones"
        self.output_dir.mkdir(parents=True, exist_ok=True)

        tk.Label(
            root,
            text="Grabador experimental de controles Windows",
            font=("Segoe UI", 14, "bold")
        ).pack(anchor="w", padx=18, pady=(18, 6))
        tk.Label(
            root,
            text=(
                "Abre Cambiador u otra aplicación Python y graba un recorrido corto. "
                "La herramienta intentará identificar controles mediante UI Automation, "
                "no sólo por coordenadas."
            ),
            wraplength=510,
            justify="left"
        ).pack(anchor="w", padx=18)

        row = tk.Frame(root)
        row.pack(fill="x", padx=18, pady=18)
        self.start_button = tk.Button(
            row, text="● Iniciar grabación", command=self.start_recording,
            font=("Segoe UI", 10, "bold"), padx=10, pady=8
        )
        self.start_button.pack(side="left")
        self.stop_button = tk.Button(
            row, text="Detener y guardar…", command=self.stop_recording,
            state="disabled", padx=10, pady=8
        )
        self.stop_button.pack(side="left", padx=8)

        self.status = tk.StringVar(value="Listo. La prueba utiliza un entorno Python independiente.")
        tk.Label(root, textvariable=self.status, wraplength=510, justify="left").pack(
            anchor="w", padx=18, pady=(0, 8)
        )
        tk.Label(
            root, text="No modifica el Generador ni las aplicaciones que se están documentando.",
            fg="#52647a"
        ).pack(anchor="w", padx=18, pady=(0, 12))
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def start_recording(self):
        if self.recording:
            return
        try:
            from pywinauto_recorder import Recorder
            self.status.set("Inicializando el inspector y el grabador…")
            self.root.update_idletasks()
            self.recorder = Recorder()
            # Recorder crea su hilo de observación al construirse.
            time.sleep(0.8)
            self.recorder.start_recording()
            self.recording = True
            self.start_button.configure(state="disabled")
            self.stop_button.configure(state="normal")
            self.status.set(
                "GRABANDO. Cambia a Cambiador y realiza unos pocos clics. "
                "Vuelve aquí para detener la grabación."
            )
        except Exception as exc:
            self.recorder = None
            self.recording = False
            self.status.set("No se pudo iniciar el grabador.")
            messagebox.showerror(
                "Prueba UIA",
                "No se pudo iniciar Pywinauto Recorder.\n\n"
                f"{type(exc).__name__}: {exc}\n\n"
                "Comprueba que la instalación aislada terminó correctamente."
            )

    def stop_recording(self):
        if not self.recording or self.recorder is None:
            return
        self.stop_button.configure(state="disabled")
        self.status.set("Procesando los eventos y preparando el script…")
        self.root.update_idletasks()
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            self.recorder.output_folder = str(self.output_dir)
            generated = self.recorder.stop_recording()
            if generated:
                source = Path(generated)
                if not source.is_absolute():
                    source = Path.cwd() / source
                destination = filedialog.asksaveasfilename(
                    title="Guardar script UIA grabado",
                    initialdir=str(self.output_dir),
                    initialfile=source.name,
                    defaultextension=".py",
                    filetypes=[("Script Python", "*.py")]
                )
                if destination:
                    destination_path = Path(destination)
                    if source.exists() and source.resolve() != destination_path.resolve():
                        destination_path.write_bytes(source.read_bytes())
                    elif not source.exists():
                        messagebox.showwarning(
                            "Archivo no localizado",
                            f"El grabador indicó esta ruta, pero no se encontró:\n{source}"
                        )
                    self.status.set(f"Grabación guardada: {destination_path}")
                    messagebox.showinfo(
                        "Grabación terminada",
                        "Se ha guardado el script UIA. Revísalo antes de reutilizarlo."
                    )
                else:
                    self.status.set(f"Script generado en: {source}")
            else:
                self.status.set("No se generó ningún script (puede que hubiera muy pocos eventos).")
        except Exception as exc:
            self.status.set("La grabación terminó con un error.")
            messagebox.showerror(
                "Error al detener",
                f"{type(exc).__name__}: {exc}"
            )
        finally:
            try:
                self.recorder.quit()
            except Exception:
                pass
            self.recorder = None
            self.recording = False
            self.start_button.configure(state="normal")
            self.stop_button.configure(state="disabled")

    def close(self):
        if self.recording:
            if not messagebox.askyesno(
                "Salir durante la grabación",
                "Hay una grabación activa. ¿Quieres detenerla y salir?"
            ):
                return
            self.stop_recording()
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    UiaRecorderTest(window)
    window.mainloop()
