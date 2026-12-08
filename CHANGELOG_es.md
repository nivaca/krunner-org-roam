# Registro de cambios

Los cambios notables de krunner-org-roam.

## 1.0 — Sin publicar

- Primera versión: los encabezados de las notas de org-roam en KRunner
  (KDE Plasma 6). Tras el prefijo `rn`, unas palabras dan los encabezados
  y los títulos de las notas que las tienen, en el propio encabezado o
  por encima de él, sin importar mayúsculas ni tildes; `#etiqueta` deja
  solo las notas y los encabezados con esa etiqueta, también heredada.
- Las notas son los archivos que lista la base de datos de org-roam,
  dentro de la carpeta de notas; sin base, todos los `.org` de la
  carpeta. Los encabezados se leen de los archivos, y un archivo se
  vuelve a leer solo cuando cambia.
- Enter abre la nota en Emacs, en el encabezado y desplegada (con
  `emacsclient`, o en un Emacs nuevo); se puede fijar otro editor, con
  `{file}` y `{line}`. Las acciones copian un enlace de Org al
  encabezado (por su ID, si lo tiene) y abren los ajustes.
- Una ventana de ajustes (`rn ?`, el menú de aplicaciones o
  `python3 settings_dialog.py`) para el prefijo, la carpeta de notas, la
  base de datos, el número de resultados y el editor, que se guardan en
  `~/.config/krunner-org-roam/settings.ini`; toma los colores y la letra
  de Plasma.
- `install.py` y `uninstall.py`, y pruebas que corren en paralelo
  (`tools/test.py`).
