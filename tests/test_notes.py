# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENCE.txt file for details.
"""Pruebas de notes.py: la lectura de los archivos Org, la base de datos
de org-roam, el índice y la búsqueda (con notas hechas para la ocasión)."""

import os
import sqlite3
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import notes  # noqa: E402

NOTE = """\
:PROPERTIES:
:ID:       aaaa-1111
:END:
#+title: Ockham on signification
#+filetags: :philosophy:Ockham:

Some text.

* TODO [#A] Supposition [1/3] :logic:
SCHEDULED: <2026-12-08 Tue>
:PROPERTIES:
:ID:       bbbb-2222
:END:
** Personal supposition
** Simple supposition :rare:
* See [[https://example.org][the SEP entry]]
* Galerías Condes
"""


def write(folder, name, text):
    path = os.path.join(folder, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    return path


def make_database(path, files):
    """A database with org-roam's table files, its paths as Emacs prints
    them (in double quotes)."""
    con = sqlite3.connect(path)
    con.execute('CREATE TABLE files (file UNIQUE PRIMARY KEY, title, hash '
                'NOT NULL, atime NOT NULL, mtime NOT NULL)')
    con.executemany('INSERT INTO files VALUES (?, NULL, "", 0, 0)',
                    [('"' + f.replace('"', '\\"') + '"',) for f in files])
    con.commit()
    con.close()


class TestParse(unittest.TestCase):

    def setUp(self):
        self.hs = notes.parse('/n/ockham.org', NOTE)

    def test_file_heading(self):
        top = self.hs[0]
        self.assertEqual(top.level, 0)
        self.assertEqual(top.text, 'Ockham on signification')
        self.assertEqual(top.tags, ['philosophy', 'Ockham'])
        self.assertEqual(top.id, 'aaaa-1111')
        self.assertEqual(top.line, 1)

    def test_headline_is_cleaned(self):
        h = self.hs[1]
        self.assertEqual(h.text, 'Supposition')
        self.assertEqual(h.level, 1)
        self.assertEqual(h.line, 9)
        # (las etiquetas del archivo y las suyas)
        self.assertEqual(h.tags, ['philosophy', 'Ockham', 'logic'])
        # (el cajón viene después de la línea SCHEDULED)
        self.assertEqual(h.id, 'bbbb-2222')

    def test_path_and_inherited_tags(self):
        h = self.hs[3]
        self.assertEqual(h.text, 'Simple supposition')
        self.assertEqual(h.path, ['Supposition'])
        self.assertEqual(h.tags, ['philosophy', 'Ockham', 'logic', 'rare'])
        self.assertEqual(h.id, '')

    def test_link_by_description(self):
        self.assertEqual(self.hs[4].text, 'See the SEP entry')
        self.assertEqual(self.hs[4].path, [])

    def test_title_from_file_name(self):
        hs = notes.parse('/n/2021-09-03-vpn.org', '* One\n')
        self.assertEqual(hs[0].text, '2021-09-03-vpn')
        self.assertEqual(hs[1].title, '2021-09-03-vpn')

    def test_first_level_two(self):
        # Un archivo que empieza en el nivel 2, sin padre
        hs = notes.parse('/n/a.org', '#+title: A\n** Two\n*** Three\n')
        self.assertEqual([h.path for h in hs[1:]], [[], ['Two']])

    def test_not_headlines(self):
        hs = notes.parse('/n/a.org', '*bold* text\n *  indented\n*\n')
        self.assertEqual(len(hs), 1)

    def test_aliases(self):
        hs = notes.parse('/n/a.org', ':PROPERTIES:\n:ID: 1\n'
                         ':ROAM_ALIASES: "Venerable Inceptor" Occam\n:END:\n'
                         '#+title: William of Ockham\n'
                         '* Razor\n:PROPERTIES:\n:ROAM_ALIASES: parsimony\n'
                         ':END:\n')
        self.assertEqual(hs[0].aliases, ['Venerable Inceptor', 'Occam'])
        self.assertEqual(hs[1].aliases, ['parsimony'])

    def test_excluded(self):
        hs = notes.parse('/n/a.org', '#+title: A\n* Private\n:PROPERTIES:\n'
                         ':ROAM_EXCLUDE: t\n:END:\n** Inside\n'
                         '* Kept\n:PROPERTIES:\n:ROAM_EXCLUDE: nil\n:END:\n')
        self.assertEqual([(h.text, h.path) for h in hs],
                         [('A', []), ('Inside', ['Private']), ('Kept', [])])
        top = notes.parse('/n/b.org', ':PROPERTIES:\n:ROAM_EXCLUDE: t\n'
                          ':END:\n* One\n')
        self.assertEqual([h.text for h in top], ['One'])

    def test_key(self):
        self.assertEqual(self.hs[0].key(), '/n/ockham.org')
        self.assertEqual(self.hs[2].key(),
                         '/n/ockham.org::Personal supposition')

    def test_links(self):
        hs = self.hs
        self.assertEqual(hs[0].link(), '[[id:aaaa-1111][Ockham on '
                         'signification]]')
        self.assertEqual(hs[2].link(), '[[file:/n/ockham.org::*Personal '
                         'supposition][Personal supposition]]')
        top = notes.parse('/n/b.org', '#+title: B\n')[0]
        self.assertEqual(top.link(), '[[file:/n/b.org][B]]')


class TestHelpers(unittest.TestCase):

    def test_fold(self):
        self.assertEqual(notes.fold('Galerías ÑANDÚ'), 'galerias nandu')
        self.assertEqual(notes.fold('Ockham’s'), 'ockhams')
        self.assertEqual(notes.plain('ockhams razor: a'), 'ockhams razor a')

    def test_elisp_string(self):
        self.assertEqual(notes._elisp_string('"/a/b.org"'), '/a/b.org')
        self.assertEqual(notes._elisp_string(r'"/a/\"q\".org"'),
                         '/a/"q".org')
        self.assertEqual(notes._elisp_string(None), '')

    def test_parse_query(self):
        self.assertEqual(notes.parse_query('Rosa #Latin  #'),
                         (['rosa'], ['latin']))

    def test_clean_headline(self):
        self.assertEqual(notes.clean_headline('DONE Fix it [50%] :a:b:'),
                         ('Fix it', ['a', 'b']))
        # (TODO sin más no es una palabra clave aquí: es el texto)
        self.assertEqual(notes.clean_headline('TODOs of the week'),
                         ('TODOs of the week', []))


class TestIndex(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = os.path.join(self.tmp.name, 'roam')
        self.a = write(self.folder, 'ockham.org', NOTE)
        self.b = write(self.folder, 'sub/rosa.org',
                       '#+title: Rosa rosae\n#+filetags: :latin:\n'
                       '* Declension\n* Rosa in Spanish\n')
        write(self.folder, '.git/x.org', '* Hidden supposition\n')
        write(self.folder, 'notes.txt', '* Not org\n')

    def tearDown(self):
        self.tmp.cleanup()

    def test_folder(self):
        index = notes.Index(self.folder)
        self.assertEqual(sorted(index.files()), sorted([self.a, self.b]))
        self.assertEqual(index.source, 'folder')

    def test_database(self):
        db = os.path.join(self.tmp.name, 'org-roam.db')
        # (un archivo fuera de la carpeta no cuenta)
        make_database(db, [self.a, '/elsewhere/x.org'])
        index = notes.Index(self.folder, db)
        self.assertEqual(index.files(), [self.a])
        self.assertEqual(index.source, 'database')

    def test_bad_database_falls_back(self):
        db = write(self.tmp.name, 'broken.db', 'not sqlite')
        index = notes.Index(self.folder, db)
        self.assertEqual(len(index.files()), 2)
        self.assertEqual(index.source, 'folder')

    def test_search(self):
        index = notes.Index(self.folder)
        found = index.search('supposition')
        # (el encabezado exacto primero, luego los que empiezan así)
        self.assertEqual([h.text for h in found],
                         ['Supposition', 'Simple supposition',
                          'Personal supposition'])

    def test_search_words_in_path(self):
        index = notes.Index(self.folder)
        found = index.search('rosa declension')
        self.assertEqual([h.text for h in found], ['Declension'])

    def test_search_accents_and_tags(self):
        index = notes.Index(self.folder)
        self.assertEqual([h.text for h in index.search('galerias')],
                         ['Galerías Condes'])
        # (los que empiezan por «rosa», el más corto primero; luego el
        # que solo la tiene en el título de su archivo)
        self.assertEqual([h.text for h in index.search('rosa #latin')],
                         ['Rosa rosae', 'Rosa in Spanish', 'Declension'])
        self.assertEqual(index.search('#rare')[0].text, 'Simple supposition')
        self.assertEqual(index.search('supposition #nothing'), [])
        self.assertEqual(index.search('  '), [])

    def test_aliases_and_punctuation(self):
        write(self.folder, 'c.org', ':PROPERTIES:\n:ROAM_ALIASES: Occam\n'
              ':END:\n#+title: Ockham\'s Razor\n')
        index = notes.Index(self.folder)
        found = index.search("ockham's razor")
        self.assertEqual(found[0].text, "Ockham's Razor")
        self.assertTrue(notes.exact(found[0], 'ockhams razor'))
        self.assertEqual(index.search('occam')[0].text, "Ockham's Razor")
        self.assertTrue(notes.exact(index.search('occam')[0], 'Occam'))

    def test_uses_break_ties(self):
        index = notes.Index(self.folder)
        first = index.search('suppos')
        self.assertEqual(first[1].text, 'Simple supposition')
        used = {first[2].key(): 3}
        self.assertEqual(index.search('suppos', uses=used)[1].text,
                         'Personal supposition')

    def test_find_and_counts(self):
        index = notes.Index(self.folder)
        index.refresh()
        self.assertEqual(index.counts(), (2, 7))
        h = index.find(self.a + '::Galerías Condes')
        self.assertEqual(h.line, 17)
        self.assertEqual(index.find(self.a).level, 0)
        self.assertIsNone(index.find(self.a + '::Gone'))
        self.assertIsNone(index.find('/nowhere.org'))

    def test_most(self):
        index = notes.Index(self.folder)
        self.assertEqual(len(index.search('supposition', most=2)), 2)

    def test_changes_are_seen(self):
        index = notes.Index(self.folder)
        self.assertEqual(index.search('lemma'), [])
        write(self.folder, 'sub/rosa.org', '#+title: Rosa\n* Lemma\n')
        # (otra fecha, aunque el reloj del disco sea grueso)
        later = time.time() + 10
        os.utime(self.b, (later, later))
        index.refresh(force=True)
        self.assertEqual([h.text for h in index.search('lemma')], ['Lemma'])
        os.remove(self.a)
        index.refresh(force=True)
        self.assertEqual(index.search('supposition'), [])

    def test_unchanged_files_are_kept(self):
        index = notes.Index(self.folder)
        index.refresh()
        first = index._files[self.a][1]
        index.refresh(force=True)
        self.assertIs(index._files[self.a][1], first)

    def test_exact(self):
        index = notes.Index(self.folder)
        found = index.search('supposition')
        self.assertTrue(notes.exact(found[0], 'Supposition #logic'))
        self.assertFalse(notes.exact(found[1], 'supposition'))


if __name__ == '__main__':
    unittest.main()
