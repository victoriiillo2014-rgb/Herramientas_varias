# Herramientas varias

Suite portable de utilidades independientes para Windows.

## Estructura de distribución
- `Herramientas varias.exe` + `Internal/`: lanzador principal.
- `Traslador/Traslador.exe` + `Traslador/Internal/`.
- `Recortadora IG/Recortadora.exe` + `Recortadora IG/Internal/`.
- `Reparación Repositorio de Fotos/`: se integrará con su ejecutable original y su carpeta Internal cuando se recupere el paquete que se generó anteriormente.

## Recortadora
Tratamiento local de imágenes. Pillow gestiona JPEG, PNG, WEBP, TIFF, BMP, GIF y otros formatos habituales; los complementos pillow-heif y pillow-avif-plugin añaden lectura HEIC/HEIF y AVIF. Las bibliotecas, extensiones nativas y codecs se empaquetan en `Internal`. No requiere instalación de Python.

La aplicación permite recortar con proporciones habituales de Instagram o convertir sin recortar; controla calidad JPEG/WEBP y compresión sin pérdida PNG, además de TIFF. Nunca sobrescribe el original.

## Privacidad
Las fotografías se procesan en el equipo y no se envían a servidores. GitHub Actions se utiliza únicamente para construir el ZIP portable.
