from __future__ import annotations

import importlib
import os
import sys
import tempfile
import tkinter


def run_runtime_check() -> int:
    """Comprueba dependencias y recursos esenciales en la instalación portable."""
    failures = []
    checks = []

    def report(message):
        # En el EXE --windowed de Windows stdout puede no existir.
        if sys.stdout is not None:
            print(message)

    def check(label, operation):
        try:
            operation()
            checks.append(label)
            report(f"[OK] {label}")
        except Exception as exc:
            failures.append((label, str(exc)))
            report(f"[ERROR] {label}: {exc}")

    def check_import(module_name):
        importlib.import_module(module_name)

    check("Intérprete y biblioteca Tcl", lambda: tkinter.Tcl().eval("info library"))

    if os.name == "nt":
        for module in (
            "win32api", "win32con", "win32gui", "win32process",
            "pythoncom", "pywintypes", "pywinauto", "psutil", "pywinauto.controls.uiawrapper",
            "comtypes", "comtypes.client", "PySide6.QtGui", "PySide6.QtWidgets",
            "pynput.mouse", "pynput.keyboard",
        ):
            check(f"Dependencia Windows: {module}", lambda name=module: check_import(name))
    else:
        for module in ("pynput.mouse", "pynput.keyboard"):
            check(f"Dependencia: {module}", lambda name=module: check_import(name))

    app_dir = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))

    def check_writable_data_folder():
        os.makedirs(os.path.join(app_dir, "Configuracion"), exist_ok=True)
        with tempfile.NamedTemporaryFile(prefix=".vickia-check-", dir=app_dir, delete=True):
            pass

    check("Carpeta portable con permisos de escritura", check_writable_data_folder)

    report(f"Comprobaciones correctas: {len(checks)}")
    report(f"Comprobaciones fallidas: {len(failures)}")
    return 1 if failures else 0
