# Prueba experimental: Pywinauto Recorder

Esta carpeta contiene una prueba independiente para evaluar **pywinauto-recorder** con las aplicaciones de escritorio Python del proyecto.

## Por qué va aislada

El Generador actual utiliza `pywinauto` en su línea 0.6.x. La versión actual de `pywinauto-recorder` declara que necesita `pywinauto 1.0 o posterior`. Instalarlo en el entorno principal podría cambiar dependencias que ya utiliza el Generador.

Por eso esta prueba crea su propio entorno virtual. No modifica `requirements.txt`, no cambia el EXE principal y no toca Cambiador, Compositor ni Catalogador.

## Preparación (sin instalar Python)

El paquete portable se publica como artefacto de GitHub Actions con el nombre `Prueba-UIA-portable-Windows-x64`.

1. Descarga `Prueba_UIA-portable-win64.zip` desde la sección **Artifacts** de la ejecución de compilación.
2. Descomprime el ZIP completo en una carpeta.
3. Abre la carpeta `Prueba_UIA`.
4. Haz doble clic en **`Prueba_UIA.exe`**.

No necesitas Python, conexión a Internet ni instalar dependencias en tu ordenador. Mantén la carpeta `_internal` junto al EXE; no muevas el ejecutable fuera de ella. El BAT `ABRIR_PRUEBA_UIA.bat` queda como alternativa para pruebas desde código fuente, pero no lo necesitas para usar el paquete portable.

## Prueba recomendada

1. Abrir Cambiador normalmente.
2. Abrir la ventana **Prueba UIA**.
3. Pulsar **Iniciar grabación**.
4. Hacer un recorrido corto por Cambiador: abrir una pestaña, seleccionar una opción y pulsar un botón.
5. Volver a **Prueba UIA** y pulsar **Detener y guardar**.
6. Elegir dónde guardar el script generado.

El resultado es un archivo Python que contiene selectores/rutas de controles y acciones grabadas. No es todavía un tutorial visual ni se importa automáticamente al proyecto: esta fase sirve para comprobar la calidad real de los identificadores que detecta en nuestras ventanas.

## Limitaciones conocidas

- La herramienta está diseñada para grabar y reproducir acciones, no para incrustar otra aplicación dentro de su ventana.
- Algunos controles personalizados pueden no exponer información UI Automation suficiente.
- El resultado debe revisarse antes de reutilizarlo. No ejecutes scripts grabados que no hayas inspeccionado.
- No se registran campos de texto deliberadamente desde esta pequeña interfaz de prueba; aun así, revisa siempre el script antes de compartirlo.

## Licencia y procedencia

Pywinauto Recorder: https://github.com/beuaaa/pywinauto_recorder  
Licencia del proyecto externo: MIT. Se instala desde PyPI en un entorno separado; no se copia su código fuente dentro del Generador.

La validación automática de esta rama también prepara un entorno virtual temporal en Windows, instala la versión fijada de Pywinauto Recorder y comprueba que su API se puede importar. Esa validación no prueba todavía la interacción real con las ventanas de Cambiador; esa parte requiere la prueba manual.
