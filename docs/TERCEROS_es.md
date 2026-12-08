Software libre que usa krunner-org-roam
=======================================

*(English: [THIRD-PARTY.md](THIRD-PARTY.md))*

krunner-org-roam es software libre, bajo la Licencia Pública General de
GNU, versión 3 o posterior (GPL-3.0-or-later).  Usa el software libre de
esta lista: las bibliotecas que importa, los programas que corre o lee y
las interfaces que sigue.  No se copió en él código de ninguno de estos
proyectos.  Las licencias van con sus identificadores SPDX, y todas
permiten que las use un programa bajo la GPL 3.

Bibliotecas
-----------

- **Python** y su biblioteca estándar, con **Tkinter** (para la
  aplicación de ajustes) — Python Software Foundation;
  <https://www.python.org>; PSF-2.0.  Tkinter usa **Tcl/Tk**
  (<https://www.tcl-lang.org>; TCL).
- **dbus-python** — el proyecto D-Bus de freedesktop.org;
  <https://gitlab.freedesktop.org/dbus/dbus-python>; MIT.  Con ella el
  runner habla con KRunner.
- **PyGObject** — el proyecto GNOME;
  <https://gitlab.gnome.org/GNOME/pygobject>; LGPL-2.1-or-later.  Solo se
  usa su ciclo principal de GLib, para D-Bus.

Programas y formatos
--------------------

- **org-roam** — Jethro Kuan y sus colaboradores;
  <https://github.com/org-roam/org-roam>; GPL-3.0-or-later.  No se copió
  su código; solo se siguió su comportamiento.  El runner lee la tabla
  `files` de la base SQLite de org-roam, para saber qué notas están
  indexadas; lee `ROAM_ALIASES` como org-roam (palabras, o varias entre
  comillas) y deja fuera lo que lleva `ROAM_EXCLUDE`, como org-roam.  Las
  notas nuevas las hacen las funciones de org-roam
  (`org-roam-capture-`, `org-roam-node-create`), llamadas en el Emacs que
  está corriendo.
- **Org mode** — Carsten Dominik, Bastien Guerry, Ihor Radchenko y sus
  colaboradores; <https://orgmode.org>; GPL-3.0-or-later.  El runner lee
  la sintaxis Org de las notas (encabezados, etiquetas, palabras de
  tarea, prioridades, cajones de propiedades, enlaces) con un analizador
  propio, pequeño, y llama funciones de Org en Emacs para desplegar un
  encabezado (`org-fold-show-context`, `org-reveal`,
  `org-fold-show-entry`).
- **GNU Emacs** — la Free Software Foundation;
  <https://www.gnu.org/software/emacs/>; GPL-3.0-or-later.  Las notas se
  abren con `emacsclient`, o en un Emacs nuevo.
- **KRunner** — KDE; <https://invent.kde.org/frameworks/krunner>; LGPL.
  El runner implementa la interfaz de D-Bus `org.kde.krunner1` de
  KRunner, y la aplicación de ajustes lee los colores y la letra de
  Plasma en `kdeglobals`.

Proyectos propios
-----------------

El instalador, el corredor de pruebas (`tools/test.py`) y las
herramientas de publicación (`packaging/build-rpm.sh`,
`tools/release.py`, `tools/sign_release.py`, `tools/zenodo.py`) vienen de
los runners anteriores del autor, krunner-py-wk y krunner-py-words, bajo
la misma licencia.
