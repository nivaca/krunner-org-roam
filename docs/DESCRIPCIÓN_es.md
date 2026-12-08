# krunner-org-roam 1.1.1: descripción

## Análisis

krunner-org-roam lleva a KRunner, el lanzador de KDE Plasma 6, los encabezados de las notas de org-roam. Se escribe `org` y unas palabras, y aparecen los encabezados y los títulos de las notas que las contienen; Enter abre la nota en Emacs, en ese encabezado. La búsqueda de org-roam dentro de Emacs encuentra las notas por su título, y un encabezado escondido en medio de una nota solo aparecía con una búsqueda de texto completo, que trae mucho más de lo que se busca.

De ahí salieron los requisitos. Había que buscar en los encabezados de todas las notas, no solo en los títulos, sin importar mayúsculas, tildes ni apóstrofos (muchas notas están en español) y aceptando el comienzo de una palabra. Una palabra podía estar en el encabezado o más arriba, en sus padres o en el título de la nota; las etiquetas de org-roam tenían que servir de filtro, y los alias (`ROAM_ALIASES`) y las exclusiones (`ROAM_EXCLUDE`) debían valer como en org-roam. Las notas debían ser las que org-roam tiene indexadas, en una carpeta que se pudiera cambiar (`~/roamnotes`, de entrada). Abrir una nota tenía que llevar al encabezado, desplegado, en el Emacs que ya está abierto; otra acción debía copiar un enlace de Org a él, y lo escrito, si no nombra ninguna nota, debía poder volverse una nota nueva.

Más tarde se sumaron dos cosas. Las notas abiertas a menudo debían ir primero, y el prefijo solo debía mostrar las últimas. Y los ajustes necesitaban una aplicación que dijera si estaban bien, con una búsqueda de prueba, en lugar de descubrirlo en KRunner al no encontrar nada.

Fue desarrollado por Nicolas Vaughan, profesor asociado de Literatura de la Facultad de Artes y Humanidades de la Universidad de los Andes (Bogotá, Colombia), en diciembre de 2026, después de otros tres runners suyos (krunner-abbr, krunner-py-wk y krunner-py-words), cuyo diseño y cuya manera de publicar sigue. Es software libre, bajo la Licencia Pública General de GNU, versión 3 o posterior. El software libre que usa, con sus autores y licencias, está en [TERCEROS_es.md](TERCEROS_es.md).

## Diseño

Son seis módulos de Python. `notes.py` decide qué archivos leer, lee de cada uno el título, las etiquetas, los ID, los alias y los encabezados, y hace la búsqueda. `opener.py` abre una nota en Emacs (u otro editor) y crea las nuevas con `org-roam-node-find`, en un marco nuevo. `history.py` lleva la cuenta de las notas abiertas. Ninguno de los tres sabe nada de D-Bus, así que se prueban solos y los usa también la aplicación de ajustes. `krunner_org_roam.py` es el runner: implementa la interfaz `org.kde.krunner1` (Actions, Match, Run). `runner_settings.py` guarda los ajustes en `~/.config/krunner-org-roam/settings.ini`, y `settings_dialog.py` es la aplicación que los cambia. `install.py` escribe los tres archivos que KRunner, D-Bus y el menú necesitan.

El dato central es el encabezado: el archivo, el nivel (0 para la nota misma, por su título), el texto limpio, la línea, el título de la nota, los encabezados de arriba, las etiquetas (heredadas también), el ID y los alias. Cada uno guarda además su texto, su ruta y sus alias ya plegados, sin tildes, mayúsculas ni apóstrofos, para no repetir ese trabajo en cada consulta. En el historial se lo nombra por su archivo y su texto, no por su línea, que cambia al editar.

La decisión principal fue leer los encabezados de los propios archivos. La base de datos de org-roam guarda un nodo por archivo y uno por cada encabezado con ID, y en estas notas ningún encabezado lo tiene: de 2.193 cosas que buscar, la base conocía solo los 747 títulos. De la base se toma lo que sí sabe, qué archivos indexó org-roam; sin ella, o si no se puede leer, se toman todos los `.org` de la carpeta, fuera de las carpetas ocultas.

La segunda decisión fue tener el índice en memoria. El runner queda corriendo, lee todo al arrancar y después vuelve a leer solo los archivos cuya fecha o tamaño cambió; revisa la lista a lo sumo cada dos segundos. Nada vigila la carpeta.

## Implementación

Está escrito en Python 3.14 o posterior, con dbus-python y PyGObject para D-Bus y Tkinter para la aplicación de ajustes. El programa tiene unas 1.670 líneas de Python; con las pruebas y las herramientas de publicación, unas 4.660.

### La base de datos de org-roam

Se abre en modo de solo lectura (`mode=ro`), porque Emacs puede estar escribiendo en ella. Las rutas de la tabla `files` vienen como Emacs imprime las cadenas, entre comillas y con barras de escape, así que se les quitan. Solo cuentan los archivos de la carpeta de notas.

### El análisis de un archivo Org

Del preámbulo salen `#+title` (o el nombre del archivo), `#+filetags` y las propiedades del cajón. A cada encabezado se le quitan la palabra de tarea, la prioridad, los contadores y las etiquetas, y un enlace queda reducido a su descripción. El cajón se busca después de una línea SCHEDULED o DEADLINE, si la hay. Los alias se leen como org-roam, con comillas para los de varias palabras. Un encabezado excluido no aparece, pero sigue siendo padre de los de abajo.

### La búsqueda

Cada palabra debe estar en el encabezado o en un alias (3 puntos si empieza una palabra, 2 si está dentro) o en su ruta (1 punto). Uno igual a la consulta, sin la puntuación, suma 10, y uno que empieza por ella, 5. Los empates se resuelven por el uso, luego por el texto más corto.

### Abrir y crear en Emacs

En lugar de `emacsclient +LÍNEA`, que dejaría el encabezado plegado, el runner manda una forma de Lisp que visita el archivo, va a la línea, despliega el encabezado y trae el marco al frente. Si no hay un Emacs corriendo, se abre uno nuevo. La nota nueva abre un marco nuevo de Emacs (`emacsclient -c`) con `org-roam-node-find`, con el título ya escrito si lo hay; se pide al final de una búsqueda o con `org !new` (la palabra es un ajuste). Antes se llamaba a `org-roam-capture-` desde un temporizador, y la pregunta por el título hecha desde allí bloqueaba el marco en Emacs 31 («Frame is locked»): en un marco propio la pregunta es de ese marco, y C-g funciona como en cualquier otra parte. Para saber si hay un servidor de Emacs, el runner prueba su socket en lugar de preguntarle a Emacs: un Emacs ocupado con una pregunta no responde, pero su socket acepta la conexión; solo sin socket arranca un Emacs propio (antes, cerrar el marco sin hacer la nota volvía a abrirlo). Mientras se escribe la palabra (`!`, `!n`, `!ne`, sin nada después) ya se ofrece la nota nueva, para que la búsqueda de archivos de KRunner no ocupe la primera fila; solo si la palabra empieza con un signo, pues una palabra como `new` se quedaría con toda búsqueda que empiece por «n».

### La aplicación de ajustes

Rehace el índice un cuarto de segundo después de que se deja de escribir, con los ajustes aún sin guardar. Toma los colores y la letra de Plasma de `kdeglobals`.

## Validación

Hay 101 pruebas en `tests/`, con unittest. Revisan el análisis de una nota (título, etiquetas, ID tras una línea de planificación, palabras de tarea, enlaces, etiquetas heredadas, alias, exclusiones, una nota que empieza en el segundo nivel), la lectura de una base de org-roam hecha para la prueba y el paso a la carpeta cuando la base está dañada, el orden de los resultados, la búsqueda sin tildes ni apóstrofos y con etiquetas, la relectura de los archivos cambiados, el historial, el archivo de ajustes, las respuestas y acciones del runner sin sesión de D-Bus, las órdenes que abren o crean una nota, el instalador, que la versión sea la del spec, y las herramientas de publicación (las firmas, con una clave desechable, lo que queda en `dist/` y el depósito de Zenodo). Usan notas hechas para ellas. `tools/test.py` las corre a la vez, cada archivo en un proceso propio, en unos seis segundos; el `%check` del RPM corre las del programa de la misma manera.

Además se comprobó a mano: el runner se arrancó en el bus de la sesión y se le preguntó por D-Bus, como pregunta KRunner, sobre las 747 notas reales; la forma de Lisp que manda la leyó el Emacs en marcha, con un nombre de archivo que lleva comillas; la aplicación de ajustes se dibujó en una pantalla virtual, con una búsqueda de prueba; y el RPM se compiló una vez, sin firmar, para ver pasar su `%check`.

## Plataforma

Funciona en Linux con KDE Plasma 6, cuyo KRunner admite runners por D-Bus; se probó en Fedora 45. Necesita Python 3.14 o posterior, python3-dbus y python3-gobject (que Fedora KDE suele traer), python3-tkinter para la aplicación de ajustes y Emacs para abrir las notas, salvo que se elija otro editor; las notas nuevas se hacen siempre en Emacs, con org-roam. org-roam no es indispensable para buscar: sin su base de datos, el runner lee la carpeta. No necesita internet.

## Ambiente

Fue desarrollado en Fedora 45 con KDE Plasma 6, Python 3.15 y Emacs 31, con org-roam y Org 10. El código está en GitHub (https://github.com/nivaca/krunner-org-roam), donde se publican las versiones: el RPM firmado, un ZIP del código, las firmas, `SHA256SUMS` y la clave pública. El RPM se compila antes en Copr (nivaca/krunner-org-roam), y el código de cada versión se deposita en Zenodo. Se instala con `sudo dnf copr enable nivaca/krunner-org-roam` y `sudo dnf install krunner-org-roam`, o, desde el código, con `python3 install.py`, que escribe el complemento de KRunner, el servicio `io.github.nivaca.OrgRoamKRunner` de D-Bus y la entrada del menú, y reinicia KRunner; `python3 uninstall.py` los quita. Los ajustes viven en `~/.config/krunner-org-roam/settings.ini` y el historial en `~/.local/state/krunner-org-roam/history.json`. Las pruebas se corren con `python3 tools/test.py`; `packaging/build-rpm.sh` hace el RPM y `tools/release.py` publica una versión.
