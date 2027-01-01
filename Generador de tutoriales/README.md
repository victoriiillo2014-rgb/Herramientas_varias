# Generador de tutoriales VickIA

Aplicación independiente para diseñar, probar y exportar tutoriales guiados de **Cambiador**. No depende del Launcher VickIA y no modifica Cambiador.

## Estructura
- `generador_tutoriales.py`: interfaz gráfica y editor visual.
- `core.py`: modelo de proyecto, validación, importación/exportación segura y manifiesto.
- `recorder.py`: grabación de eventos y lectura opcional de controles UI Automation.
- `Configuracion/`, `Proyectos/`, `Carpeta de pruebas/`, `Copias de seguridad/`, `Diseños/` y `Modelos_Prompts/`: datos y recursos propios.

## Funciones de esta base
- Plantilla inicial: bienvenida, selección de BASE, GENERAR y COPIAR.
- Editor por pestañas: contenido, acciones/avance, apariencia, grabación y recursos.
- Grabación de clics con coordenadas de pantalla y relativas a ventana, ventana activa y, cuando Windows lo permite, Automation ID, nombre, tipo y rectángulo del control.
- Por privacidad no se almacena texto escrito. La opción de teclas solo registra teclas especiales no imprimibles.
- Posición, tamaño y tipografía del panel; previsualización esquemática de Cambiador con tarjeta arrastrable y guardado de posición.
- Flecha orientativa desde el panel hasta el control resaltado.
- Temporizadores de paso y navegación por ramas `manual`, `timeout`, `event:<id>` y `default`, con destino por ID de paso o `fin`.
- Resaltado de zona grabada y oscurecimiento opcional durante la prueba.
- Avance manual o por clic en el área de eventos grabados; ramas condicionales y tiempo límite conectados al recorrido.
- Recursos múltiples, categorías e inclusión selectiva en ZIP.
- Importación segura de ZIP, manifiesto con hashes SHA-256 y copias de seguridad automáticas.

## Límites deliberados
La grabación no garantiza que todo control tenga un identificador UI Automation utilizable. Controles personalizados, cambios de resolución, DPI, ventanas superpuestas y elementos que se regeneran pueden requerir recalibración. El panel no bloquea de forma fiable todas las acciones de Cambiador. La prueba no controla Gemini ni aplicaciones externas. No se incluye Cambiador.exe en proyectos ni paquetes.

## Ejecutar desde código
```powershell
py -m pip install -r requirements.txt
py generador_tutoriales.py
```

El workflow de la rama `generador-tutoriales` compila únicamente esta aplicación y empaqueta el EXE con su carpeta `Internal`.
