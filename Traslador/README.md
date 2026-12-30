# Traslador

Utilidad independiente para crear y restaurar copias ZIP de armarios de Catalogador.

## Compilación

En Windows con Python instalado:

```powershell
py -m pip install pyinstaller
py -m PyInstaller --noconfirm --clean --onefile --windowed --name Traslador traslador.py
```

El ejecutable resultante estará en `dist/Traslador.exe`. No requiere Python en el equipo donde se ejecute.

La restauración fusiona archivos en el armario seleccionado y combina los registros. No sustituye `.catalogador_config.json` del Catalogador de destino.
