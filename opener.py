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

import shlex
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


def capture_eval(title: str = '') -> str:
    """What makes a new note titled TITLE: org-roam's capture, with its
    templates, as org-roam-node-find does for a title it does not know.
    It runs from a timer, so that emacsclient does not wait for the
    capture (which may ask for a template).  Without TITLE, Emacs asks for
    it first, in that timer; C-g there cancels the note."""
    if title.strip():
        name = _elisp(title)
    else:
        # Sin título, lo pide el minibúfer.  En un temporizador C-g no
        # sirve (inhibit-quit es t), y Emacs 31 bloquea el marco («Frame
        # is locked») al entrar al minibúfer fuera de una orden: las dos
        # cosas se apagan solo para esta pregunta.  C-g da nil: sin nota
        name = ('(condition-case nil\n'
                '                 (let ((inhibit-quit nil)\n'
                '                       (multiple-terminals-merge-keyboards t))\n'
                '                   (read-string "Title of the new note: "))\n'
                '               (quit nil))')
    return f"""(progn
  {_RAISE}
  (run-at-time 0 nil
    (lambda ()
      (let ((title {name}))
        (when (and title (not (string-blank-p title)))
          (require 'org-roam)
          (org-roam-capture-
           :node (org-roam-node-create :title title)
           :props '(:finalize find-file))))))
  t)"""


def editor_command(editor: str, file: str, line: int) -> list[str]:
    """The command of EDITOR (a command line with {file} and {line};
    without {file}, the file goes at the end)."""
    args = shlex.split(editor)
    if not any('{file}' in a for a in args):
        args.append('{file}')
    return [a.replace('{file}', file).replace('{line}', str(line))
            for a in args]


def _emacs(form: str, fallback: list[str]) -> None:
    """FORM evaluated by the Emacs that runs, or else FALLBACK (a new
    Emacs) started."""
    # (emacsclient falla si no hay un servidor de Emacs corriendo)
    try:
        done = subprocess.run(['emacsclient', '-n', '-r', '--eval', form],
                              stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=15)
        if done.returncode == 0:
            return
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        subprocess.Popen(fallback, start_new_session=True)
    except OSError as e:
        print(f'krunner-org-roam: emacs: {e}', file=sys.stderr)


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
    """A new org-roam note titled TITLE (or the title Emacs asks for), by
    the capture of org-roam (in Emacs, whatever the editor of the
    settings: the capture is org-roam's)."""
    form = capture_eval(title)
    _later(lambda: _emacs(form, ['emacs', '--eval', form]))
