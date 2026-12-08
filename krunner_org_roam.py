#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENCE.txt file for details.
"""Las notas de org-roam en KRunner: se escribe «rn rosa» y aparecen los
encabezados (y los títulos) de las notas que dicen «rosa».

Es un runner de D-Bus (la interfaz org.kde.krunner1): KRunner llama a
Match con cada consulta (véase el .desktop que escribe install.py) y a Run
cuando se elige un resultado.  D-Bus arranca este programa la primera vez
que hace falta, y queda corriendo, con el índice de las notas en memoria.

    python3 krunner_org_roam.py

Enter abre la nota en Emacs, en ese encabezado; las acciones copian un
enlace de Org a él y abren los ajustes (settings_dialog.py).  «rn ?» (o
«rn settings») da un solo resultado, que abre los ajustes.  Necesita
python3-dbus y python3-gobject.
"""

import argparse
import glob
import os
import shlex
import shutil
import subprocess
import sys
import threading

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

import notes
import runner_settings

if sys.version_info < (3, 14):
    sys.exit('krunner-org-roam needs Python 3.14 or later.')

VERSION = '1.0'
SERVICE = 'io.github.nivaca.OrgRoamKRunner'
PATH = '/runner'
IFACE = 'org.kde.krunner1'
#  What starts a query, as usual (the settings can change it): rn rosa
PREFIX = runner_settings.PREFIX
CATEGORY = 'org-roam'
#  Los tipos de resultado de KRunner (KRunner::QueryMatch::CategoryRelevance)
EXACT = 100
POSSIBLE = 30
#  Lo que pide los ajustes, después del prefijo: rn ?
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
    """The query without PREFIX and a space, or None if it is not for
    us."""
    start = prefix.lower() + ' '
    if query.lower().startswith(start):
        return query[len(start):]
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
# Abrir y copiar

def _elisp(text: str) -> str:
    """TEXT as an Emacs Lisp string."""
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"'


def emacs_eval(file: str, line: int) -> str:
    """What emacsclient evaluates: the file, at LINE, with the headline
    unfolded, in a frame brought to the front."""
    return f"""(progn
  (find-file {_elisp(file)})
  (goto-char (point-min))
  (forward-line {line - 1})
  (when (derived-mode-p 'org-mode)
    (ignore-errors
      (if (fboundp 'org-fold-show-context) (org-fold-show-context 'link-search)
        (org-reveal))
      (when (org-at-heading-p)
        (if (fboundp 'org-fold-show-entry) (org-fold-show-entry)
          (org-show-entry)))))
  (ignore-errors (recenter 0))
  (ignore-errors (select-frame-set-input-focus (selected-frame)))
  t)"""


def editor_command(editor: str, file: str, line: int) -> list[str]:
    """The command of EDITOR (a command line with {file} and {line};
    without {file}, the file goes at the end)."""
    args = shlex.split(editor)
    if not any('{file}' in a for a in args):
        args.append('{file}')
    return [a.replace('{file}', file).replace('{line}', str(line))
            for a in args]


def open_note(file: str, line: int, editor: str = '') -> None:
    """Opens FILE at LINE: with EDITOR if there is one; else in the Emacs
    that runs (emacsclient, reusing its frame or making one), or else in
    a new Emacs.  On a thread: KRunner is not kept waiting."""
    def run():
        if editor:
            try:
                subprocess.Popen(editor_command(editor, file, line),
                                 start_new_session=True)
            except (OSError, ValueError) as e:
                print(f'krunner-org-roam: {editor!r}: {e}', file=sys.stderr)
            return
        # (emacsclient falla si no hay un servidor de Emacs corriendo)
        try:
            done = subprocess.run(
                ['emacsclient', '-n', '-r', '--eval', emacs_eval(file, line)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=15)
            if done.returncode == 0:
                return
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            subprocess.Popen(['emacs', f'+{line}', file],
                             start_new_session=True)
        except OSError as e:
            print(f'krunner-org-roam: emacs: {e}', file=sys.stderr)
    threading.Thread(target=run, daemon=True).start()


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
        if text is None or not text.strip():
            return []
        self.found = {}
        if asks_settings(text):
            return [('settings', 'org-roam settings', 'configure', EXACT, 1.0,
                     properties(subtext='The prefix, the notes and the '
                                'editor', actions=dbus.Array([],
                                                             signature='s')))]
        try:
            found = self.index.search(text, mine.results)
        except Exception as e:          # (si no, KRunner no muestra nada)
            print(f'krunner-org-roam: {text!r}: {e!r}', file=sys.stderr)
            return []
        if not found and not self.index.headings():
            # Sin notas: lo más probable es una carpeta equivocada
            return [('settings', f'No org-roam notes in {mine.folder}',
                     'configure', POSSIBLE, 0.5,
                     properties(subtext='Open the settings',
                                actions=dbus.Array([], signature='s')))]
        return self.answer(found, text)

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
        h = self.found.get(str(key))
        if h is None:
            return
        if action == 'copy':
            copy_text(h.link())
        else:
            open_note(h.file, h.line, self.mine.editor)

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
    name = dbus.service.BusName(SERVICE, bus)  # noqa: F841 (kept)
    GLib.MainLoop().run()


if __name__ == '__main__':
    main()
