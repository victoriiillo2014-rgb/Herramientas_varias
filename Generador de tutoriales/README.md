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
- Tiempo límite configurable por paso: al vencer puede avanzar automáticamente o quedarse esperando; las ramas pueden responder a `timeout`, `event:<id>` y `default`, con destino por ID o `fin`.
- Previsualización esquemática con el texto, acción y tipografía reales del paso; la posición se arrastra y se guarda en el proyecto. No es una captura en vivo de Cambiador.
- Resaltado de zona grabada y oscurecimiento opcional durante la prueba.
- Avance manual o por clic en controles grabados; validación de combinaciones de avance y avisos cuando una configuración automática carece de disparador.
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
