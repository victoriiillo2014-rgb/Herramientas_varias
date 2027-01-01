# Prueba experimental: Pywinauto Recorder

Esta carpeta contiene una prueba independiente para evaluar **pywinauto-recorder** con las aplicaciones de escritorio Python del proyecto.

## Por qué va aislada

El Generador actual utiliza `pywinauto` en su línea 0.6.x. La versión actual de `pywinauto-recorder` declara que necesita `pywinauto 1.0 o posterior`. Instalarlo en el entorno principal podría cambiar dependencias que ya utiliza el Generador.

Por eso esta prueba crea su propio entorno virtual. No modifica `requirements.txt`, no cambia el EXE principal y no toca Cambiador, Compositor ni Catalogador.

## Preparación

1. Tener Python 3.12 de 64 bits instalado.
2. Ejecutar `instalar_prueba_uia.bat`.
3. Esperar a que cree `.uia-recorder-venv` e instale la herramienta.
4. Ejecutar `iniciar_prueba_uia.bat`.

La primera instalación necesita conexión a Internet. Las grabaciones posteriores se realizan localmente.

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
