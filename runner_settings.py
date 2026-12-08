# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENCE.txt file for details.
"""Los ajustes del runner: ~/.config/krunner-org-roam/settings.ini

    [runner]
    prefix = rn                         ; lo que empieza una búsqueda: rn rosa
    folder = ~/roamnotes                ; la carpeta de las notas
    database = ~/.emacs.d/org-roam.db   ; la base de org-roam (vacía: la carpeta)
    results = 12                        ; a lo sumo tantos resultados
    editor =                            ; la orden que abre una nota (vacía: Emacs)

La orden del editor puede llevar {file} y {line}; sin ella, la nota se
abre en el Emacs que esté corriendo (emacsclient), o en uno nuevo.
"""

from __future__ import annotations

import configparser
import os
from dataclasses import dataclass

SECTION = 'runner'
#  The usual values
PREFIX = 'rn'
FOLDER = '~/roamnotes'
DATABASE = '~/.emacs.d/org-roam.db'
RESULTS = 12
MOST_RESULTS = 50


def path() -> str:
    """Where the settings are kept (XDG_CONFIG_HOME is honoured)."""
    base = os.environ.get('XDG_CONFIG_HOME') or \
        os.path.expanduser('~/.config')
    return os.path.join(base, 'krunner-org-roam', 'settings.ini')


@dataclass
class RunnerSettings:
    prefix: str = PREFIX
    folder: str = FOLDER
    database: str = DATABASE            # ('': no database, the folder)
    results: int = RESULTS
    editor: str = ''                    # ('': Emacs)


def good_prefix(text: str) -> str | None:
    """TEXT as a prefix (a word, without spaces), or None if it cannot
    be one."""
    text = text.strip()
    if not text or any(c.isspace() for c in text):
        return None
    return text


def _number(text, usual: int, most: int) -> int:
    # (lo que no es un número da el valor habitual; lo demás, acotado)
    try:
        return min(max(int(text), 1), most)
    except (TypeError, ValueError):
        return usual


def load() -> RunnerSettings:
    """The saved settings (the usual ones where the file has nothing, or
    something wrong)."""
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read(path(), encoding='utf-8')
    except (configparser.Error, UnicodeDecodeError):
        return RunnerSettings()
    section = parser[SECTION] if parser.has_section(SECTION) else {}
    return RunnerSettings(
        prefix=good_prefix(section.get('prefix', PREFIX)) or PREFIX,
        folder=section.get('folder', '').strip() or FOLDER,
        # (una base vacía en el archivo quiere decir: sin base)
        database=section.get('database', DATABASE).strip(),
        results=_number(section.get('results'), RESULTS, MOST_RESULTS),
        editor=section.get('editor', '').strip())


def save(s: RunnerSettings) -> None:
    """Writes S, by way of a temporary file (never half written)."""
    parser = configparser.ConfigParser(interpolation=None)
    parser[SECTION] = {'prefix': s.prefix, 'folder': s.folder,
                       'database': s.database, 'results': str(s.results),
                       'editor': s.editor}
    os.makedirs(os.path.dirname(path()), exist_ok=True)
    tmp = path() + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        parser.write(f)
    os.replace(tmp, path())
