# Registro de cambios

Los cambios notables de krunner-org-roam. Las versiones publicadas, con
sus archivos, están en
[GitHub](https://github.com/nivaca/krunner-org-roam/releases).

## Sin publicar

- El depósito de Zenodo lleva el código de la etiqueta en un `.zip`
  (`krunner-org-roam-VERSIÓN-source.zip`, hecho con `git archive`), con su
  firma, un `SHA256SUMS` firmado y la clave pública; antes era un `.tar.gz`.
  `dist/` ya no guarda una copia: el ZIP de la versión, que se guarda allí,
  tiene los mismos archivos. `tools/zenodo.py` sigue aceptando un depósito
  con `.tar.gz`, como los borradores de antes.

## 1.1.1 — 2026-12-08

- «New org-roam note» aparece desde la primera letra de la palabra
  (`org !`, `org !n`, `org !ne`), para que otros complementos de KRunner,
  como la búsqueda de archivos, no ocupen la primera fila mientras se
  escribe; solo cuando la palabra empieza con un signo, como `!new`.

## 1.1 — 2026-12-08

- `org !new` crea una nota nueva sin buscar: su único resultado abre un
  marco nuevo de Emacs con `org-roam-node-find`, que pregunta por la nota;
  con `org !new TÍTULO` el título ya está escrito allí. La palabra (`!new` de ordinario) es un ajuste,
  junto al prefijo en la aplicación de ajustes (`new_keyword` en
  `settings.ini`), y funciona aunque esté apagada la nota nueva al final
  de los resultados.
- «New note: PALABRAS», al final de los resultados, también abre
  `org-roam-node-find` en un marco nuevo, con las palabras ya escritas,
  en lugar de empezar la captura de org-roam desde un temporizador.
- Cerrar o cancelar ese marco ya no vuelve a abrir Emacs unos segundos
  después. El runner tomaba cualquier error de `emacsclient` (y un Emacs
  ocupado con una pregunta) por la falta de un servidor de Emacs, y
  arrancaba un Emacs nuevo con la misma orden; ahora busca el socket del
  servidor, y solo arranca un Emacs propio cuando no lo hay.

## 1.0.1 — 2026-12-08

- El guion de publicación (`tools/release.py`) pone la etiqueta con
  nicolasvaughan@proton.me, la dirección de la clave de firma, como la de
  quien etiqueta, para que GitHub la muestre como verificada; los commits
  conservan la suya.
- La licencia está en `LICENSE` (era `LICENCE.txt`).
- `docs/THIRD-PARTY.md` y `docs/TERCEROS_es.md` listan el software libre
  que usa el runner, con sus autores y licencias.
- El README da el DOI de las versiones en Zenodo.

## 1.0 — 2026-12-08

- Primera versión: los encabezados de las notas de org-roam en KRunner
  (KDE Plasma 6). Tras el prefijo `org`, unas palabras dan los
  encabezados y los títulos de las notas que las tienen, en el propio
  encabezado o por encima de él, sin importar mayúsculas, tildes ni
  apóstrofos; `#etiqueta` deja solo las notas y los encabezados con esa
  etiqueta, también heredada. También se buscan los alias
  (`ROAM_ALIASES`), y se respeta `ROAM_EXCLUDE`.
- Las notas abiertas desde KRunner van primero entre resultados
  iguales, y el prefijo solo muestra las últimas abiertas.
- El último resultado ofrece una nota nueva con lo escrito, que hace la
  captura de org-roam en Emacs.
- Las notas son los archivos que lista la base de datos de org-roam,
  dentro de la carpeta de notas; sin base, todos los `.org` de la
  carpeta. Los encabezados se leen de los archivos, y un archivo se
  vuelve a leer solo cuando cambia.
- Enter abre la nota en Emacs, en el encabezado y desplegada (con
  `emacsclient`, o en un Emacs nuevo); se puede fijar otro editor, con
  `{file}` y `{line}`. Las acciones copian un enlace de Org al
  encabezado (por su ID, si lo tiene) y abren los ajustes.
- Una aplicación de ajustes («org-roam en KRunner» en el menú de
  aplicaciones, `org ?` o `python3 settings_dialog.py`) para el prefijo,
  la carpeta de notas, la base de datos, el número de resultados, el
  editor y la nota nueva, que se guardan en
  `~/.config/krunner-org-roam/settings.ini`. Dice cuántas notas y
  encabezados se encuentran con ellos, tiene una búsqueda de prueba que
  abre los resultados y puede borrar el historial; toma los colores y la
  letra de Plasma.
- `install.py` y `uninstall.py`, y pruebas que corren en paralelo
  (`tools/test.py`).
- Un RPM firmado, compilado en Copr (nivaca/krunner-org-roam) antes de
  publicar la versión en GitHub, con un ZIP del código, las firmas y la
  clave pública; el código se deposita en Zenodo.
