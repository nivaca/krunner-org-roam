# krunner-org-roam 1.0: descripción

## Análisis

krunner-org-roam lleva a KRunner, el lanzador de KDE Plasma 6, los encabezados de las notas de org-roam. Se escribe `rn` y unas palabras, y aparecen los encabezados y los títulos de las notas que las contienen; Enter abre la nota en Emacs, en ese encabezado. La búsqueda de org-roam dentro de Emacs encuentra las notas por su título, y un encabezado escondido en medio de una nota solo aparecía con una búsqueda de texto completo, que trae mucho más de lo que se busca.

De ahí salieron los requisitos. Había que buscar en los encabezados de todas las notas, no solo en los títulos, sin importar mayúsculas ni tildes (muchas notas están en español) y aceptando el comienzo de una palabra. Una palabra podía estar en el encabezado o más arriba, en sus padres o en el título de la nota; las etiquetas de org-roam tenían que servir de filtro. Las notas debían ser las que org-roam tiene indexadas, en una carpeta que se pudiera cambiar (`~/roamnotes`, de entrada). Abrir una nota tenía que llevar al encabezado, desplegado, en el Emacs que ya está abierto, y otra acción debía copiar un enlace de Org a él.

Fue desarrollado por Nicolas Vaughan, profesor asociado de Literatura de la Facultad de Artes y Humanidades de la Universidad de los Andes (Bogotá, Colombia), en diciembre de 2026, después de otros tres runners suyos (krunner-abbr, krunner-py-wk y krunner-py-words), cuyo diseño sigue. Es software libre, bajo la Licencia Pública General de GNU, versión 3 o posterior.

## Diseño

Son cuatro módulos de Python. `notes.py` decide qué archivos leer, lee de cada uno el título, las etiquetas, los ID y los encabezados, y hace la búsqueda; no sabe nada de D-Bus, así que se prueba solo. `krunner_org_roam.py` es el runner: implementa la interfaz `org.kde.krunner1` (Actions, Match, Run) y abre las notas. `runner_settings.py` guarda los ajustes en `~/.config/krunner-org-roam/settings.ini`, y `settings_dialog.py` es la ventana que los cambia. `install.py` escribe los tres archivos que KRunner, D-Bus y el menú necesitan.

El dato central es el encabezado: el archivo, el nivel (0 para la nota misma, por su título), el texto limpio, la línea, el título de la nota, los encabezados de arriba, las etiquetas (heredadas también) y el ID, si lo hay. Cada uno guarda además su texto y su ruta ya plegados, sin tildes ni mayúsculas, para no repetir ese trabajo en cada consulta.

La decisión principal fue leer los encabezados de los propios archivos. La base de datos de org-roam guarda un nodo por archivo y uno por cada encabezado con ID, y en estas notas ningún encabezado lo tiene: de 2.193 cosas que buscar, la base conocía solo los 747 títulos. De la base se toma lo que sí sabe, qué archivos indexó org-roam; sin ella, o si no se puede leer, se toman todos los `.org` de la carpeta, fuera de las carpetas ocultas.

La segunda decisión fue tener el índice en memoria. El runner queda corriendo, lee todo al arrancar y después vuelve a leer solo los archivos cuya fecha o tamaño cambió; revisa la lista a lo sumo cada dos segundos. Nada vigila la carpeta.

## Implementación

Está escrito en Python 3.14 o posterior, con dbus-python y PyGObject para D-Bus y Tkinter para la ventana de ajustes. Tiene 10 archivos de Python y unas 1.750 líneas, contadas las pruebas.

### La base de datos de org-roam

Se abre en modo de solo lectura (`mode=ro`), porque Emacs puede estar escribiendo en ella, con un segundo de espera. Las rutas de la tabla `files` vienen como Emacs imprime las cadenas, entre comillas dobles y con barras de escape, así que se les quitan. Solo cuentan los archivos que están dentro de la carpeta de notas.

### El análisis de un archivo Org

Del preámbulo salen `#+title` (o el nombre del archivo), `#+filetags` y el ID del cajón de propiedades. A cada encabezado se le quitan la palabra de tarea (TODO, DONE y otras habituales), la prioridad, los contadores (`[1/3]`, `[50%]`) y las etiquetas, y un enlace queda reducido a su descripción. El ID se busca en el cajón que sigue, después de una línea SCHEDULED o DEADLINE si la hay. Los niveles no se suponen consecutivos: una nota empieza en el segundo nivel.

### La búsqueda

Cada palabra debe estar en el encabezado (3 puntos si empieza una palabra, 2 si está dentro) o en su ruta (1 punto). Un encabezado igual a la consulta suma 10, y uno que empieza por ella, 5; los empates se resuelven por el texto más corto. `#etiqueta` filtra.

### Abrir en Emacs

En lugar de `emacsclient +LÍNEA`, que dejaría el encabezado plegado, el runner manda una forma de Lisp que visita el archivo, va a la línea, despliega el encabezado con las funciones de Org y trae el marco al frente; `-r` crea un marco si el servidor no tiene ninguno. Si no hay un Emacs corriendo, emacsclient falla y se abre uno nuevo. Todo eso ocurre en un hilo aparte, para no hacer esperar a KRunner.

### La ventana de ajustes

Toma los colores y la letra de Plasma de `kdeglobals` y se los da al tema `clam` de Tkinter, para que no desentone en un escritorio oscuro.

## Validación

Hay 46 pruebas en `tests/`, con unittest. Revisan el análisis de una nota (título, etiquetas, ID tras una línea de planificación, palabras de tarea, enlaces, etiquetas heredadas, una nota que empieza en el segundo nivel), la lectura de una base de org-roam hecha para la prueba y el paso a la carpeta cuando la base está dañada, el orden de los resultados, la búsqueda sin tildes y con etiquetas, que un archivo cambiado se vuelva a leer y uno intacto no, el archivo de ajustes, las respuestas y acciones del runner sin sesión de D-Bus, las órdenes que abren una nota y los archivos del instalador. Usan notas hechas para ellas. `tools/test.py` las corre a la vez, cada archivo en un proceso propio, en menos de un segundo.

Además se comprobó a mano: el runner se arrancó en el bus de la sesión y se le preguntó por D-Bus, como pregunta KRunner, sobre las 747 notas reales; la forma de Lisp que manda la leyó el Emacs en marcha, con un nombre de archivo que lleva comillas; y la ventana de ajustes se dibujó en una pantalla virtual para revisar sus colores.

## Plataforma

Funciona en Linux con KDE Plasma 6, cuyo KRunner admite runners por D-Bus; se probó en Fedora 45. Necesita Python 3.14 o posterior, python3-dbus y python3-gobject (que Fedora KDE suele traer), python3-tkinter para la ventana de ajustes y Emacs para abrir las notas, salvo que se elija otro editor. org-roam no es indispensable: sin su base de datos, el runner lee la carpeta. No necesita internet.

## Ambiente

Fue desarrollado en Fedora 45 con KDE Plasma 6, Python 3.15 y Emacs 31, con org-roam y Org 10. El código queda en la carpeta del proyecto, sin paquete todavía. Se instala para el usuario actual con `python3 install.py`, que escribe `~/.local/share/krunner/dbusplugins/org-roam.desktop`, el servicio `io.github.nivaca.OrgRoamKRunner` en `~/.local/share/dbus-1/services/` y la entrada de los ajustes en el menú, y reinicia KRunner; `python3 uninstall.py` los quita. Los ajustes viven en `~/.config/krunner-org-roam/settings.ini`. Las pruebas se corren con `python3 tools/test.py`.
