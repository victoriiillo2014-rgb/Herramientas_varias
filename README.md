# Herramientas varias

Este repositorio reúne utilidades independientes. La distribución que se genera desde este flujo es **exclusivamente Recortadora Convertible**.

## Recortadora Convertible

Aplicación portable para recortar y convertir imágenes en Windows. El ZIP contiene únicamente su ejecutable y la carpeta `Internal` con las dependencias necesarias. No incluye ni modifica Traslador ni Reparación Repositorio de Fotos.

La aplicación permite:
- Recortar con proporciones Original, 1:1, 4:5, 1,91:1, 9:16 y 3:4.
- Seleccionar el encuadre con el ratón, ampliar, desplazarse y mostrar una cuadrícula de tercios.
- Convertir sin recortar.
- Guardar en JPEG, PNG, WEBP o TIFF, ajustando la calidad o compresión correspondiente.
- Consultar dimensiones, formato y peso original, y estimar el peso de salida.

Las fotografías se procesan localmente y el original nunca se sobrescribe. GitHub Actions se utiliza únicamente para construir el ZIP portable de Recortadora Convertible.
