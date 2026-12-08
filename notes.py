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

Los alias de org-roam (ROAM_ALIASES) se buscan como el propio texto, y lo
que lleva ROAM_EXCLUDE no aparece, como en org-roam.

Cada archivo se vuelve a leer solo si cambió (su fecha y su tamaño).
"""

from __future__ import annotations

import os
import re
import shlex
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
    aliases: list[str] = field(default_factory=list)
    # (lo que se compara: texto plegado, sin tildes ni mayúsculas)
    folded: str = ''
    context: str = ''
    folded_aliases: list[str] = field(default_factory=list)

    def key(self) -> str:
        """What names it in the history: its file and its text (not its
        line, which moves as the file is edited)."""
        return f'{self.file}::{self.text}' if self.level else self.file

    def link(self) -> str:
        """An Org link to it: by ID if it has one, else by file (and
        headline)."""
        if self.id:
            return f'[[id:{self.id}][{self.text}]]'
        if self.level == 0:
            return f'[[file:{self.file}][{self.text}]]'
        return f'[[file:{self.file}::*{self.text}][{self.text}]]'


#  Los apóstrofos se quitan al comparar: Ockham's -> ockhams
_APOSTROPHES = str.maketrans('', '', "'’`´")


def fold(text: str) -> str:
    """TEXT for comparing: no case, no accents, no apostrophes (Galerías
    -> galerias, Ockham's -> ockhams)."""
    decomposed = unicodedata.normalize('NFKD', text.casefold())
    return ''.join(c for c in decomposed
                   if not unicodedata.combining(c)).translate(_APOSTROPHES)


def plain(folded: str) -> str:
    """A folded text with only its words: 'ockhams razor: a' ->
    'ockhams razor a'."""
    return ' '.join(re.findall(r'\w+', folded))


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


def _drawer(lines: list[str], start: int) -> dict[str, str]:
    """The properties (names in capitals) of the drawer that begins at
    START, after an optional planning line; {} if there is none."""
    i = start
    if i < len(lines) and _PLANNING.match(lines[i]):
        i += 1
    if i >= len(lines) or lines[i].strip().upper() != ':PROPERTIES:':
        return {}
    found = {}
    for line in lines[i + 1:]:
        if line.strip().upper() == ':END:' or _HEADLINE.match(line):
            break
        m = _PROPERTY.match(line)
        if m:
            found.setdefault(m.group(1).upper(), m.group(2))
    return found


def alias_list(text: str) -> list[str]:
    """ROAM_ALIASES as org-roam reads it: words, or several in quotes
    ('"Big Name" other' -> ['Big Name', 'other'])."""
    try:
        return shlex.split(text)
    except ValueError:                  # (una comilla sin cerrar)
        return text.split()


def _excluded(props: dict[str, str]) -> bool:
    # ROAM_EXCLUDE con cualquier valor que no sea nil, como en org-roam
    value = props.get('ROAM_EXCLUDE')
    return value is not None and value.strip().lower() not in ('', 'nil')


def parse(file: str, text: str) -> list[Heading]:
    """The file (its title) and its headlines, from its TEXT."""
    lines = text.splitlines()
    title = ''
    file_tags: list[str] = []
    file_props: dict[str, str] = {}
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
        elif not file_props and line.strip().upper() == ':PROPERTIES:':
            file_props = _drawer(lines, i)
    if not title:
        title = os.path.splitext(os.path.basename(file))[0]
    out = []
    if not _excluded(file_props):
        out.append(Heading(file, 0, title, 1, title, [], list(file_tags),
                           file_props.get('ID', ''),
                           alias_list(file_props.get('ROAM_ALIASES', ''))))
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
        props = _drawer(lines, i + 1)
        # (un encabezado excluido sigue siendo padre de los de abajo)
        if not _excluded(props):
            out.append(Heading(file, level, heading, i + 1, title,
                               [p[1] for p in parents], all_tags,
                               props.get('ID', ''),
                               alias_list(props.get('ROAM_ALIASES', ''))))
        parents.append((level, heading, tags))
    for h in out:
        h.folded = fold(h.text)
        h.context = fold(' '.join([h.title] + h.path if h.level else []))
        h.folded_aliases = [fold(a) for a in h.aliases]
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

    def counts(self) -> tuple[int, int]:
        """(the notes, their headlines), as read last."""
        hs = self.headings()
        notes_ = sum(1 for h in hs if h.level == 0)
        return len(self._files), len(hs) - notes_

    def find(self, key: str) -> Heading | None:
        """The heading whose Heading.key() is KEY, if it is still there."""
        file = key.split('::', 1)[0]
        for h in self._files.get(file, (None, []))[1]:
            if h.key() == key:
                return h
        return None

    def search(self, query: str, most: int = 12,
               uses: dict[str, int] | None = None) -> list[Heading]:
        """The headings that have every word of QUERY (in themselves, in
        their aliases, or in the title and headlines above them) and every
        #tag, the best first; among equals, those opened more often (USES:
        key -> times)."""
        uses = uses or {}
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
        # Mejor puntaje, luego lo más usado, el texto más corto, el título
        scored.sort(key=lambda p: (-p[0], -uses.get(p[1].key(), 0),
                                   len(p[1].text), p[1].title, p[1].line))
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


def _score_text(text: str, context: str, words: list[str],
                whole: str) -> int | None:
    total = 0
    for w in words:
        if w in text:
            total += 3 if _starts_word(w, text) else 2
        elif w in context:
            total += 1                  # (solo en la ruta)
        else:
            return None
    # (sin la puntuación: «ockhams razor» es «Ockham's Razor»)
    if whole and plain(text) == plain(whole):
        total += 10
    elif whole and plain(text).startswith(plain(whole)):
        total += 5
    return total


def score(h: Heading, words: list[str], whole: str) -> int | None:
    """How well H answers the WORDS (WHOLE: them, joined), or None if it
    lacks one of them: by its text or, if better, by one of its
    aliases."""
    found = [s for s in (_score_text(t, h.context, words, whole)
                         for t in [h.folded] + h.folded_aliases)
             if s is not None]
    return max(found) if found else None


def exact(h: Heading, query: str) -> bool:
    """Whether H (or one of its aliases) is just what QUERY names, without
    the tags and the punctuation."""
    words, _ = parse_query(query)
    wanted = plain(' '.join(words))
    return bool(wanted) and any(plain(t) == wanted
                                for t in [h.folded] + h.folded_aliases)
