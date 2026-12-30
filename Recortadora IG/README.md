# Recortadora Convertible

Aplicación portable de recorte y conversión de imágenes para Windows.

## Distribución

El ZIP `Recortadora-Convertible-Windows.zip` incluye únicamente:
- `Recortadora Convertible.exe`
- `Internal/`: intérprete y bibliotecas de Python, extensiones nativas, decodificadores y codificadores incluidos en el paquete.

No requiere que el usuario instale Python ni bibliotecas externas. Este paquete no incluye ni modifica las otras aplicaciones del repositorio.

## Bibliotecas

- **Pillow**: JPEG, PNG, WEBP, TIFF, BMP, GIF y operaciones de imagen.
- **pillow-heif**: lectura HEIC/HEIF.
- **pillow-avif-plugin**: lectura AVIF.

Las dependencias se instalan durante la compilación y se copian a `Internal`; no se descargan al abrir el programa.

## Uso

Recorta con proporciones habituales o convierte sin recortar. Permite controlar calidad JPEG/WEBP y compresión sin pérdida PNG, además de compresión TIFF. Muestra dimensiones, formato y peso original, y estima el peso de salida.

Incluye selección de encuadre con ratón, zoom, desplazamiento y cuadrícula de tercios. Los archivos se procesan localmente. El original nunca se sobrescribe.
