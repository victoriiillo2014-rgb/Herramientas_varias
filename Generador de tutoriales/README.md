# Generador de tutoriales

Aplicación independiente para diseñar, probar y exportar tutoriales guiados de Cambiador.

## Primera versión

- Crear, abrir y guardar proyectos de tutorial.
- Editar pasos, mensajes, acciones, controles objetivo, posición del mensaje y forma de avance.
- Grabar clics del usuario en la aplicación objetivo, guardando coordenadas, ventana activa y momento relativo.
- Abrir Cambiador desde una ruta elegida y probar el recorrido con un panel de guía independiente.
- Mantener una carpeta de pruebas con fotografías y recursos clasificados.
- Exportar un ZIP autocontenido con manifiesto, proyecto JSON, pasos, eventos grabados y recursos seleccionados.

La grabación registra eventos observables (clics y teclas) y metadatos de ventana. Las coordenadas son referencias auxiliares, no identificadores universales. Los controles personalizados, cambios de resolución y ventanas emergentes pueden requerir validación manual. La prueba guiada de esta primera versión avanza manualmente; la detección fiable de cada acción y el resaltado anclado a controles UI Automation se desarrollarán sobre esta base, sin fingir que están disponibles todavía.

## Ejecución desde código

Desde esta carpeta:

```powershell
py -m pip install -r requirements.txt
py generador_tutoriales.py
```

## Paquete portable

GitHub Actions compila únicamente esta aplicación en la rama `generador-tutoriales`. El paquete contiene el ejecutable y `Internal`; no incluye Cambiador ni ninguna otra aplicación.
