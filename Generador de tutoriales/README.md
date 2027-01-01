# Generador de tutoriales VickIA

Aplicación independiente para diseñar, probar y exportar tutoriales guiados de aplicaciones Windows. El Generador ofrece un espacio de trabajo propio donde puede alojar la ventana de la aplicación que quieras documentar. No depende del Launcher VickIA ni modifica el ejecutable de la aplicación cargada.

**Instalación portable autónoma:** el ZIP del Generador contiene el ejecutable, el intérprete de Python, Tcl/Tk y las dependencias necesarias dentro de `Internal`. En el equipo de destino no hace falta instalar Python, pip ni librerías de programación. Extrae la carpeta completa en una ubicación donde tengas permisos de escritura y ejecuta `Generador de tutoriales.exe`. La aplicación objetivo (por ejemplo, Cambiador) sí se selecciona desde tu propio equipo y no se incorpora al paquete.

## Guía de uso

Esta guía explica cómo trabajar con el Generador paso a paso. Está escrita para utilizar la aplicación, no para programarla. Las funciones que dependen de la detección de controles de Windows pueden variar según la aplicación cargada, la resolución y los permisos del sistema.

### 1. Primer inicio y organización

Al abrir el Generador encontrarás la ventana principal. Desde ella puedes crear o abrir un tutorial, importar una entrega ZIP, guardar, probar el recorrido, entrar en Ajustes y preparar un ZIP para entregar.

En **Ajustes** puedes elegir:

- **Carpeta de proyectos:** dónde guardar los proyectos editables.
- **Carpeta de pruebas:** dónde mantener fotografías y otros archivos de ejemplo.
- **Copias de seguridad:** dónde guardar las copias que crea el Generador al guardar.
- **Aplicación a cargar (.exe):** ruta del ejecutable que quieres utilizar en el espacio de trabajo y, si procede, abrir durante la prueba. Puedes cambiarla desde el botón **Elegir…** de la propia ventana principal.

Pulsa **Guardar ajustes** para conservar estas rutas. Es recomendable configurar las carpetas antes de empezar a crear tutoriales.

### Espacio de trabajo: cargar la aplicación dentro del Generador

La ventana principal está organizada como un estudio de trabajo con tres zonas:

- **Zona principal izquierda:** aquí se aloja la ventana real de la aplicación que elijas, por ejemplo Cambiador.
- **Zona derecha:** contiene la secuencia del tutorial y el editor de cada paso.
- **Franja inferior:** reúne accesos rápidos para grabar, pausar, detener, añadir pasos, abrir la vista previa y guardar.

**Primera aplicación de referencia: Cambiador.** No se requiere una versión concreta: selecciona desde tu propio equipo el `Cambiador.exe` que tengas disponible y ábrelo con **Abrir dentro**. No se incorpora Cambiador al ZIP del Generador, no se copia a su carpeta y no se modifica su código: debes tener tu ejecutable local y seleccionarlo desde **Elegir…**. Esta primera integración sirve para comprobar el alojamiento con nuestra aplicación real; el Generador seguirá siendo independiente y preparado para otras aplicaciones.

Para cargar una aplicación:

1. Pulsa **Elegir…** en la zona «Aplicación de trabajo».
2. Selecciona el archivo ejecutable `.exe` que quieras documentar.
3. Pulsa **Abrir dentro**.
4. Espera a que aparezca su ventana dentro del área principal.
5. Trabaja con esa aplicación normalmente. Puedes redimensionar las zonas arrastrando el separador entre ellas.

El botón **Cerrar** cierra la aplicación que el Generador abrió en ese espacio. La aplicación conserva su propio ejecutable y sus archivos: el Generador no copia ni modifica su programa.

**Compatibilidad:** el alojamiento prueba primero PySide6/Qt Foreign Windows (`QWindow.fromWinId()` y `setParent()`) para integrar la ventana externa en el panel Tk, y conserva el mecanismo Win32 directo como respaldo. Qt se ejecuta mediante bombeo periódico de eventos desde el bucle Tk; el paquete portable incluye PySide6 y sus componentes. El alojamiento utiliza funciones de ventanas de Windows. Localiza ventanas pertenecientes al proceso iniciado y a sus procesos secundarios; además, comprueba si existe otra instancia de exactamente el mismo ejecutable local, por si Cambiador reutiliza una ventana ya abierta y el lanzador termina enseguida. La búsqueda se mantiene hasta 30 segundos para dar tiempo a que aparezca la ventana principal. Al elegir ventana se priorizan las ventanas principales sin propietario, se penalizan títulos típicos de pantallas de carga y se usa el proceso lanzado como criterio adicional. La selección no depende del nombre ni de una versión concreta de la aplicación. Al alojarla se retiran los estilos de maximización y de ventana independiente para adaptarla al panel. Funciona mejor con aplicaciones de escritorio Win32 tradicionales. Algunos programas con permisos elevados, ventanas especiales o cuadros de diálogo propios pueden no integrarse completamente. Si no se consigue, el aviso incluirá información de las ventanas que Windows haya permitido detectar para facilitar la corrección. Los cuadros de diálogo auxiliares pueden aparecer como ventanas independientes. No se debe ejecutar el Generador y la aplicación objetivo con niveles de permisos distintos. Al pulsar **Cerrar** o salir del Generador, también se intenta finalizar el árbol de procesos de la aplicación lanzada para evitar que queden procesos secundarios abiertos.

### 2. Crear el primer tutorial

1. Pulsa **Nuevo tutorial**.
2. Escribe un nombre reconocible, por ejemplo, «Mi primer tutorial».
3. El Generador crea una plantilla inicial con cuatro pasos: bienvenida, seleccionar la foto BASE, GENERAR y COPIAR.
4. Selecciona cada paso en la lista de la izquierda para editarlo.

La lista de la izquierda es el orden del recorrido. Usa **+ Paso** para añadir uno, **Eliminar** para quitar el seleccionado y las flechas **↑ / ↓** para cambiar su posición. Al cambiar de paso, el editor guarda los campos del paso anterior en el proyecto en memoria.

### 3. Escribir el contenido de cada paso

En la pestaña **Contenido** encontrarás:

- **Nombre interno del paso:** título que identifica el paso en la lista del editor.
- **Mensaje exacto que verá el usuario:** texto que aparecerá en el panel del tutorial.
- **Qué debe hacer el usuario:** instrucción breve sobre la acción esperada.
- **Nombre visible del control (opcional):** nombre descriptivo del botón o elemento al que se refiere el paso.

Consejo: escribe mensajes cortos y concretos. Por ejemplo:

- Título: «Seleccionar la foto BASE».
- Mensaje: «Selecciona la fotografía de la persona que quieres utilizar como BASE».
- Acción: «Pulsa el selector de persona y elige una fotografía».

El mensaje explica; el campo de acción resume lo que debe hacer el usuario.

### 4. Decidir cómo avanza el tutorial

En **Acciones y avance** puedes configurar el comportamiento del paso:

- **Cómo avanza el tutorial – manual:** la persona avanza con la navegación del panel del tutorial.
- **Cómo avanza el tutorial – al detectar acción:** el Generador intenta avanzar al detectar la acción grabada que se haya asociado.
- **Condición de finalización:** puede ser manual o un clic en un control grabado.
- **Al terminar este paso, continuar con:** elige en el menú «Continuar en orden», «Finalizar tutorial» o el nombre del paso al que quieres saltar. No necesitas conocer identificadores internos.
- **Tiempo límite:** indica los segundos que deben transcurrir. Usa `0` para no establecer límite.
- **Al vencer el tiempo:** elige `avanzar` para continuar automáticamente o `esperar` para que el tutorial no avance por el temporizador.

La detección automática requiere asociar un evento grabado. Si eliges avance automático sin evento ni un tiempo límite que avance, el validador mostrará un aviso. No configures avance automático hasta haber grabado y asociado la acción que quieres detectar.

#### Desvíos y ramas visuales

En el apartado **Ramas del tutorial**, pulsa **Añadir rama…**. El asistente permite elegir mediante menús:

- **Al vencer el tiempo:** desvía el recorrido cuando se agota el tiempo configurado.
- **Al pulsar un control grabado:** desvía el recorrido cuando se detecta ese clic.
- **En cualquier otro caso:** define una ruta alternativa.

Después eliges el destino por su nombre o «Finalizar tutorial». Puedes editar o eliminar cada desvío con sus botones. Para usar un clic como condición, primero grábalo desde la pestaña **Grabación**. No tienes que escribir JSON, códigos ni identificadores.

### 5. Ajustar el aspecto y la posición del mensaje

En **Apariencia** puedes configurar:

- Posición inicial: izquierda, derecha, arriba, abajo, centro o libre.
- Posición horizontal y vertical.
- Anchura, altura y tamaño de letra.
- Resaltado rectangular o circular.
- Oscurecimiento del resto de la pantalla.
- Flecha hacia el control resaltado.

Pulsa **Vista previa y colocar mensaje…** para ver una simulación con el título, mensaje y acción del paso seleccionado. Arrastra la tarjeta hasta una posición cómoda y pulsa **Aplicar posición**. La posición se guarda en el estilo de ese paso.

Importante: esta vista previa es una simulación de colocación, no una captura en directo de la aplicación alojada. Comprueba después el resultado en la prueba guiada, porque el tamaño real de la ventana y la resolución pueden cambiar cómo queda el panel.

### 6. Grabar los clics de la aplicación cargada

La pestaña **Grabación** permite registrar las acciones que después se pueden asociar a un paso.

1. Carga la aplicación en el espacio de trabajo del Generador (o ábrela por separado) y deja visible la pantalla donde quieres grabar la acción.
2. Selecciona en el Generador el paso al que pertenece esa acción.
3. Pulsa **Iniciar grabación**.
4. Haz clic en el control de la aplicación alojada que quieres que el tutorial reconozca.
5. Vuelve al Generador y pulsa **Detener**. Si necesitas hacer una pausa, utiliza **Pausar / reanudar**.
6. Revisa la lista de eventos grabados. Selecciona el evento correcto y pulsa **Usar evento seleccionado como condición**.
7. Si no necesitas un evento, selecciónalo y pulsa **Eliminar evento**.

Cuando Windows lo permite, se guarda información adicional del control, como Automation ID, nombre, tipo y clase, además de la ventana y las coordenadas. El Generador no almacena el texto que escribes. Cuando hay una aplicación alojada, solo incorpora a la lista los clics detectados dentro de esa aplicación; los clics sobre los paneles del propio Generador se descartan. La opción de teclas especiales solo registra teclas no imprimibles; déjala desactivada si no la necesitas.

La detección no es infalible: algunos controles personalizados no exponen información de accesibilidad y los cambios de tamaño, escala, resolución o posición pueden exigir volver a grabar la acción. Haz clic únicamente en los controles que quieras incluir en el tutorial mientras la grabación esté activa.

### 7. Añadir fotografías y otros recursos

En **Recursos** puedes incorporar archivos que acompañen al tutorial:

1. Pulsa **Añadir fotografías / archivos…**.
2. Selecciona los archivos que quieras utilizar como material de ejemplo.
3. Revisa su categoría y nombre en la lista.
4. Usa **Incluir / excluir del ZIP** para decidir si cada archivo viajará dentro de la entrega.
5. Usa **Quitar del proyecto** para retirar un recurso de la lista.
6. Haz doble clic en un recurso para abrirlo.

**Abrir carpeta de pruebas** permite acceder directamente a la carpeta configurada para los archivos de ejemplo. Organiza ahí tus fotografías por categorías si te resulta útil. Comprueba la columna **En ZIP** antes de exportar: solo los recursos marcados para inclusión se incorporarán al paquete.

### 8. Probar el tutorial como usuario

1. Guarda primero el proyecto.
2. Configura la aplicación a cargar en Ajustes si quieres que el Generador la abra automáticamente.
3. Pulsa **Probar como usuario**.
4. Si aparece un aviso de validación, léelo. Corrige los errores; los avisos pueden permitir continuar si confirmas.
5. Sigue el tutorial como si no supieras utilizar la aplicación documentada.
6. Comprueba que los mensajes se entienden, que no tapan controles y que los pasos avanzan cuando corresponde.

La prueba abre el panel guiado y puede intentar detectar los clics configurados. No bloquea de forma fiable todas las acciones incorrectas ni automatiza Gemini u otras aplicaciones externas. No des por válida una detección solo porque funcione en una prueba: comprueba también los controles y ventanas que se usarán en la situación real.

### 9. Guardar, exportar e importar

Hay dos archivos con objetivos distintos:

- **Guardar:** crea o actualiza el proyecto editable en formato JSON. Es el archivo que debes conservar para seguir modificando el tutorial.
- **Preparar entrega ZIP:** genera un paquete con el tutorial, su manifiesto y los recursos que hayas marcado para incluir. El proyecto editable original no se modifica.
- **Importar ZIP…:** incorpora una entrega ZIP al espacio de proyectos para poder abrirla y continuar trabajando con ella.

Recomendación: conserva siempre el JSON editable y crea un ZIP cuando quieras compartir, archivar o trasladar una versión del tutorial. Después de exportar, puedes importar ese ZIP en otra instalación del Generador para recuperar el proyecto y sus recursos incluidos.

El paquete del tutorial no incluye el ejecutable de la aplicación documentada. Su ruta es un ajuste local de tu instalación, no un archivo que se distribuya dentro de la entrega.

### 10. Un flujo de trabajo recomendado

Para crear un tutorial desde cero, sigue este orden:

1. Configura las carpetas en Ajustes.
2. Crea un tutorial nuevo y ponle nombre.
3. Ordena los pasos y redacta sus mensajes.
4. Ajusta la apariencia y coloca cada tarjeta con la vista previa.
5. Carga la aplicación y graba las acciones necesarias, paso por paso.
6. Asocia cada evento al paso correspondiente y configura el avance.
7. Añade los recursos de ejemplo y decide cuáles irán en el ZIP.
8. Guarda el proyecto editable.
9. Ejecuta **Probar como usuario** y corrige lo que no resulte claro.
10. Vuelve a guardar y prepara la entrega ZIP.

**Consejo final:** empieza con un tutorial lineal y avance manual. Cuando el recorrido y los mensajes estén claros, añade grabaciones, tiempos límite y ramas solo donde aporten una mejora real.

---

## Estructura de la aplicación

- `generador_tutoriales.py`: interfaz gráfica y editor visual.
- `core.py`: modelo de proyecto, validación, importación/exportación segura y manifiesto.
- `recorder.py`: grabación de eventos y lectura opcional de controles UI Automation.
- `window_host.py`: lanzamiento y alojamiento de ventanas de aplicaciones Windows dentro del área principal.
- `Configuracion/`, `Proyectos/`, `Carpeta de pruebas/`, `Copias de seguridad/`, `Diseños/` y `Modelos_Prompts/`: datos y recursos propios.

## Funciones de esta base

- Plantilla inicial: bienvenida, selección de BASE, GENERAR y COPIAR.
- Editor por pestañas: contenido, acciones/avance, apariencia, grabación y recursos.
- Espacio de trabajo con aplicación Windows alojada a la izquierda, editor a la derecha y herramientas rápidas abajo; paneles redimensionables.
- Grabación de clics con coordenadas de pantalla y relativas a ventana, ventana bajo el puntero y, cuando Windows lo permite, Automation ID, nombre, tipo y rectángulo del control.
- Por privacidad no se almacena texto escrito. La opción de teclas solo registra teclas especiales no imprimibles.
- Previsualización esquemática con el texto, acción y tipografía reales del paso; la posición se arrastra y se guarda en el proyecto. No es una captura en vivo de la aplicación alojada.
- Tiempo límite configurable por paso y ramas condicionales.
- Resaltado de zona grabada y oscurecimiento opcional durante la prueba.
- Avance manual o por clic en controles grabados; validación de combinaciones de avance y avisos cuando una configuración automática carece de disparador.
- Recursos múltiples, categorías e inclusión selectiva en ZIP.
- Importación segura de ZIP, manifiesto con hashes SHA-256 y copias de seguridad automáticas.

## Límites conocidos

El alojamiento integrado depende de la compatibilidad Win32 de la aplicación: algunas ventanas auxiliares pueden seguir apareciendo fuera del área principal y ciertos programas no permiten reparentado fiable. La vía Qt utiliza ventanas nativas opacas: no se pueden superponer tarjetas del Generador por encima del contenido alojado y el retorno del foco al editor puede depender de la aplicación externa. Si Qt no puede representar o acoplar la ventana, se prueba el mecanismo Win32 clásico. La grabación no garantiza que todo control tenga un identificador UI Automation utilizable. Controles personalizados, cambios de resolución, DPI, ventanas superpuestas y elementos que se regeneran pueden requerir recalibración. El panel no bloquea de forma fiable todas las acciones de la aplicación. La prueba no automatiza programas externos que esta pueda abrir. El ejecutable de la aplicación objetivo no se incluye en proyectos ni paquetes.

## Ejecutar desde código

```powershell
py -m pip install -r requirements.txt
py generador_tutoriales.py
```

El workflow de la rama `generador-tutoriales` compila únicamente esta aplicación y empaqueta el EXE con su carpeta `Internal`. Antes de publicar el ZIP ejecuta también `Generador de tutoriales.exe --self-check`, que comprueba desde el propio paquete Tcl/Tk, las dependencias de entrada y automatización de Windows y los permisos de escritura de la carpeta portable. Si esta comprobación falla, el artefacto no se publica.
