# Recortadora

Aplicación portable de recorte y conversión de imágenes para Windows.

## Distribución
La compilación usa PyInstaller en modo `onedir` y genera:

- `Recortadora.exe`
- `Internal/`: intérprete y bibliotecas de Python, extensiones nativas, decodificadores y codificadores incluidos en el paquete.

No requiere que el usuario instale Python ni bibliotecas externas.

## Bibliotecas
- **Pillow**: JPEG, PNG, WEBP, TIFF, BMP, GIF y operaciones de imagen.
- **pillow-heif**: lectura HEIC/HEIF.
- **pillow-avif-plugin**: lectura AVIF.

Las dependencias se instalan durante la compilación y se copian a `Internal`; no se descargan al abrir el programa.

## Uso
Recorta con proporciones habituales de Instagram o convierte sin recortar. Permite controlar calidad JPEG/WEBP y compresión sin pérdida PNG, además de compresión TIFF. Muestra dimensiones, formato y peso original, y estima el peso de salida.

Los archivos se procesan localmente. El original nunca se sobrescribe.
