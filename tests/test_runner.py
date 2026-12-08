# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENCE.txt file for details.
"""Pruebas del runner (sin bus de D-Bus: el objeto no se exporta) y de
install.py (sin escribir en la carpeta personal)."""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import install  # noqa: E402
import krunner_org_roam as kr  # noqa: E402
import notes  # noqa: E402
import runner_settings  # noqa: E402


class TestHelpers(unittest.TestCase):

    def test_strip_prefix(self):
        self.assertEqual(kr.strip_prefix('rn rosa'), 'rosa')
        self.assertEqual(kr.strip_prefix('RN Rosa #x'), 'Rosa #x')
        self.assertIsNone(kr.strip_prefix('rnrosa'))
        self.assertIsNone(kr.strip_prefix('rosa'))
        self.assertEqual(kr.strip_prefix('roam x', 'roam'), 'x')

    def test_asks_settings(self):
        self.assertTrue(kr.asks_settings(' ? '))
        self.assertTrue(kr.asks_settings('Settings'))
        self.assertFalse(kr.asks_settings('set'))

    def test_subtext(self):
        hs = notes.parse('/n/o.org', '#+title: T\n#+filetags: :a:\n'
                         '* One\n** Two :b:\n')
        self.assertEqual(kr.subtext(hs[0]), 'o.org   :a:')
        self.assertEqual(kr.subtext(hs[2]), 'T › One   :a:b:')

    def test_editor_command(self):
        self.assertEqual(kr.editor_command('kate -l {line} {file}',
                                           '/n/a b.org', 7),
                         ['kate', '-l', '7', '/n/a b.org'])
        # (sin {file}, el archivo va al final)
        self.assertEqual(kr.editor_command('gedit', '/n/a.org', 3),
                         ['gedit', '/n/a.org'])

    def test_emacs_eval_quotes(self):
        text = kr.emacs_eval('/n/say "hi"\\.org', 12)
        self.assertIn('(find-file "/n/say \\"hi\\"\\\\.org")', text)
        self.assertIn('(forward-line 11)', text)
        self.assertEqual(text.count('('), text.count(')'))


class TestRunner(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.dict(os.environ,
                                  {'XDG_CONFIG_HOME': self.tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.folder = os.path.join(self.tmp.name, 'roam')
        os.makedirs(self.folder)
        self.file = os.path.join(self.folder, 'a.org')
        with open(self.file, 'w', encoding='utf-8') as f:
            f.write(':PROPERTIES:\n:ID: x-1\n:END:\n#+title: Ockham\n'
                    '* Supposition\n* Signification\n')
        runner_settings.save(runner_settings.RunnerSettings(
            folder=self.folder, database=''))
        self.runner = kr.Runner()

    def test_not_ours(self):
        self.assertEqual(self.runner.Match('ockham'), [])
        self.assertEqual(self.runner.Match('rn '), [])

    def test_match(self):
        found = self.runner.Match('rn suppos')
        self.assertEqual(len(found), 1)
        key, text, _, kind, relevance, props = found[0]
        self.assertEqual(text, 'Supposition')
        self.assertEqual(kind, kr.POSSIBLE)
        self.assertEqual(props['subtext'], 'Ockham')
        self.assertEqual(self.runner.found[key].line, 5)
        self.assertEqual(self.runner.Match('rn supposition')[0][3], kr.EXACT)

    def test_settings_match(self):
        found = self.runner.Match('rn ?')
        self.assertEqual(found[0][0], 'settings')
        with mock.patch.object(self.runner, 'open_settings') as opened:
            self.runner.Run('settings', '')
        opened.assert_called_once()

    def test_no_notes(self):
        runner_settings.save(runner_settings.RunnerSettings(
            folder=os.path.join(self.tmp.name, 'none'), database=''))
        found = self.runner.Match('rn rosa')
        self.assertEqual(found[0][0], 'settings')
        self.assertIn('No org-roam notes', found[0][1])

    def test_new_folder_is_seen(self):
        other = os.path.join(self.tmp.name, 'other')
        os.makedirs(other)
        with open(os.path.join(other, 'b.org'), 'w') as f:
            f.write('* Rosa\n')
        runner_settings.save(runner_settings.RunnerSettings(
            folder=other, database=''))
        self.assertEqual(self.runner.Match('rn rosa')[0][1], 'Rosa')

    def test_run(self):
        key = self.runner.Match('rn ockham')[0][0]
        with mock.patch.object(kr, 'copy_text') as copy:
            self.runner.Run(key, 'copy')
        copy.assert_called_once_with('[[id:x-1][Ockham]]')
        with mock.patch.object(kr, 'open_note') as opened:
            self.runner.Run(key, '')
        opened.assert_called_once_with(self.file, 1, '')
        # (una clave vieja no hace nada)
        with mock.patch.object(kr, 'open_note') as opened:
            self.runner.Run('99', '')
        opened.assert_not_called()


class TestOpenNote(unittest.TestCase):

    def run_note(self, editor, client_status=0):
        """open_note, with its thread run at once and nothing started."""
        done = mock.Mock(returncode=client_status)
        with mock.patch.object(kr.threading, 'Thread') as thread, \
                mock.patch.object(kr.subprocess, 'run',
                                  return_value=done) as run, \
                mock.patch.object(kr.subprocess, 'Popen') as popen:
            kr.open_note('/n/a.org', 4, editor)
            thread.call_args.kwargs['target']()
        return run, popen

    def test_emacsclient(self):
        run, popen = self.run_note('')
        self.assertEqual(run.call_args.args[0][:4],
                         ['emacsclient', '-n', '-r', '--eval'])
        popen.assert_not_called()

    def test_new_emacs_without_server(self):
        _, popen = self.run_note('', client_status=1)
        self.assertEqual(popen.call_args.args[0], ['emacs', '+4', '/n/a.org'])

    def test_other_editor(self):
        run, popen = self.run_note('kate -l {line}')
        run.assert_not_called()
        self.assertEqual(popen.call_args.args[0],
                         ['kate', '-l', '4', '/n/a.org'])


class TestInstall(unittest.TestCase):

    def test_exec_arg(self):
        self.assertEqual(install.exec_arg('/usr/bin/python3'),
                         '/usr/bin/python3')
        self.assertEqual(install.exec_arg('/a b/$x'), '"/a b/\\$x"')

    def test_files(self):
        self.assertIn(f'Name={kr.SERVICE}', install.service())
        self.assertIn('krunner_org_roam.py', install.service())
        self.assertIn('settings_dialog.py', install.menu())
        self.assertIn(f'X-Plasma-DBusRunner-Service={kr.SERVICE}',
                      install.DESKTOP)


if __name__ == '__main__':
    unittest.main()
