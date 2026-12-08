# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENSE file for details.
"""Pruebas del runner (sin bus de D-Bus: el objeto no se exporta) y de
install.py (sin escribir en la carpeta personal)."""

import os
import socket
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import history  # noqa: E402
import install  # noqa: E402
import krunner_org_roam as kr  # noqa: E402
import notes  # noqa: E402
import opener  # noqa: E402
import runner_settings  # noqa: E402


class TestHelpers(unittest.TestCase):

    def test_strip_prefix(self):
        self.assertEqual(kr.strip_prefix('org rosa'), 'rosa')
        self.assertEqual(kr.strip_prefix('ORG Rosa #x'), 'Rosa #x')
        self.assertIsNone(kr.strip_prefix('orgrosa'))
        self.assertIsNone(kr.strip_prefix('rosa'))
        self.assertEqual(kr.strip_prefix('roam x', 'roam'), 'x')
        # (el prefijo solo: las últimas notas)
        self.assertEqual(kr.strip_prefix('org'), '')
        self.assertEqual(kr.strip_prefix('Org '), '')

    def test_asks_settings(self):
        self.assertTrue(kr.asks_settings(' ? '))
        self.assertTrue(kr.asks_settings('Settings'))
        self.assertFalse(kr.asks_settings('set'))

    def test_subtext(self):
        hs = notes.parse('/n/o.org', '#+title: T\n#+filetags: :a:\n'
                         '* One\n** Two :b:\n')
        self.assertEqual(kr.subtext(hs[0]), 'o.org   :a:')
        self.assertEqual(kr.subtext(hs[2]), 'T › One   :a:b:')

    def test_new_title(self):
        self.assertEqual(kr.new_title(' Big  idea #draft '), 'Big idea')
        self.assertEqual(kr.new_title('#draft'), '')

    def test_editor_command(self):
        self.assertEqual(opener.editor_command('kate -l {line} {file}',
                                           '/n/a b.org', 7),
                         ['kate', '-l', '7', '/n/a b.org'])
        # (sin {file}, el archivo va al final)
        self.assertEqual(opener.editor_command('gedit', '/n/a.org', 3),
                         ['gedit', '/n/a.org'])

    def test_emacs_eval_quotes(self):
        text = opener.emacs_eval('/n/say "hi"\\.org', 12)
        self.assertIn('(find-file "/n/say \\"hi\\"\\\\.org")', text)
        self.assertIn('(forward-line 11)', text)
        self.assertEqual(text.count('('), text.count(')'))

    def test_node_find_eval(self):
        self.assertEqual(opener.node_find_eval(''),
                         "(progn (require 'org-roam) (org-roam-node-find nil nil))")
        # (con título, ya escrito en la pregunta, entre comillas de Lisp)
        self.assertEqual(opener.node_find_eval(' A "quoted" title '),
                         "(progn (require 'org-roam) "
                         '(org-roam-node-find nil "A \\"quoted\\" title"))')

    def test_asks_new(self):
        self.assertEqual(kr.asks_new('!new', '!new'), '')
        self.assertEqual(kr.asks_new('  !NEW  ', '!new'), '')
        self.assertEqual(kr.asks_new('!new Ockham on #supposition', '!new'),
                         'Ockham on #supposition')
        self.assertEqual(kr.asks_new('+n Big idea', '+n'), 'Big idea')
        self.assertIsNone(kr.asks_new('!newer idea', '!new'))
        self.assertIsNone(kr.asks_new('idea !new', '!new'))

    def test_asks_new_while_typing(self):
        # (mientras se escribe la palabra, ya se ofrece la nota nueva)
        for typed in ('!', '!n', '!NE', ' !ne '):
            self.assertEqual(kr.asks_new(typed, '!new'), '', typed)
        # Con algo después es una búsqueda, y sin signo no vale a medias
        self.assertIsNone(kr.asks_new('!ne idea', '!new'))
        self.assertIsNone(kr.asks_new('!x', '!new'))
        self.assertIsNone(kr.asks_new('n', 'new'))
        self.assertIsNone(kr.asks_new('ne', 'new'))
        self.assertEqual(kr.asks_new('new', 'new'), '')


class TestRunner(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.dict(os.environ,
                                  {'XDG_CONFIG_HOME': self.tmp.name,
                                   'XDG_STATE_HOME': self.tmp.name})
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
        # (sin historial, el prefijo solo no da nada)
        self.assertEqual(self.runner.Match('org '), [])

    def test_match(self):
        found = self.runner.Match('org suppos')
        # (la nota y, al final, la nota nueva)
        self.assertEqual(len(found), 2)
        self.assertEqual(found[1][0], 'new')
        key, text, _, kind, relevance, props = found[0]
        self.assertEqual(text, 'Supposition')
        self.assertEqual(kind, kr.POSSIBLE)
        self.assertEqual(props['subtext'], 'Ockham')
        self.assertEqual(self.runner.found[key].line, 5)
        self.assertEqual(self.runner.Match('org supposition')[0][3], kr.EXACT)
        # (una nota con ese título ya está: no se ofrece otra)
        self.assertEqual(len(self.runner.Match('org supposition')), 1)

    def test_new_note(self):
        found = self.runner.Match('org Big idea #draft')
        self.assertEqual(found[-1][:2], ('new', 'New note: Big idea'))
        with mock.patch.object(opener, 'new_note') as made:
            self.runner.Run('new', '')
        made.assert_called_once_with('Big idea')
        runner_settings.save(runner_settings.RunnerSettings(
            folder=self.folder, database='', new_note=False))
        self.assertEqual(self.runner.Match('org Big idea'), [])

    def test_new_keyword(self):
        # org !new: solo la nota nueva, y Emacs pide el título
        found = self.runner.Match('org !new')
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][:2], ('new', 'New org-roam note'))
        self.assertEqual(found[0][3], kr.EXACT)
        with mock.patch.object(opener, 'new_note') as made:
            self.runner.Run('new', '')
        made.assert_called_once_with('')
        # Con título, aunque haya una nota que se llame así
        found = self.runner.Match('org !new Supposition')
        self.assertEqual([m[:2] for m in found],
                         [('new', 'New note: Supposition')])
        with mock.patch.object(opener, 'new_note') as made:
            self.runner.Run('new', '')
        made.assert_called_once_with('Supposition')
        # Aun sin «Offer a new note» en los ajustes
        runner_settings.save(runner_settings.RunnerSettings(
            folder=self.folder, database='', new_note=False))
        self.assertEqual(self.runner.Match('org !new')[0][0], 'new')

    def test_new_keyword_from_settings(self):
        runner_settings.save(runner_settings.RunnerSettings(
            prefix='roam', folder=self.folder, database='',
            new_keyword='+n'))
        self.assertEqual(self.runner.Match('roam +n Idea')[0][:2],
                         ('new', 'New note: Idea'))
        # (la palabra de antes ya no es la de la nota nueva)
        self.assertNotIn(('new', 'New org-roam note'),
                         [m[:2] for m in self.runner.Match('roam !new')])

    def test_no_new_note_after_a_search(self):
        # Una búsqueda deja de ofrecerla: Run no hace nada
        self.runner.Match('org !new Idea')
        self.runner.Match('org supposition')
        with mock.patch.object(opener, 'new_note') as made:
            self.runner.Run('new', '')
        made.assert_not_called()

    def test_recent(self):
        key = self.runner.Match('org signif')[0][0]
        with mock.patch.object(opener, 'open_note'):
            self.runner.Run(key, '')
        found = self.runner.Match('org')
        self.assertEqual([m[1] for m in found], ['Signification'])
        # (lo abierto va primero entre iguales: ambos empiezan por «s»)
        self.assertEqual(self.runner.Match('org s')[0][1], 'Signification')

    def test_settings_match(self):
        found = self.runner.Match('org ?')
        self.assertEqual(found[0][0], 'settings')
        with mock.patch.object(self.runner, 'open_settings') as opened:
            self.runner.Run('settings', '')
        opened.assert_called_once()

    def test_no_notes(self):
        runner_settings.save(runner_settings.RunnerSettings(
            folder=os.path.join(self.tmp.name, 'none'), database=''))
        found = self.runner.Match('org rosa')
        self.assertEqual(found[0][0], 'settings')
        self.assertIn('No org-roam notes', found[0][1])

    def test_new_folder_is_seen(self):
        other = os.path.join(self.tmp.name, 'other')
        os.makedirs(other)
        with open(os.path.join(other, 'b.org'), 'w') as f:
            f.write('* Rosa\n')
        runner_settings.save(runner_settings.RunnerSettings(
            folder=other, database=''))
        self.assertEqual(self.runner.Match('org rosa')[0][1], 'Rosa')

    def test_run(self):
        key = self.runner.Match('org ockham')[0][0]
        with mock.patch.object(kr, 'copy_text') as copy:
            self.runner.Run(key, 'copy')
        copy.assert_called_once_with('[[id:x-1][Ockham]]')
        with mock.patch.object(opener, 'open_note') as opened:
            self.runner.Run(key, '')
        opened.assert_called_once_with(self.file, 1, '')
        self.assertEqual(list(history.load()), [self.file])
        # (una clave vieja no hace nada)
        with mock.patch.object(opener, 'open_note') as opened:
            self.runner.Run('99', '')
        opened.assert_not_called()


class TestOpenNote(unittest.TestCase):

    def started(self, work, server=True, client_status=0):
        """WORK (open_note or new_note) with its thread run at once and
        nothing started: SERVER is whether an Emacs server is there,
        CLIENT_STATUS what emacsclient gives."""
        done = mock.Mock(returncode=client_status)
        with mock.patch.object(opener.threading, 'Thread') as thread, \
                mock.patch.object(opener, '_server', return_value=server), \
                mock.patch.object(opener.subprocess, 'run',
                                  return_value=done) as run, \
                mock.patch.object(opener.subprocess, 'Popen') as popen:
            work()
            thread.call_args.kwargs['target']()
        return run, popen

    def run_note(self, editor, **kw):
        return self.started(lambda: opener.open_note('/n/a.org', 4, editor),
                            **kw)

    def test_emacsclient(self):
        run, popen = self.run_note('')
        self.assertEqual(run.call_args.args[0][:4],
                         ['emacsclient', '-n', '-r', '--eval'])
        popen.assert_not_called()

    def test_new_emacs_without_server(self):
        _, popen = self.run_note('', server=False)
        self.assertEqual(popen.call_args.args[0], ['emacs', '+4', '/n/a.org'])

    def test_a_failed_emacsclient_starts_no_other_emacs(self):
        # Con servidor, un error de emacsclient no abre otro Emacs
        _, popen = self.run_note('', client_status=1)
        popen.assert_not_called()

    def test_new_note_in_a_new_frame(self):
        run, popen = self.started(lambda: opener.new_note('Idea'))
        # (el marco nuevo se lanza y no se espera: cerrarlo no es un error)
        run.assert_not_called()
        self.assertEqual(popen.call_count, 1)
        command = popen.call_args.args[0]
        self.assertEqual(command[:4], ['emacsclient', '-n', '-c', '--eval'])
        self.assertIn('(org-roam-node-find nil "Idea")', command[4])

    def test_new_note_without_server(self):
        _, popen = self.started(lambda: opener.new_note('Idea'),
                                server=False)
        self.assertEqual(popen.call_count, 1)
        self.assertEqual(popen.call_args.args[0][:2], ['emacs', '--eval'])

    def test_server_by_its_socket(self):
        # Un servidor ocupado acepta la conexión igual; uno que no está, no
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'server')
            listening = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            listening.bind(path)
            listening.listen(1)
            self.addCleanup(listening.close)
            with mock.patch.dict(os.environ, {'EMACS_SOCKET_NAME': path}), \
                    mock.patch.object(opener.os.path, 'exists',
                                      return_value=False):
                self.assertTrue(opener._server())
            listening.close()
            with mock.patch.dict(os.environ, {'EMACS_SOCKET_NAME': path}), \
                    mock.patch.object(opener.os.path, 'exists',
                                      return_value=False):
                self.assertFalse(opener._server())

    def test_socket_path(self):
        with mock.patch.dict(os.environ, {'XDG_RUNTIME_DIR': '/run/user/7'},
                             clear=False):
            os.environ.pop('EMACS_SOCKET_NAME', None)
            self.assertEqual(opener._socket(), '/run/user/7/emacs/server')
            os.environ['EMACS_SOCKET_NAME'] = 'other'
            self.assertEqual(opener._socket(), '/run/user/7/emacs/other')
            os.environ['EMACS_SOCKET_NAME'] = '/x/sock'
            self.assertEqual(opener._socket(), '/x/sock')

    def test_other_editor(self):
        run, popen = self.run_note('kate -l {line}')
        run.assert_not_called()
        self.assertEqual(popen.call_args.args[0],
                         ['kate', '-l', '4', '/n/a.org'])


class TestInstall(unittest.TestCase):

    def test_version_is_the_spec(self):
        # (la versión es la del spec, que tools/release.py lee)
        spec = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), 'packaging', 'krunner-org-roam.spec')
        with open(spec, encoding='utf-8') as f:
            version = next(line.split()[1] for line in f
                           if line.startswith('Version:'))
        self.assertEqual(kr.VERSION, version)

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
