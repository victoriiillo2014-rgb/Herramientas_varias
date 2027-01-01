"""Alojamiento de una aplicación Windows dentro del área de trabajo del Generador."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path


def descendant_process_ids(root_pid, process_rows):
    """Devuelve el PID raíz y todos sus descendientes a partir de pares (PID, PID padre)."""
    accepted = {int(root_pid)}
    rows = [(int(pid), int(parent)) for pid, parent in process_rows]
    changed = True
    while changed:
        changed = False
        for pid, parent in rows:
            if parent in accepted and pid not in accepted:
                accepted.add(pid)
                changed = True
    return accepted


class EmbeddedApplicationHost:
    """Lanza una aplicación y reparenta su ventana principal dentro de un HWND contenedor.

    La integración depende de Windows/Win32 y de que la aplicación permita SetParent.
    Los cuadros de diálogo y ventanas auxiliares pueden seguir siendo ventanas propias.
    """

    def __init__(self, container):
        self.container = container
        self.process = None
        self.hwnd = None
        self._old_parent = None
        self._old_style = None
        self._old_exstyle = None
        self._old_rect = None
        self._configure_binding = None
        self._win32gui = None
        self._win32con = None

    @staticmethod
    def supported():
        return os.name == "nt"

    def _api(self):
        if not self.supported():
            raise RuntimeError("La carga integrada de aplicaciones requiere Windows.")
        if self._win32gui is None:
            try:
                import win32con
                import win32gui
            except Exception as exc:
                raise RuntimeError(
                    "Faltan los componentes de integración de Windows. "
                    "Cierra y vuelve a instalar el Generador portable."
                ) from exc
            self._win32gui, self._win32con = win32gui, win32con
        return self._win32gui, self._win32con

    def launch(self, executable):
        path = Path(executable).expanduser().resolve()
        if not path.is_file() or path.suffix.lower() != ".exe":
            raise FileNotFoundError("Selecciona un archivo .exe válido.")
        if self.process and self.process.poll() is None:
            raise RuntimeError("Ya hay una aplicación abierta en el espacio de trabajo.")
        self.process = subprocess.Popen([str(path)], cwd=str(path.parent))
        return self.process.pid

    def process_ids(self):
        """Devuelve el PID lanzado y sus descendientes directos/indirectos en Windows."""
        if not self.process:
            return set()
        root_pid = int(self.process.pid)
        if not self.supported():
            return {root_pid}
        try:
            import ctypes
            from ctypes import wintypes

            TH32CS_SNAPPROCESS = 0x00000002
            INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

            class PROCESSENTRY32W(ctypes.Structure):
                _fields_ = [
                    ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
                    ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260),
                ]

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
            kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
            kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
            kernel32.Process32FirstW.restype = wintypes.BOOL
            kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
            kernel32.Process32NextW.restype = wintypes.BOOL
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            kernel32.CloseHandle.restype = wintypes.BOOL
            snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
            if snapshot == INVALID_HANDLE_VALUE:
                return {root_pid}
            try:
                entry = PROCESSENTRY32W()
                entry.dwSize = ctypes.sizeof(entry)
                rows = []
                if kernel32.Process32FirstW(snapshot, ctypes.byref(entry)):
                    while True:
                        rows.append((int(entry.th32ProcessID), int(entry.th32ParentProcessID)))
                        if not kernel32.Process32NextW(snapshot, ctypes.byref(entry)):
                            break
                return descendant_process_ids(root_pid, rows)
            finally:
                kernel32.CloseHandle(snapshot)
        except Exception:
            return {root_pid}

    def find_main_window(self):
        if not self.process or self.process.poll() is not None:
            return None
        gui, _ = self._api()
        candidates = []
        process_ids = self.process_ids()

        def collect(hwnd, _):
            try:
                if gui.IsWindowVisible(hwnd) and gui.GetWindowThreadProcessId(hwnd)[1] in process_ids:
                    title = gui.GetWindowText(hwnd)
                    rect = gui.GetWindowRect(hwnd)
                    area = max(0, rect[2]-rect[0]) * max(0, rect[3]-rect[1])
                    if area > 0:
                        pid = gui.GetWindowThreadProcessId(hwnd)[1]
                        candidates.append((pid == self.process.pid, area, hwnd, title))
            except Exception:
                pass
            return True

        gui.EnumWindows(collect, None)
        if not candidates:
            return None
        candidates.sort(reverse=True)
        return candidates[0][2]

    def attach(self, hwnd):
        gui, con = self._api()
        if not hwnd or not gui.IsWindow(hwnd):
            raise RuntimeError("No se ha encontrado una ventana principal válida.")
        self.detach()
        self.hwnd = hwnd
        self._old_parent = gui.GetParent(hwnd)
        self._old_style = gui.GetWindowLong(hwnd, con.GWL_STYLE)
        self._old_exstyle = gui.GetWindowLong(hwnd, con.GWL_EXSTYLE)
        self._old_rect = gui.GetWindowRect(hwnd)
        style = self._old_style
        style &= ~(con.WS_POPUP | con.WS_CAPTION | con.WS_THICKFRAME |
                   con.WS_MINIMIZEBOX | con.WS_MAXIMIZEBOX | con.WS_SYSMENU)
        style |= con.WS_CHILD | con.WS_VISIBLE | con.WS_CLIPCHILDREN | con.WS_CLIPSIBLINGS
        gui.SetParent(hwnd, self.container.winfo_id())
        gui.SetWindowLong(hwnd, con.GWL_STYLE, style)
        gui.SetWindowPos(hwnd, 0, 0, 0, max(1, self.container.winfo_width()),
                         max(1, self.container.winfo_height()),
                         con.SWP_NOZORDER | con.SWP_NOACTIVATE | con.SWP_FRAMECHANGED | con.SWP_SHOWWINDOW)
        gui.ShowWindow(hwnd, con.SW_SHOW)
        if self._configure_binding:
            try:
                self.container.unbind("<Configure>", self._configure_binding)
            except Exception:
                pass
        self._configure_binding = self.container.bind("<Configure>", self._on_resize, add="+")
        return True

    def _on_resize(self, _event=None):
        self.resize()

    def resize(self):
        if not self.hwnd:
            return
        try:
            gui, con = self._api()
            if gui.IsWindow(self.hwnd):
                gui.SetWindowPos(self.hwnd, 0, 0, 0,
                                 max(1, self.container.winfo_width()),
                                 max(1, self.container.winfo_height()),
                                 con.SWP_NOZORDER | con.SWP_NOACTIVATE)
        except Exception:
            pass

    def detach(self):
        if not self.hwnd:
            return
        try:
            gui, con = self._api()
            if gui.IsWindow(self.hwnd):
                gui.SetParent(self.hwnd, self._old_parent or 0)
                if self._old_style is not None:
                    gui.SetWindowLong(self.hwnd, con.GWL_STYLE, self._old_style)
                if self._old_exstyle is not None:
                    gui.SetWindowLong(self.hwnd, con.GWL_EXSTYLE, self._old_exstyle)
                if self._old_rect and len(self._old_rect) == 4:
                    left, top, right, bottom = self._old_rect
                    gui.SetWindowPos(self.hwnd, 0, left, top, max(1, right-left), max(1, bottom-top),
                                     con.SWP_NOZORDER | con.SWP_FRAMECHANGED | con.SWP_SHOWWINDOW)
        except Exception:
            pass
        self.hwnd = None
        self._old_parent = self._old_style = self._old_exstyle = self._old_rect = None
        if self._configure_binding:
            try:
                self.container.unbind("<Configure>", self._configure_binding)
            except Exception:
                pass
            self._configure_binding = None

    def close(self, terminate=True):
        self.detach()
        process = self.process
        self.process = None
        if not process or not terminate or process.poll() is not None:
            return

        # En Windows, taskkill /T cierra también los procesos secundarios
        # iniciados por la aplicación alojada, evitando dejar procesos huérfanos.
        if os.name == "nt":
            try:
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5.0,
                    check=False,
                    creationflags=flags,
                )
                process.wait(timeout=2.0)
                return
            except Exception:
                pass

        try:
            process.terminate()
            process.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            try:
                process.kill()
                process.wait(timeout=2.0)
            except Exception:
                pass
        except Exception:
            pass
