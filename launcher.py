from __future__ import annotations

import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

class Suite:
    def __init__(self, root):
        self.root = root
        root.title("Herramientas varias")
        root.configure(bg="#101b31")
        root.geometry("820x560")
        root.minsize(720, 480)
        try:
            root.state("zoomed")
        except tk.TclError:
            pass
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#101b31")
        style.configure("Card.TFrame", background="#172640")
        style.configure("Title.TLabel", background="#101b31", foreground="white", font=("Segoe UI", 26, "bold"))
        style.configure("Sub.TLabel", background="#101b31", foreground="#a9bad3", font=("Segoe UI", 11))
        style.configure("CardTitle.TLabel", background="#172640", foreground="white", font=("Segoe UI", 15, "bold"))
        style.configure("CardText.TLabel", background="#172640", foreground="#bdcbe0", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=10)
        outer = ttk.Frame(root, padding=32)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Herramientas varias", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Utilidades independientes para trabajar con tus fotografías y repositorios.", style="Sub.TLabel").pack(anchor="w", pady=(5, 24))
        self.card(outer, "Traslador", "Crear y restaurar copias ZIP de armarios de Catalogador.", ROOT / "Traslador" / "Traslador.exe", ROOT / "Traslador" / "traslador.py")
        self.card(outer, "Reparación Repositorio de Fotos", "Herramienta de reparación del repositorio. Pendiente de incorporar su versión original.", ROOT / "Reparación Repositorio de Fotos" / "Reparación Repositorio de Fotos.exe", None, disabled=True)
        self.card(outer, "Recortadora", "Recortar con proporciones de Instagram o convertir formatos y calidad sin modificar el original.", ROOT / "Recortadora IG" / "Recortadora.exe", ROOT / "Recortadora IG" / "recortadora.py")
        ttk.Label(outer, text="Las herramientas se ejecutan localmente. Cada una conserva sus propios archivos y configuración.", style="Sub.TLabel", wraplength=700).pack(anchor="w", pady=(18, 0))

    def card(self, parent, title, description, exe, script, disabled=False):
        card = ttk.Frame(parent, style="Card.TFrame", padding=18)
        card.pack(fill="x", pady=6)
        top = ttk.Frame(card, style="Card.TFrame")
        top.pack(fill="x")
        ttk.Label(top, text=title, style="CardTitle.TLabel").pack(side="left")
        btn = ttk.Button(top, text="Abrir herramienta", command=lambda: self.launch(exe, script))
        btn.pack(side="right")
        if disabled:
            btn.configure(state="disabled")
        ttk.Label(card, text=description, style="CardText.TLabel", wraplength=620).pack(anchor="w", pady=(7, 0))

    def launch(self, exe: Path, script: Path | None):
        try:
            if exe.is_file():
                subprocess.Popen([str(exe)], cwd=str(exe.parent))
            elif script and script.is_file():
                subprocess.Popen([sys.executable, str(script)], cwd=str(script.parent))
            else:
                messagebox.showwarning("Herramienta no disponible", f"No encuentro el ejecutable:\n{exe}\n\nCompila o descarga el paquete completo.")
        except Exception as exc:
            messagebox.showerror("No se pudo abrir", str(exc))

if __name__ == "__main__":
    root = tk.Tk()
    Suite(root)
    root.mainloop()
