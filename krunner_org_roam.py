#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENSE file for details.
"""Las notas de org-roam en KRunner: se escribe «org rosa» y aparecen los
encabezados (y los títulos) de las notas que dicen «rosa».

Es un runner de D-Bus (la interfaz org.kde.krunner1): KRunner llama a
Match con cada consulta (véase el .desktop que escribe install.py) y a Run
cuando se elige un resultado.  D-Bus arranca este programa la primera vez
que hace falta, y queda corriendo, con el índice de las notas en memoria.

    python3 krunner_org_roam.py

Enter abre la nota en Emacs, en ese encabezado; las acciones copian un
enlace de Org a él y abren los ajustes (settings_dialog.py).  «org ?» (o
«org settings») da un solo resultado, que abre los ajustes.  El prefijo
solo («org») muestra las últimas notas abiertas, y al final de los
resultados se ofrece crear una nota nueva con lo escrito (la captura de
org-roam).  «org !new» (la palabra se cambia en los ajustes) da un solo
resultado, que abre la captura en Emacs: con el título que sigue, o
pidiéndolo («org !new Ockham y la suposición»).  Necesita python3-dbus y
python3-gobject.
"""

import argparse
import glob
import os
import shutil
import subprocess
import sys

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

import history
import notes
import opener
import runner_settings

if sys.version_info < (3, 14):
    sys.exit('krunner-org-roam needs Python 3.14 or later.')

VERSION = '1.1.1'
SERVICE = 'io.github.nivaca.OrgRoamKRunner'
PATH = '/runner'
IFACE = 'org.kde.krunner1'
#  What starts a query, as usual (the settings can change it): org rosa
PREFIX = runner_settings.PREFIX
CATEGORY = 'org-roam'
#  Los tipos de resultado de KRunner (KRunner::QueryMatch::CategoryRelevance)
EXACT = 100
POSSIBLE = 30
#  Lo que pide los ajustes, después del prefijo: org ?
ASK_SETTINGS = ('?', 'settings')
#  Between the parts of a path: Title › Parent › Heading
ARROW = ' › '

HERE = os.path.dirname(os.path.abspath(__file__))


def icon() -> str:
    """Emacs's icon if the theme has it, else a text file."""
    for base in (os.environ.get('XDG_DATA_HOME') or
                 os.path.expanduser('~/.local/share'), '/usr/share'):
        if glob.glob(os.path.join(base, 'icons', '*', '*', 'apps',
                                  'emacs.*')):
            return 'emacs'
    return 'text-x-generic'


def strip_prefix(query: str, prefix: str = PREFIX) -> str | None:
    """The query without PREFIX and a space ('' for the prefix alone), or
    None if it is not for us."""
    start = prefix.lower() + ' '
    if query.lower().startswith(start):
        return query[len(start):]
    if query.strip().lower() == prefix.lower():
        return ''
    return None


def asks_settings(text: str) -> bool:
    return text.strip().lower() in ASK_SETTINGS


def subtext(h: notes.Heading) -> str:
    """What KRunner shows under a match: where it is, and its tags."""
    if h.level == 0:
        where = os.path.basename(h.file)
    else:
        where = ARROW.join([h.title] + h.path)
    if h.tags:
        where += '   :' + ':'.join(h.tags) + ':'
    return where


# ---------------------------------------------------------------------
# Copiar

def copy_text(text: str) -> None:
    """Puts TEXT in the clipboard: through Klipper, or else wl-copy or
    xclip."""
    try:
        klipper = dbus.SessionBus().get_object('org.kde.klipper', '/klipper')
        klipper.setClipboardContents(text,
                                     dbus_interface='org.kde.klipper.klipper')
        return
    except dbus.DBusException:
        pass
    for command in (['wl-copy'], ['xclip', '-selection', 'clipboard']):
        if shutil.which(command[0]):
            subprocess.run(command, input=text.encode(), check=False)
            return


def new_title(text: str) -> str:
    """The title of a new note from a query: its words, without the
    #tags."""
    return ' '.join(w for w in text.split() if not w.startswith('#'))


def asks_new(text: str, keyword: str) -> str | None:
    """The title of the new note that TEXT asks for with KEYWORD ('' for
    the keyword alone, when Emacs asks for it), or None if TEXT is not
    that: org !new Ockham on supposition.  While the keyword is being
    typed (!, !n, !ne, with nothing after it) it is asked for already, if
    the keyword begins with a sign: a word like "new" would take "n"."""
    word, _, rest = text.strip().partition(' ')
    word, keyword = word.lower(), keyword.lower()
    if word != keyword:
        # A medio escribir: solo la palabra, y solo si empieza con un signo
        typing = (not rest.strip() and word and keyword.startswith(word)
                  and not keyword[0].isalnum())
        return '' if typing else None
    # (el resto, tal como se escribió: aquí # no marca etiquetas)
    return rest.strip()


def properties(**values) -> dbus.Dictionary:
    return dbus.Dictionary({'category': CATEGORY, **values}, signature='sv')


# ---------------------------------------------------------------------
# El runner

class Runner(dbus.service.Object):

    def __init__(self, bus=None):
        # (sin bus, como en las pruebas: no se exporta)
        super().__init__(*((bus, PATH) if bus is not None else ()))
        self.icon = icon()
        self.mine = runner_settings.load()
        self.index = self._index()
        self.found: dict[str, notes.Heading] = {}   # (de la última respuesta)
        # El título de la nota nueva que se ofrece ('' si Emacs lo pide;
        # None, si no se ofrece ninguna)
        self.title: str | None = None

    def _index(self) -> notes.Index:
        return notes.Index(self.mine.folder, self.mine.database)

    def settings(self) -> runner_settings.RunnerSettings:
        """The settings, read again (a small file, which the settings
        window may have changed); a new folder or database makes a new
        index."""
        mine = runner_settings.load()
        if (mine.folder, mine.database) != (self.mine.folder,
                                            self.mine.database):
            self.mine = mine
            self.index = self._index()
        self.mine = mine
        return mine

    @dbus.service.method(IFACE, out_signature='a(sss)')
    def Actions(self):
        return [('copy', 'Copy Org link', 'edit-copy'),
                ('settings', 'Settings', 'configure')]

    @dbus.service.method(IFACE, in_signature='s',
                         out_signature='a(sssida{sv})')
    def Match(self, query):
        mine = self.settings()
        text = strip_prefix(str(query), mine.prefix)
        if text is None:
            return []
        self.found = {}
        self.title = None
        if not text.strip():
            return self.recent(mine.results)
        title = asks_new(text, mine.new_keyword)
        if title is not None:
            # Only the new note: org !new [TITLE]
            self.title = title
            name = f'New note: {title}' if title else 'New org-roam note'
            note = 'org-roam-node-find, in a new Emacs frame'
            return [('new', name, 'document-new', EXACT, 1.0,
                     properties(subtext=note,
                                actions=dbus.Array([], signature='s')))]
        if asks_settings(text):
            return [('settings', 'org-roam settings', 'configure', EXACT, 1.0,
                     properties(subtext='The prefix, the notes and the '
                                'editor', actions=dbus.Array([],
                                                             signature='s')))]
        try:
            found = self.index.search(text, mine.results,
                                      history.uses(history.load()))
        except Exception as e:          # (si no, KRunner no muestra nada)
            print(f'krunner-org-roam: {text!r}: {e!r}', file=sys.stderr)
            return []
        if not found and not self.index.headings():
            # Sin notas: lo más probable es una carpeta equivocada
            return [('settings', f'No org-roam notes in {mine.folder}',
                     'configure', POSSIBLE, 0.5,
                     properties(subtext='Open the settings',
                                actions=dbus.Array([], signature='s')))]
        out = self.answer(found, text)
        title = new_title(text)
        if mine.new_note and title and \
                not any(notes.exact(h, text) for h in found):
            # La última: una nota nueva con lo escrito
            self.title = title
            out.append(('new', f'New note: {title}', 'document-new',
                        POSSIBLE, 0.0,
                        properties(subtext='org-roam-node-find, in a new '
                                   'Emacs frame',
                                   actions=dbus.Array([], signature='s'))))
        return out

    def recent(self, most: int) -> list:
        """The notes opened last (for the prefix alone), those still
        there."""
        self.index.refresh()
        found = []
        for key in history.recent(history.load()):
            h = self.index.find(key)
            if h is not None:
                found.append(h)
            if len(found) >= most:
                break
        return self.answer(found, '')

    def answer(self, found: list[notes.Heading], query: str) -> list:
        """The matches as KRunner wants them; they are kept for Run."""
        out = []
        for i, h in enumerate(found):
            key = str(i)
            self.found[key] = h
            kind = EXACT if notes.exact(h, query) else POSSIBLE
            out.append((key, h.text, self.icon, kind, 1.0 - i / 100,
                        properties(subtext=subtext(h))))
        return out

    @dbus.service.method(IFACE, in_signature='ss')
    def Run(self, key, action):
        if str(key) == 'settings' or action == 'settings':
            self.open_settings()
            return
        if str(key) == 'new':
            if self.title is not None:
                opener.new_note(self.title)
            return
        h = self.found.get(str(key))
        if h is None:
            return
        if action == 'copy':
            copy_text(h.link())
        else:
            history.record(h.key())
            opener.open_note(h.file, h.line, self.mine.editor)

    def open_settings(self):
        subprocess.Popen([sys.executable,
                          os.path.join(HERE, 'settings_dialog.py')],
                         start_new_session=True)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='org-roam notes in KRunner (a D-Bus runner).')
    parser.add_argument('-V', '--version', action='version',
                        version=f'krunner-org-roam {VERSION}')
    parser.parse_args(argv)
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    runner = Runner(bus)
    runner.index.refresh()              # (leído antes de tomar el nombre)
    try:
        # (sin cola: si ya hay uno, este no espera en silencio)
        name = dbus.service.BusName(SERVICE, bus,  # noqa: F841 (kept)
                                    do_not_queue=True)
    except dbus.exceptions.NameExistsException:
        sys.exit('krunner-org-roam: the runner is already running (stop it '
                 "with: python3 -c 'import install; install.stop_runner()')")
    GLib.MainLoop().run()


if __name__ == '__main__':
    main()
