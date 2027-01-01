from __future__ import annotations

import os
import time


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
            window = foreground_snapshot()
            rect = window.get("rect")
            relative = None
            if rect:
                left, top, right, bottom = rect
                if right > left and bottom > top:
                    relative = {"x": round((x-left)/(right-left), 5), "y": round((y-top)/(bottom-top), 5)}
            event = {
                "id": f"evento-{int((time.monotonic()-self.started)*1000):09d}",
                "type": "click", "x": x, "y": y, "button": str(button),
                "t": round(time.monotonic()-self.started, 3),
                "window": window, "relative_to_window": relative,
                "element": inspect_element_at(x, y)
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
