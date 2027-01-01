from __future__ import annotations

import os
import time
import uuid


def foreground_snapshot():
    result = {"title": "", "hwnd": None, "process_id": None, "rect": None}
    if os.name != "nt":
        return result
    try:
        import win32gui
        import win32process
        hwnd = win32gui.GetForegroundWindow()
        result["hwnd"] = int(hwnd)
        result["title"] = win32gui.GetWindowText(hwnd)
        result["rect"] = list(win32gui.GetWindowRect(hwnd))
        result["process_id"] = int(win32process.GetWindowThreadProcessId(hwnd)[1])
    except Exception:
        pass
    return result


def window_snapshot_at(x, y, element=None):
    """Identifica la ventana/proceso que está realmente bajo el puntero, incluso si está alojado."""
    if os.name != "nt":
        return foreground_snapshot()
    try:
        import win32gui
        import win32process
        hwnd = win32gui.WindowFromPoint((int(x), int(y)))
        if not hwnd:
            return foreground_snapshot()
        pid = int(win32process.GetWindowThreadProcessId(hwnd)[1])
        root = hwnd
        parent = win32gui.GetParent(root)
        while parent:
            parent_pid = int(win32process.GetWindowThreadProcessId(parent)[1])
            if parent_pid != pid:
                break
            root = parent
            parent = win32gui.GetParent(root)
        rect = win32gui.GetWindowRect(root)
        return {
            "title": win32gui.GetWindowText(root),
            "hwnd": int(root),
            "process_id": pid,
            "rect": list(rect),
        }
    except Exception:
        # UI Automation también conoce el PID del elemento cuando el HWND no se expone.
        if element and element.get("process_id"):
            result = foreground_snapshot()
            result["process_id"] = int(element["process_id"])
            result["rect"] = element.get("rect") or result.get("rect")
            return result
        return foreground_snapshot()


def inspect_element_at(x, y):
    """Mejor esfuerzo: propiedades UI Automation del control bajo el cursor."""
    if os.name != "nt":
        return {}
    try:
        from pywinauto import Desktop
        element = Desktop(backend="uia").from_point(int(x), int(y))
        info = element.element_info
        rect = info.rectangle
        return {
            "name": getattr(info, "name", "") or "",
            "automation_id": getattr(info, "automation_id", "") or "",
            "control_type": getattr(info, "control_type", "") or "",
            "class_name": getattr(info, "class_name", "") or "",
            "process_id": getattr(info, "process_id", None),
            "rect": [int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)]
        }
    except Exception:
        return {}


def event_matches_click(candidate, x, y, current_window=None, current_element=None, tolerance=8):
    """Comprueba un clic con identidad de proceso y selectores UIA; usa geometría como fallback."""
    current_window = current_window or {}
    recorded_window = candidate.get("window") or {}
    expected_pid = recorded_window.get("process_id") or (candidate.get("element") or {}).get("process_id")
    actual_pid = current_window.get("process_id")
    if expected_pid and actual_pid and int(expected_pid) != int(actual_pid):
        return False

    expected = candidate.get("element") or {}
    actual = current_element or {}
    selectors = ("automation_id", "name", "control_type", "class_name")
    expected_selectors = {key: str(expected.get(key) or "").strip() for key in selectors}
    expected_selectors = {key: value for key, value in expected_selectors.items() if value}
    actual_selectors = {key: str(actual.get(key) or "").strip() for key in selectors}

    # Automation ID es el identificador más estable. Si existe, debe coincidir.
    if expected_selectors.get("automation_id") and actual_selectors.get("automation_id"):
        return actual_selectors["automation_id"] == expected_selectors["automation_id"]
    # Si no hay Automation ID, compara nombre/tipo/clase cuando el control real
    # expone esos datos; una discrepancia explícita no debe aprobarse por cercanía.
    secondary = [key for key in ("name", "control_type", "class_name") if expected_selectors.get(key)]
    comparable = [key for key in secondary if actual_selectors.get(key)]
    if comparable:
        return all(actual_selectors[key] == expected_selectors[key] for key in comparable) and len(comparable) == len(secondary)

    # Fallback geométrico: rectángulo UIA grabado o punto relativo a la ventana.
    rect = expected.get("rect")
    if rect and len(rect) == 4:
        left, top, right, bottom = map(int, rect)
        return left-tolerance <= int(x) <= right+tolerance and top-tolerance <= int(y) <= bottom+tolerance
    relative = candidate.get("relative_to_window")
    window_rect = recorded_window.get("rect")
    current_rect = current_window.get("rect")
    if relative and window_rect and current_rect and len(current_rect) == 4:
        left, top, right, bottom = map(int, current_rect)
        px = left + float(relative.get("x", 0)) * (right-left)
        py = top + float(relative.get("y", 0)) * (bottom-top)
        return abs(int(x)-px) <= max(18, tolerance) and abs(int(y)-py) <= max(18, tolerance)
    if candidate.get("x") is not None and candidate.get("y") is not None:
        return abs(int(x)-int(candidate["x"])) <= 18+tolerance and abs(int(y)-int(candidate["y"])) <= 18+tolerance
    return False


class InputRecorder:
    """Graba clics y, opcionalmente, nombres de teclas especiales; nunca texto tecleado."""
    def __init__(self, callback, record_keys=False):
        self.callback = callback
        self.record_keys = record_keys
        self.mouse_listener = None
        self.keyboard_listener = None
        self.started = None
        self.active = False
        self.paused = False

    def start(self):
        try:
            from pynput import mouse, keyboard
        except Exception as exc:
            raise RuntimeError(f"No se pudo iniciar la grabación: {exc}") from exc
        self.started = time.monotonic()
        self.active = True
        self.paused = False

        def on_click(x, y, button, pressed):
            if not self.active or self.paused or not pressed:
                return
            x, y = int(x), int(y)
            element = inspect_element_at(x, y)
            window = window_snapshot_at(x, y, element)
            rect = window.get("rect")
            relative = None
            if rect:
                left, top, right, bottom = rect
                if right > left and bottom > top:
                    relative = {"x": round((x-left)/(right-left), 5), "y": round((y-top)/(bottom-top), 5)}
            event = {
                "id": f"evento-{uuid.uuid4().hex[:12]}",
                "type": "click", "x": x, "y": y, "button": str(button),
                "t": round(time.monotonic()-self.started, 3),
                "window": window, "relative_to_window": relative,
                "element": element
            }
            self.callback(event)

        def on_press(key):
            if not self.active or self.paused or not self.record_keys:
                return
            # Solo teclas no imprimibles: jamás se almacenan letras, números ni texto.
            try:
                char = key.char
            except AttributeError:
                char = None
            if char:
                return
            self.callback({
                "id": f"evento-{int((time.monotonic()-self.started)*1000):09d}",
                "type": "key", "key": str(key),
                "t": round(time.monotonic()-self.started, 3),
                "window": foreground_snapshot()
            })

        self.mouse_listener = mouse.Listener(on_click=on_click)
        self.mouse_listener.start()
        if self.record_keys:
            self.keyboard_listener = keyboard.Listener(on_press=on_press)
            self.keyboard_listener.start()

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def stop(self):
        self.active = False
        for listener in (self.mouse_listener, self.keyboard_listener):
            if listener:
                try:
                    listener.stop()
                except Exception:
                    pass
        self.mouse_listener = self.keyboard_listener = None
