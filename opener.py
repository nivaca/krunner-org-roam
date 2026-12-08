# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENSE file for details.
"""Abrir una nota en Emacs (o en otro editor) y crear una nota nueva con
la captura de org-roam.

Con Emacs, todo pasa por emacsclient: el Emacs que está corriendo recibe
una forma de Lisp y la evalúa.  Si no hay ninguno (emacsclient falla), se
arranca un Emacs nuevo.  Todo ocurre en un hilo aparte, para que quien
llama (KRunner, la ventana de ajustes) no espere.  No sabe nada de D-Bus.
"""

from __future__ import annotations

import os
import shlex
import socket
import subprocess
import sys
import threading


def _elisp(text: str) -> str:
    """TEXT as an Emacs Lisp string."""
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"'


#  Trae al frente el marco donde se trabaja (KWin puede no dejarlo)
_RAISE = '(ignore-errors (select-frame-set-input-focus (selected-frame)))'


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
  {_RAISE}
  t)"""


def node_find_eval(title: str = '') -> str:
    """What makes a new note: org-roam-node-find, which asks for the note
    (with TITLE already typed, if there is one) and makes it by org-roam's
    capture when there is no note of that name.  It runs in a frame of its
    own (see new_note)."""
    # Con título, ya escrito en la pregunta (initial-input)
    initial = _elisp(title.strip()) if title.strip() else 'nil'
    return f"(progn (require 'org-roam) (org-roam-node-find nil {initial}))"


def editor_command(editor: str, file: str, line: int) -> list[str]:
    """The command of EDITOR (a command line with {file} and {line};
    without {file}, the file goes at the end)."""
    args = shlex.split(editor)
    if not any('{file}' in a for a in args):
        args.append('{file}')
    return [a.replace('{file}', file).replace('{line}', str(line))
            for a in args]


def _socket() -> str:
    """Where emacsclient looks for the Emacs server, as it does:
    $EMACS_SOCKET_NAME, or "server" in $XDG_RUNTIME_DIR/emacs (or in
    /tmp/emacsUID)."""
    name = os.environ.get('EMACS_SOCKET_NAME') or 'server'
    if os.path.isabs(name):
        return name
    runtime = os.environ.get('XDG_RUNTIME_DIR')
    folder = os.path.join(runtime, 'emacs') if runtime else \
        f'/tmp/emacs{os.getuid()}'
    return os.path.join(folder, name)


def _server() -> bool:
    """Whether an Emacs server is running.  Its socket is tried, without
    asking Emacs anything: a server busy with a question (a note being
    made in another frame) is there all the same, and must not be taken
    for a missing one, which would start a second Emacs."""
    # (un servidor por TCP deja su archivo en ~/.emacs.d/server)
    if os.path.exists(os.path.expanduser('~/.emacs.d/server/server')):
        return True
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.settimeout(1)
    try:
        connection.connect(_socket())
        return True
    except OSError:
        # (no está, o es un socket viejo de un Emacs que ya no corre)
        return False
    finally:
        connection.close()


def _emacs(form: str, fallback: list[str], frame: str = '-r') -> None:
    """FORM evaluated by the Emacs that runs, or else FALLBACK (a new
    Emacs) started.  FRAME is -r (the frame there is) or -c (a new one).
    Only a missing server starts FALLBACK: an error of FORM, or a frame
    closed before it ends, is not taken for one."""
    if not _server():
        try:
            subprocess.Popen(fallback, start_new_session=True)
        except OSError as e:
            print(f'krunner-org-roam: emacs: {e}', file=sys.stderr)
        return
    command = ['emacsclient', '-n', frame, '--eval', form]
    if frame == '-c':
        # A new frame that asks something: started, and left to itself
        # (it may stay open as long as one likes, or be closed)
        try:
            subprocess.Popen(command, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,
                             start_new_session=True)
        except OSError as e:
            print(f'krunner-org-roam: emacsclient: {e}', file=sys.stderr)
        return
    # (abrir una nota en el marco que hay es rápido: se espera, y un error
    # solo se cuenta)
    try:
        done = subprocess.run(command, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=15)
        if done.returncode != 0:
            print('krunner-org-roam: emacsclient failed', file=sys.stderr)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f'krunner-org-roam: emacsclient: {e!r}', file=sys.stderr)


def _later(work) -> None:
    threading.Thread(target=work, daemon=True).start()


def open_note(file: str, line: int, editor: str = '') -> None:
    """Opens FILE at LINE: with EDITOR if there is one; else in the Emacs
    that runs (in its frame, or a new one if it has none), or else in a
    new Emacs."""
    def run():
        if not editor:
            _emacs(emacs_eval(file, line), ['emacs', f'+{line}', file])
            return
        try:
            subprocess.Popen(editor_command(editor, file, line),
                             start_new_session=True)
        except (OSError, ValueError) as e:
            print(f'krunner-org-roam: {editor!r}: {e}', file=sys.stderr)
    _later(run)


def new_note(title: str = '') -> None:
    """A new org-roam note: org-roam-node-find in a new Emacs frame, with
    TITLE already typed (in Emacs, whatever the editor of the settings).
    A frame of its own: there the question belongs to the frame, and
    Emacs 31 does not lock it, as it did with a question asked from a
    timer in the frame that was there."""
    form = node_find_eval(title)
    _later(lambda: _emacs(form, ['emacs', '--eval', form], frame='-c'))
