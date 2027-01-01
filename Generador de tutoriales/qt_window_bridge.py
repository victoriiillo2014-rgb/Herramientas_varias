"""Puente PySide6 para alojar una ventana Windows ajena dentro de un HWND Tk."""
from __future__ import annotations


class QtForeignWindowBridge:
    """Usa QWindow.fromWinId()/setParent() sin sustituir la interfaz Tk del Generador.

    Qt no ejecuta su bucle principal: sus eventos se procesan periódicamente
    desde el bucle Tk mediante pump_events().
    """

    def __init__(self, host_hwnd: int):
        from PySide6.QtGui import QWindow
        from PySide6.QtWidgets import QApplication

        self.app = QApplication.instance()
        if self.app is None:
            self.app = QApplication([])
        self.app.setQuitOnLastWindowClosed(False)

        self.host = QWindow.fromWinId(int(host_hwnd))
        if self.host is None:
            raise RuntimeError("Qt no puede representar el panel anfitrión de Windows.")
        self.foreign = None
        self.attached = False

    def attach(self, foreign_hwnd: int) -> None:
        from PySide6.QtGui import QWindow

        self.foreign = QWindow.fromWinId(int(foreign_hwnd))
        if self.foreign is None:
            raise RuntimeError("Qt no puede representar la ventana externa.")
        self.foreign.setParent(self.host)
        self.app.processEvents()
        self.attached = True

    def pump_events(self) -> None:
        self.app.processEvents()

    def release(self) -> None:
        # El HWND pertenece al proceso externo. No se destruye desde Qt.
        self.attached = False
        self.foreign = None
        self.host = None
