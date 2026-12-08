# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENSE file for details.
"""Pruebas de runner_settings.py, con una carpeta de ajustes temporal."""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import runner_settings  # noqa: E402
from runner_settings import RunnerSettings  # noqa: E402


class TestSettings(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        patcher = mock.patch.dict(os.environ,
                                  {'XDG_CONFIG_HOME': self.tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def write(self, text):
        os.makedirs(os.path.dirname(runner_settings.path()), exist_ok=True)
        with open(runner_settings.path(), 'w', encoding='utf-8') as f:
            f.write(text)

    def test_path(self):
        self.assertEqual(runner_settings.path(), os.path.join(
            self.tmp.name, 'krunner-org-roam', 'settings.ini'))

    def test_usual(self):
        self.assertEqual(runner_settings.load(), RunnerSettings())
        self.assertEqual(RunnerSettings().database, '~/.emacs.d/org-roam.db')

    def test_round_trip(self):
        s = RunnerSettings('roam', '~/notes', '', 30,
                           'kate -l {line} {file}', False)
        runner_settings.save(s)
        self.assertEqual(runner_settings.load(), s)

    def test_bad_values(self):
        self.write('[runner]\nprefix = two words\nresults = many\n'
                   'folder =\n')
        s = runner_settings.load()
        self.assertEqual(s.prefix, 'org')
        self.assertEqual(s.results, 12)
        self.assertEqual(s.folder, '~/roamnotes')

    def test_new_keyword(self):
        self.assertEqual(runner_settings.load().new_keyword, '!new')
        runner_settings.save(RunnerSettings(new_keyword='+new'))
        self.assertEqual(runner_settings.load().new_keyword, '+new')
        # (una palabra; si no, la habitual)
        for bad in ('two words', '', '   '):
            self.write(f'[runner]\nnew_keyword = {bad}\n')
            self.assertEqual(runner_settings.load().new_keyword, '!new')

    def test_new_note_flag(self):
        self.write('[runner]\nnew_note = off\n')
        self.assertFalse(runner_settings.load().new_note)
        self.write('[runner]\nnew_note = maybe\n')
        self.assertTrue(runner_settings.load().new_note)

    def test_limits(self):
        self.write('[runner]\nresults = 500\n')
        self.assertEqual(runner_settings.load().results,
                         runner_settings.MOST_RESULTS)
        self.write('[runner]\nresults = -3\n')
        self.assertEqual(runner_settings.load().results, 1)

    def test_broken_file(self):
        self.write('this is not an ini file\n')
        self.assertEqual(runner_settings.load(), RunnerSettings())

    def test_percent_is_kept(self):
        # (sin interpolación: un % en la orden no rompe nada)
        s = RunnerSettings(editor='gedit +%{line} {file}')
        runner_settings.save(s)
        self.assertEqual(runner_settings.load().editor, s.editor)

    def test_good_prefix(self):
        self.assertEqual(runner_settings.good_prefix(' rn '), 'rn')
        self.assertIsNone(runner_settings.good_prefix('a b'))
        self.assertIsNone(runner_settings.good_prefix(''))


if __name__ == '__main__':
    unittest.main()
