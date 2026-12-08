# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENCE.txt file for details.
"""Pruebas de history.py, con una carpeta de estado temporal."""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import history  # noqa: E402


class TestHistory(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.dict(os.environ,
                                  {'XDG_STATE_HOME': self.tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_path(self):
        self.assertEqual(history.path(), os.path.join(
            self.tmp.name, 'krunner-org-roam', 'history.json'))

    def test_record(self):
        history.record('a', now=10)
        history.record('b', now=20)
        history.record('a', now=30)
        data = history.load()
        self.assertEqual(history.uses(data), {'a': 2, 'b': 1})
        self.assertEqual(history.recent(data), ['a', 'b'])

    def test_most(self):
        with mock.patch.object(history, 'MOST', 3):
            for i in range(5):
                history.record(str(i), now=i)
        # (se olvidan las más viejas)
        self.assertEqual(sorted(history.load()), ['2', '3', '4'])

    def test_broken_file(self):
        os.makedirs(os.path.dirname(history.path()))
        with open(history.path(), 'w') as f:
            f.write('{"a": [1, 2], "b": "bad", "c": [1]}')
        self.assertEqual(history.load(), {'a': [1, 2.0]})
        with open(history.path(), 'w') as f:
            f.write('not json')
        self.assertEqual(history.load(), {})

    def test_clear(self):
        history.record('a')
        history.clear()
        self.assertEqual(history.load(), {})
        history.clear()                 # (sin archivo, nada pasa)


if __name__ == '__main__':
    unittest.main()
