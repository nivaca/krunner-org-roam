# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENCE.txt file for details.
"""Las notas de org-roam como encabezados que se pueden buscar.

Esta parte no sabe nada de D-Bus, así que se prueba sola.  La lista de
archivos sale de la base de datos de org-roam (la tabla files), o, si no
la hay, de la carpeta de notas, recorrida entera.  De cada archivo se leen
el título (#+title), las etiquetas (#+filetags), el ID del archivo y todos
sus encabezados, con su nivel, sus etiquetas, su ID y su línea.

    rosa            los encabezados (y los títulos) con «rosa»
    ockham supp     todas las palabras, en el encabezado o en su ruta
    rosa #latin     solo los que tengan la etiqueta latin

Cada archivo se vuelve a leer solo si cambió (su fecha y su tamaño).
"""

from __future__ import annotations

import os
import re
import sqlite3
import time
import unicodedata
from dataclasses import dataclass, field

#  Las palabras clave de tarea que se quitan del comienzo de un encabezado
TODO_WORDS = frozenset({'TODO', 'DONE', 'NEXT', 'WAITING', 'WAIT', 'HOLD',
                        'STARTED', 'SOMEDAY', 'CANCELLED', 'CANCELED',
                        'COMMENT'})
#  How often (seconds) the files are checked again for changes
REFRESH = 2.0


@dataclass
class Heading:
    """One searchable thing: a headline of a file (LEVEL 1 or more), or the
    file itself, by its title (LEVEL 0)."""
    file: str
    level: int
    text: str
    line: int                           # (1-based; 1 for the file)
    title: str                          # (the title of its file)
    path: list[str] = field(default_factory=list)   # (its parents)
    tags: list[str] = field(default_factory=list)   # (inherited too)
    id: str = ''
    # (lo que se compara: texto plegado, sin tildes ni mayúsculas)
    folded: str = ''
    context: str = ''

    def link(self) -> str:
        """An Org link to it: by ID if it has one, else by file (and
        headline)."""
        if self.id:
            return f'[[id:{self.id}][{self.text}]]'
        if self.level == 0:
            return f'[[file:{self.file}][{self.text}]]'
        return f'[[file:{self.file}::*{self.text}][{self.text}]]'


def fold(text: str) -> str:
    """TEXT for comparing: no case, no accents (Galerías -> galerias)."""
    decomposed = unicodedata.normalize('NFKD', text.casefold())
    return ''.join(c for c in decomposed if not unicodedata.combining(c))


# ---------------------------------------------------------------------
# Lectura de un archivo Org

_HEADLINE = re.compile(r'^(\*+)\s+(.*?)\s*$')
#  Las etiquetas al final: :una:otra:
_TAGS = re.compile(r'\s+(:[\w@#%:]+:)\s*$')
_PRIORITY = re.compile(r'^\[#[A-Za-z0-9]\]\s*')
#  Statistics cookies: [1/3] [50%]
_COOKIE = re.compile(r'\s*\[\d*(?:/\d*|%)\]')
#  [[target][description]] y [[target]]
_LINK = re.compile(r'\[\[([^\]]*)\](?:\[([^\]]*)\])?\]')
_KEYWORD = re.compile(r'^#\+(\w+):\s*(.*?)\s*$', re.IGNORECASE)
_PROPERTY = re.compile(r'^\s*:([^:\s]+):\s*(.*?)\s*$')
_PLANNING = re.compile(r'^\s*(SCHEDULED|DEADLINE|CLOSED):')


def tag_list(text: str) -> list[str]:
    """':a:b:' -> ['a', 'b']."""
    return [t for t in text.strip().split(':') if t]


def clean_headline(raw: str) -> tuple[str, list[str]]:
    """(the text, the tags) of a headline without its stars: no TODO word,
    priority, cookies or tags, and links shown by their description."""
    tags: list[str] = []
    m = _TAGS.search(raw)
    if m:
        tags = tag_list(m.group(1))
        raw = raw[:m.start()]
    first, _, rest = raw.partition(' ')
    if first in TODO_WORDS:
        raw = rest
    raw = _PRIORITY.sub('', raw.lstrip())
    raw = _COOKIE.sub('', raw)
    raw = _LINK.sub(lambda m: m.group(2) or m.group(1), raw)
    return ' '.join(raw.split()), tags


def _drawer_id(lines: list[str], start: int) -> str:
    """The :ID: of the property drawer that begins at START (after an
    optional planning line), or ''."""
    i = start
    if i < len(lines) and _PLANNING.match(lines[i]):
        i += 1
    if i >= len(lines) or lines[i].strip().upper() != ':PROPERTIES:':
        return ''
    for line in lines[i + 1:]:
        if line.strip().upper() == ':END:' or _HEADLINE.match(line):
            break
        m = _PROPERTY.match(line)
        if m and m.group(1).upper() == 'ID':
            return m.group(2)
    return ''


def parse(file: str, text: str) -> list[Heading]:
    """The file (its title) and its headlines, from its TEXT."""
    lines = text.splitlines()
    title = ''
    file_tags: list[str] = []
    file_id = ''
    # El preámbulo: lo que hay antes del primer encabezado
    for i, line in enumerate(lines):
        if _HEADLINE.match(line):
            break
        m = _KEYWORD.match(line)
        if m:
            key = m.group(1).lower()
            if key == 'title' and not title:
                title = m.group(2)
            elif key == 'filetags':
                file_tags += tag_list(m.group(2))
        elif not file_id and line.strip().upper() == ':PROPERTIES:':
            file_id = _drawer_id(lines, i)
    if not title:
        title = os.path.splitext(os.path.basename(file))[0]
    out = [Heading(file, 0, title, 1, title, [], list(file_tags), file_id)]
    # (los padres del encabezado actual: (nivel, texto, etiquetas))
    parents: list[tuple[int, str, list[str]]] = []
    for i, line in enumerate(lines):
        m = _HEADLINE.match(line)
        if not m:
            continue
        level = len(m.group(1))
        heading, tags = clean_headline(m.group(2))
        if not heading:
            continue
        while parents and parents[-1][0] >= level:
            parents.pop()
        inherited = file_tags + [t for p in parents for t in p[2]]
        all_tags = list(dict.fromkeys(inherited + tags))
        out.append(Heading(file, level, heading, i + 1, title,
                           [p[1] for p in parents], all_tags,
                           _drawer_id(lines, i + 1)))
        parents.append((level, heading, tags))
    for h in out:
        h.folded = fold(h.text)
        h.context = fold(' '.join([h.title] + h.path if h.level else []))
    return out


# ---------------------------------------------------------------------
# Qué archivos

def _elisp_string(value) -> str:
    """A string as org-roam's database keeps it (printed by Emacs, in
    double quotes): '"/a/b.org"' -> '/a/b.org'."""
    if not isinstance(value, str):
        return ''
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return re.sub(r'\\(.)', r'\1', value[1:-1])
    return value


def database_files(database: str) -> list[str] | None:
    """The files that org-roam indexed (its table files), or None if the
    database cannot be read."""
    if not database or not os.path.isfile(database):
        return None
    try:
        # (solo lectura: Emacs puede estar escribiendo en ella)
        con = sqlite3.connect(f'file:{database}?mode=ro', uri=True,
                              timeout=1.0)
        try:
            rows = con.execute('SELECT file FROM files').fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return None
    return [f for f in (_elisp_string(r[0]) for r in rows) if f]


def folder_files(folder: str) -> list[str]:
    """The .org files under FOLDER, without hidden folders (.git)."""
    out = []
    for top, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        out += [os.path.join(top, f) for f in files
                if f.endswith('.org') and not f.startswith(('.', '#'))]
    return out


def inside(file: str, folder: str) -> bool:
    folder = os.path.join(os.path.realpath(folder), '')
    return os.path.realpath(file).startswith(folder)


# ---------------------------------------------------------------------
# El índice y la búsqueda

class Index:
    """The headings of the notes in FOLDER: the files that org-roam's
    DATABASE lists (only those inside FOLDER), or, without a database, all
    the .org files of FOLDER."""

    def __init__(self, folder: str, database: str = ''):
        self.folder = os.path.expanduser(folder)
        self.database = os.path.expanduser(database) if database else ''
        # file -> ((mtime, size), its headings)
        self._files: dict[str, tuple[tuple, list[Heading]]] = {}
        self._checked = 0.0
        self.source = ''                # ('database' or 'folder')

    def files(self) -> list[str]:
        found = database_files(self.database)
        if found is not None:
            self.source = 'database'
            return [f for f in found if inside(f, self.folder)]
        self.source = 'folder'
        return folder_files(self.folder)

    def refresh(self, force: bool = False) -> None:
        """Reads the files that are new or changed, and forgets those that
        are gone (at most every REFRESH seconds, unless FORCE)."""
        now = time.monotonic()
        if not force and self._files and now - self._checked < REFRESH:
            return
        self._checked = now
        kept: dict[str, tuple[tuple, list[Heading]]] = {}
        for f in self.files():
            try:
                st = os.stat(f)
            except OSError:
                continue                # (borrado, o la base va atrasada)
            stamp = (st.st_mtime_ns, st.st_size)
            old = self._files.get(f)
            if old and old[0] == stamp:
                kept[f] = old
                continue
            try:
                with open(f, encoding='utf-8', errors='replace') as fh:
                    kept[f] = (stamp, parse(f, fh.read()))
            except OSError:
                continue
        self._files = kept

    def headings(self) -> list[Heading]:
        return [h for _, hs in self._files.values() for h in hs]

    def search(self, query: str, most: int = 12) -> list[Heading]:
        """The headings that have every word of QUERY (in themselves, or
        in the title and headlines above them) and every #tag, the best
        first."""
        self.refresh()
        words, tags = parse_query(query)
        if not words and not tags:
            return []
        whole = ' '.join(words)
        scored = []
        for h in self.headings():
            if tags and not all(t in (fold(x) for x in h.tags) for t in tags):
                continue
            s = score(h, words, whole)
            if s is not None:
                scored.append((s, h))
        # Mejor puntaje, luego el texto más corto, luego el título
        scored.sort(key=lambda p: (-p[0], len(p[1].text), p[1].title,
                                   p[1].line))
        return [h for _, h in scored[:most]]


def parse_query(query: str) -> tuple[list[str], list[str]]:
    """(the words, the #tags), folded: 'Rosa #Latin' -> (['rosa'],
    ['latin'])."""
    words, tags = [], []
    for w in fold(query).split():
        if w.startswith('#') and len(w) > 1:
            tags.append(w[1:])
        elif w != '#':
            words.append(w)
    return words, tags


def _starts_word(word: str, text: str) -> bool:
    """Whether WORD begins one of the words of TEXT."""
    return re.search(r'(?:^|\W)' + re.escape(word), text) is not None


def score(h: Heading, words: list[str], whole: str) -> int | None:
    """How well H answers the WORDS (WHOLE: them, joined), or None if it
    lacks one of them."""
    total = 0
    for w in words:
        if w in h.folded:
            total += 3 if _starts_word(w, h.folded) else 2
        elif w in h.context:
            total += 1                  # (solo en la ruta)
        else:
            return None
    if whole and h.folded == whole:
        total += 10
    elif whole and h.folded.startswith(whole):
        total += 5
    return total


def exact(h: Heading, query: str) -> bool:
    """Whether H is just what QUERY names (its text, without the tags)."""
    words, _ = parse_query(query)
    return bool(words) and h.folded == ' '.join(words)
