"""Alojamiento de una aplicación Windows dentro del área de trabajo del Generador."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


def descendant_process_ids(root_pid, process_rows):
    """Devuelve el PID raíz y todos sus descendientes a partir de pares (PID, PID padre)."""
    if isinstance(root_pid, (set, list, tuple, frozenset)):
        accepted = {int(pid) for pid in root_pid}
    else:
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


def same_install_directory(path, target_path):
    """Reconoce procesos auxiliares de la misma instalación, incluso si ya estaban abiertos."""
    if not path or not target_path:
        return False
    try:
        root = os.path.normcase(os.path.realpath(os.path.dirname(target_path)))
        candidate = os.path.normcase(os.path.realpath(path))
        return os.path.commonpath([root, candidate]) == root
    except (OSError, ValueError):
        return False


def window_process_match(pid, process_ids, same_path, same_install, created, launch_time):
    """Solo acepta ventanas atribuibles al lanzamiento; una ventana nueva cualquiera no basta."""
    if int(pid) in set(process_ids or ()):
        return True
    if same_path:
        return True
    return bool(same_install and created is not None and float(created) >= float(launch_time) - 2.0)


def window_candidate_score(pid, root_pid, ownerless, title, area, class_name=""):
    """Puntúa ventanas de forma independiente de la aplicación y su versión."""
    normalized_title = (title or "").strip().casefold()
    normalized_class = (class_name or "").strip().casefold()
    startup_terms = ("cargando", "loading", "splash", "iniciando", "starting", "bienvenido")
    looks_like_startup = any(term in normalized_title for term in startup_terms)
    return (
        int(bool(ownerless)),
        int(not looks_like_startup),
        int(bool(normalized_title)),
        int(int(pid) == int(root_pid)),
        int(normalized_class not in {"tooltips_class32", "#32770"}),
        int(area),
    )


class EmbeddedApplicationHost:
    """Lanza una aplicación y reparenta su ventana principal dentro de un HWND contenedor.

    La integración depende de Windows/Win32 y de que la aplicación permita SetParent.
    Los cuadros de diálogo y ventanas auxiliares pueden seguir siendo ventanas propias.
    """

    def __init__(self, container):
        self.container = container
        self.process = None
        self.executable_path = None
        self._known_process_ids = set()
        self.last_window_scan = []
        self.hwnd = None
        self._old_parent = None
        self._old_style = None
        self._old_exstyle = None
        self._old_rect = None
        self._configure_binding = None
        self._win32gui = None
        self._win32con = None
        self._qt_bridge = None
        self._qt_after_id = None
        self._log_path = self._make_log_path()

    @staticmethod
    def _make_log_path():
        """Guarda el diagnóstico junto al Generador portable, sin tocar la app objetivo."""
        try:
            base = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
            folder = base / "Configuracion" / "logs"
            folder.mkdir(parents=True, exist_ok=True)
            return folder / "embedding.log"
        except Exception:
            return None

    def _log(self, message):
        try:
            if self._log_path:
                stamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
                with self._log_path.open("a", encoding="utf-8") as stream:
                    stream.write(f"[{stamp}] {message}\n")
        except Exception:
            pass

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
        self.executable_path = os.path.normcase(os.path.abspath(str(path)))
        self.last_window_scan = []
        self._launch_time = time.time()
        # Captura el escritorio antes del lanzamiento. Algunas aplicaciones delegan
        # su interfaz a un proceso auxiliar que no conserva relación de padre/PID
        # con el EXE seleccionado; en ese caso la nueva ventana sigue siendo
        # identificable por haber aparecido justo después de este lanzamiento.
        self._prelaunch_hwnds = set()
        try:
            gui, _con = self._api()
            gui.EnumWindows(lambda hwnd, _data: (self._prelaunch_hwnds.add(int(hwnd)) or True), None)
        except Exception as exc:
            self._log(f"AVISO no se pudo capturar escritorio previo: {exc!r}")
        self._log(
            f"LANZAMIENTO exe={self.executable_path} launch_time={self._launch_time} "
            f"ventanas_previas={len(self._prelaunch_hwnds)}"
        )
        self.process = subprocess.Popen([str(path)], cwd=str(path.parent))
        self._known_process_ids = {int(self.process.pid)}
        self._log(f"PROCESO raíz_pid={self.process.pid}")
        return self.process.pid

    def process_ids(self):
        """Devuelve el PID lanzado y sus descendientes directos/indirectos en Windows."""
        if not self.process:
            return set()
        root_pid = int(self.process.pid)
        known = set(self._known_process_ids) or {root_pid}
        if not self.supported():
            self._known_process_ids = known
            return known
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
            if not snapshot or snapshot == INVALID_HANDLE_VALUE:
                return known
            try:
                entry = PROCESSENTRY32W()
                entry.dwSize = ctypes.sizeof(entry)
                rows = []
                if kernel32.Process32FirstW(snapshot, ctypes.byref(entry)):
                    while True:
                        rows.append((int(entry.th32ProcessID), int(entry.th32ParentProcessID)))
                        if not kernel32.Process32NextW(snapshot, ctypes.byref(entry)):
                            break
                # Conserva los procesos secundarios ya observados aunque el lanzador
                # termine y Windows los reasigne a otro proceso padre.
                known.update(descendant_process_ids(known, rows))
                self._known_process_ids = known
                return known
            finally:
                kernel32.CloseHandle(snapshot)
        except Exception:
            self._known_process_ids = known
            return known

    @staticmethod
    def _process_image_path(pid):
        """Obtiene la ruta del ejecutable de un proceso, incluso si es otra instancia."""
        if os.name != "nt":
            return ""
        import ctypes
        from ctypes import wintypes

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD)
        ]
        kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return ""
        try:
            capacity = wintypes.DWORD(32768)
            buffer = ctypes.create_unicode_buffer(capacity.value)
            if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(capacity)):
                return ""
            return os.path.normcase(os.path.abspath(buffer.value))
        finally:
            kernel32.CloseHandle(handle)

    def find_main_window(self):
        """Localiza la ventana incluso si el EXE actúa como lanzador de otro proceso."""
        if not self.process:
            return None
        gui, con = self._api()
        candidates = []
        process_ids = self.process_ids()
        target_path = self.executable_path or ""
        target_name = os.path.basename(target_path).casefold()
        launch_time = getattr(self, "_launch_time", 0.0)
        visible_windows = []
        rejected = []

        def same_file(path):
            if not path or not target_path:
                return False
            try:
                return os.path.samefile(path, target_path)
            except (OSError, ValueError):
                return os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(target_path))


        def process_details(pid):
            image_path = ""
            created = None
            name = ""
            try:
                import psutil
                proc = psutil.Process(int(pid))
                try:
                    image_path = proc.exe()
                except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                    pass
                try:
                    created = proc.create_time()
                except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                    pass
                try:
                    name = proc.name()
                except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                    pass
            except Exception:
                pass
            # psutil puede devolver una ruta vacía por permisos o por el tipo
            # de proceso; completa la consulta mediante la API nativa de Windows.
            if not image_path:
                image_path = self._process_image_path(pid)
            if not name and image_path:
                name = os.path.basename(image_path)
            if image_path:
                image_path = os.path.normcase(os.path.abspath(image_path))
            return image_path, created, name

        def collect(hwnd, _):
            try:
                visible = bool(gui.IsWindowVisible(hwnd))
                _thread_id, raw_pid = gui.GetWindowThreadProcessId(hwnd)
                pid = int(raw_pid)
                title = gui.GetWindowText(hwnd)
                try:
                    class_name = gui.GetClassName(hwnd)
                except Exception:
                    class_name = ""
                try:
                    rect = gui.GetWindowRect(hwnd)
                except Exception:
                    rect = (0, 0, 0, 0)
                width = max(0, rect[2] - rect[0])
                height = max(0, rect[3] - rect[1])
                area = width * height
                image_path, created, image_name = process_details(pid)
                belongs_to_tree = pid in process_ids
                same_path = same_file(image_path)
                same_install = same_install_directory(image_path, target_path)
                same_name = (image_name or os.path.basename(image_path)).casefold() == target_name
                # Algunos lanzadores crean un segundo proceso no descendiente. Se acepta
                # el mismo nombre de ejecutable solo si el proceso nació después del clic.
                launched_peer = bool(same_name and created is not None and created >= launch_time - 2.0)
                new_window = int(hwnd) not in getattr(self, "_prelaunch_hwnds", set())
                # Último recurso controlado: ventana top-level nueva, visible y
                # de tamaño real aparecida después de pulsar «Abrir dentro».
                # No se consideran ventanas que ya existían antes del lanzamiento.
                # Una ventana nueva por sí sola no demuestra que pertenezca a Cambiador.
                matches = window_process_match(
                    pid, process_ids, same_path, same_install, created, launch_time
                ) or launched_peer
                try:
                    owner = int(gui.GetWindow(hwnd, con.GW_OWNER) or 0)
                except Exception:
                    owner = 0
                row = {
                    "hwnd": int(hwnd), "pid": pid, "visible": visible,
                    "title": title, "class": class_name, "rect": rect,
                    "area": area, "path": image_path, "image_name": image_name,
                    "created": created, "tree": belongs_to_tree,
                    "same_path": same_path, "same_install": same_install, "same_name": same_name,
                    "launched_peer": launched_peer, "new_window": new_window, "owner": owner,
                }
                if visible:
                    visible_windows.append(row)
                if not visible or area < 20000 or not matches:
                    rejected.append({
                        "hwnd": int(hwnd), "pid": pid, "visible": visible,
                        "title": title, "class": class_name, "area": area,
                        "path": image_path, "image_name": image_name,
                        "created": created, "tree": belongs_to_tree,
                        "same_path": same_path, "same_install": same_install, "same_name": same_name,
                        "launched_peer": launched_peer, "new_window": new_window,
                        "reason": ("oculta" if not visible else
                                   "área pequeña" if area < 20000 else
                                   "proceso no asociado"),
                    })
                    return True
                # Una ventana nueva por sí sola es un último recurso: si hay una
                # ventana ligada al árbol, ruta o nombre del EXE lanzado, siempre
                # debe ganar frente a una ventana ajena que apareciera a la vez.
                strong_match = bool(
                    window_process_match(
                        pid, process_ids, same_path, same_install, created, launch_time
                    ) or launched_peer
                )
                score = (
                    int(strong_match),
                    *window_candidate_score(
                        pid, self.process.pid, owner == 0, title, area, class_name
                    ),
                )
                candidates.append({
                    "score": score, **row,
                    "strong_match": strong_match,
                    "same_executable": same_path or same_install or launched_peer,
                })
            except Exception as exc:
                self._log(f"ENUM ventana hwnd={hwnd} error={exc!r}")
            return True

        gui.EnumWindows(collect, None)
        candidates.sort(key=lambda item: item["score"], reverse=True)
        self.last_window_scan = [
            {key: value for key, value in item.items() if key not in {"score", "hwnd"}}
            for item in candidates
        ]
        # Este volcado permite distinguir entre una ventana no enumerada, un PID
        # distinto, una ruta alias y un filtro demasiado restrictivo.
        self._log(
            f"BÚSQUEDA root_pid={self.process.pid} pids={sorted(process_ids)} "
            f"objetivo={target_path!r} nombre={target_name!r} "
            f"ventanas_visibles={visible_windows!r} rechazadas={rejected!r} "
            f"candidatos={self.last_window_scan!r}"
        )
        return candidates[0]["hwnd"] if candidates else None

    def window_scan_report(self):
        """Resumen legible para diagnosticar por qué no se pudo alojar una ventana."""
        if not self.last_window_scan:
            return "No se detectaron ventanas visibles del proceso iniciado ni de otra instancia del mismo ejecutable."
        lines = ["Ventanas detectadas:"]
        for item in self.last_window_scan[:8]:
            title = item["title"] or "(sin título)"
            lines.append(
                f'PID {item["pid"]} · {item["class"] or "clase desconocida"} · '
                f'"{title}" · {item["rect"]}'
            )
        return "\n".join(lines)

    def _pump_qt_events(self):
        self._qt_after_id = None
        if not self._qt_bridge or not self.hwnd:
            return
        try:
            self._qt_bridge.pump_events()
            self._qt_after_id = self.container.after(15, self._pump_qt_events)
        except Exception as exc:
            self._log(f"QT event pump detenido: {exc!r}")

    def _try_qt_attach(self, hwnd, old_parent, old_style, old_exstyle):
        """Primera vía: reparentado mediante QWindow.fromWinId()/setParent()."""
        gui, con = self._api()
        bridge = None
        try:
            from qt_window_bridge import QtForeignWindowBridge

            host_hwnd = int(self.container.winfo_id())
            bridge = QtForeignWindowBridge(host_hwnd)
            bridge.attach(int(hwnd))

            style = gui.GetWindowLong(hwnd, con.GWL_STYLE)
            style &= ~(con.WS_POPUP | con.WS_CAPTION | con.WS_THICKFRAME |
                       con.WS_MINIMIZEBOX | con.WS_MAXIMIZEBOX | con.WS_SYSMENU |
                       getattr(con, "WS_MAXIMIZE", 0x01000000) |
                       getattr(con, "WS_MINIMIZE", 0x20000000))
            style |= con.WS_CHILD | con.WS_VISIBLE | con.WS_CLIPCHILDREN | con.WS_CLIPSIBLINGS
            exstyle = gui.GetWindowLong(hwnd, con.GWL_EXSTYLE)
            exstyle &= ~(getattr(con, "WS_EX_APPWINDOW", 0x00040000) |
                         getattr(con, "WS_EX_TOPMOST", 0x00000008))
            gui.SetWindowLong(hwnd, con.GWL_STYLE, style)
            gui.SetWindowLong(hwnd, con.GWL_EXSTYLE, exstyle)
            gui.SetWindowPos(
                hwnd, 0, 0, 0, max(1, self.container.winfo_width()),
                max(1, self.container.winfo_height()),
                con.SWP_NOZORDER | con.SWP_NOACTIVATE |
                con.SWP_FRAMECHANGED | con.SWP_SHOWWINDOW
            )
            bridge.pump_events()
            actual_parent = gui.GetParent(hwnd)
            if actual_parent != host_hwnd:
                raise RuntimeError(
                    f"Qt no confirmó el acoplamiento (parent={actual_parent}, panel={host_hwnd})."
                )

            self._qt_bridge = bridge
            self._qt_after_id = self.container.after(15, self._pump_qt_events)
            self._log(f"ATTACH QT correcto hwnd={hwnd} parent={actual_parent} container={host_hwnd}")
            return True
        except Exception as exc:
            self._log(f"ATTACH QT fallido; se probará Win32 clásico: {exc!r}")
            try:
                gui.SetParent(hwnd, old_parent or 0)
                gui.SetWindowLong(hwnd, con.GWL_STYLE, old_style)
                gui.SetWindowLong(hwnd, con.GWL_EXSTYLE, old_exstyle)
                gui.SetWindowPos(
                    hwnd, 0, 0, 0, max(1, self.container.winfo_width()),
                    max(1, self.container.winfo_height()),
                    con.SWP_NOZORDER | con.SWP_FRAMECHANGED
                )
            except Exception as rollback_error:
                self._log(f"ROLLBACK QT error={rollback_error!r}")
            if bridge:
                try:
                    bridge.release()
                except Exception:
                    pass
            self._qt_bridge = None
            return False

    def attach(self, hwnd):
        gui, con = self._api()
        if not hwnd or not gui.IsWindow(hwnd):
            raise RuntimeError("No se ha encontrado una ventana principal válida.")
        self.detach()

        old_parent = gui.GetParent(hwnd)
        old_style = gui.GetWindowLong(hwnd, con.GWL_STYLE)
        old_exstyle = gui.GetWindowLong(hwnd, con.GWL_EXSTYLE)
        old_rect = gui.GetWindowRect(hwnd)
        self._log(
            f"ATTACH inicio hwnd={hwnd} pid={gui.GetWindowThreadProcessId(hwnd)[1]} "
            f"container_hwnd={self.container.winfo_id()} "
            f"container_size={self.container.winfo_width()}x{self.container.winfo_height()} "
            f"parent_anterior={old_parent} style={old_style:#x} exstyle={old_exstyle:#x} rect={old_rect}"
        )
        self.hwnd = hwnd
        self._old_parent, self._old_style = old_parent, old_style
        self._old_exstyle, self._old_rect = old_exstyle, old_rect

        if self._try_qt_attach(hwnd, old_parent, old_style, old_exstyle):
            if self._configure_binding:
                try:
                    self.container.unbind("<Configure>", self._configure_binding)
                except Exception:
                    pass
            self._configure_binding = self.container.bind("<Configure>", self._on_resize, add="+")
            return True

        style = old_style
        style &= ~(con.WS_POPUP | con.WS_CAPTION | con.WS_THICKFRAME |
                   con.WS_MINIMIZEBOX | con.WS_MAXIMIZEBOX | con.WS_SYSMENU |
                   getattr(con, "WS_MAXIMIZE", 0x01000000) |
                   getattr(con, "WS_MINIMIZE", 0x20000000))
        style |= con.WS_CHILD | con.WS_VISIBLE | con.WS_CLIPCHILDREN | con.WS_CLIPSIBLINGS
        exstyle = old_exstyle & ~(
            getattr(con, "WS_EX_APPWINDOW", 0x00040000) |
            getattr(con, "WS_EX_TOPMOST", 0x00000008)
        )
        try:
            # Se restaura primero el estado maximizado/minimizado y se eliminan
            # los estilos de ventana superior antes de convertirla en hija.
            # El contenido se ajustará después al tamaño disponible del panel.
            gui.ShowWindow(hwnd, con.SW_RESTORE)
            gui.SetWindowLong(hwnd, con.GWL_STYLE, style)
            gui.SetWindowLong(hwnd, con.GWL_EXSTYLE, exstyle)
            previous_parent = gui.SetParent(hwnd, self.container.winfo_id())
            self._log(f"SetParent retorno_parent_anterior={previous_parent} parent_actual={gui.GetParent(hwnd)}")
            gui.SetWindowPos(hwnd, 0, 0, 0, max(1, self.container.winfo_width()),
                             max(1, self.container.winfo_height()),
                             con.SWP_NOZORDER | con.SWP_NOACTIVATE |
                             con.SWP_FRAMECHANGED | con.SWP_SHOWWINDOW)
            if gui.GetParent(hwnd) != self.container.winfo_id():
                raise RuntimeError("Windows no confirmó que Cambiador quedara dentro del panel.")
            gui.ShowWindow(hwnd, con.SW_SHOW)
            self._log(f"ATTACH correcto hwnd={hwnd} parent={gui.GetParent(hwnd)} rect={gui.GetWindowRect(hwnd)}")
            if self._configure_binding:
                try:
                    self.container.unbind("<Configure>", self._configure_binding)
                except Exception:
                    pass
            self._configure_binding = self.container.bind("<Configure>", self._on_resize, add="+")
            return True
        except Exception as exc:
            self._log(f"ATTACH ERROR hwnd={hwnd} error={exc!r}")
            # Si cualquier operación Win32 falla, devuelve la ventana a su estado previo.
            for operation in (
                lambda: gui.SetParent(hwnd, old_parent or 0),
                lambda: gui.SetWindowLong(hwnd, con.GWL_STYLE, old_style),
                lambda: gui.SetWindowLong(hwnd, con.GWL_EXSTYLE, old_exstyle),
                lambda: gui.SetWindowPos(hwnd, 0, old_rect[0], old_rect[1],
                                         max(1, old_rect[2]-old_rect[0]),
                                         max(1, old_rect[3]-old_rect[1]),
                                         con.SWP_NOZORDER | con.SWP_FRAMECHANGED | con.SWP_SHOWWINDOW),
            ):
                try:
                    operation()
                except Exception:
                    pass
            self.hwnd = None
            self._old_parent = self._old_style = self._old_exstyle = self._old_rect = None
            raise RuntimeError(f"No se pudo alojar la ventana seleccionada: {exc}") from exc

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
        hwnd = self.hwnd
        if self._qt_after_id is not None:
            try:
                self.container.after_cancel(self._qt_after_id)
            except Exception:
                pass
            self._qt_after_id = None
        try:
            gui, con = self._api()
            if gui.IsWindow(hwnd):
                operations = [
                    lambda: gui.SetParent(hwnd, self._old_parent or 0),
                    lambda: gui.SetWindowLong(hwnd, con.GWL_STYLE, self._old_style),
                    lambda: gui.SetWindowLong(hwnd, con.GWL_EXSTYLE, self._old_exstyle),
                ]
                if self._old_rect and len(self._old_rect) == 4:
                    left, top, right, bottom = self._old_rect
                    operations.append(lambda: gui.SetWindowPos(
                        hwnd, 0, left, top, max(1, right-left), max(1, bottom-top),
                        con.SWP_NOZORDER | con.SWP_FRAMECHANGED | con.SWP_SHOWWINDOW
                    ))
                for operation in operations:
                    try:
                        operation()
                    except Exception:
                        pass
        except Exception:
            pass
        self.hwnd = None
        self._old_parent = self._old_style = self._old_exstyle = self._old_rect = None
        if self._qt_bridge:
            try:
                self._qt_bridge.release()
            except Exception:
                pass
            self._qt_bridge = None
        if self._configure_binding:
            try:
                self.container.unbind("<Configure>", self._configure_binding)
            except Exception:
                pass
            self._configure_binding = None

    def close(self, terminate=True):
        self._log(f"CIERRE solicitado terminate={terminate} root_pid={getattr(self.process, 'pid', None)}")
        self.detach()
        process = self.process
        if not process:
            return
        descendants = self.process_ids() - {int(process.pid)} if terminate else set()
        self.process = None
        self._known_process_ids.clear()
        self.executable_path = None
        self.last_window_scan = []
        if not terminate:
            return

        root_alive = process.poll() is None
        if os.name == "nt":
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            targets = [int(process.pid)] if root_alive else sorted(descendants)
            root_tree_stopped = False
            for pid in targets:
                try:
                    result = subprocess.run(
                        ["taskkill", "/PID", str(pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=5.0,
                        check=False,
                        creationflags=flags,
                    )
                    if pid == int(process.pid):
                        root_tree_stopped = result.returncode == 0
                except Exception:
                    pass
            # Si taskkill no pudo cerrar el árbol desde el lanzador, intenta
            # finalizar los descendientes que se detectaron antes de cerrarlo.
            if root_alive and not root_tree_stopped:
                for pid in sorted(descendants):
                    try:
                        subprocess.run(
                            ["taskkill", "/PID", str(pid), "/T", "/F"],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            timeout=5.0,
                            check=False,
                            creationflags=flags,
                        )
                    except Exception:
                        pass
            if root_alive:
                try:
                    process.wait(timeout=2.0)
                except Exception:
                    try:
                        process.kill()
                        process.wait(timeout=2.0)
                    except Exception:
                        pass
            return

        if root_alive:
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
