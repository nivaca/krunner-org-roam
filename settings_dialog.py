#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENCE.txt file for details.
"""Los ajustes del runner de org-roam, en una ventana pequeña:

    python3 settings_dialog.py

El prefijo de una búsqueda (rn rosa), la carpeta de las notas, la base de
datos de org-roam (o ninguna, y entonces se lee la carpeta entera), cuántos
resultados mostrar y la orden que abre una nota.  Se guardan en
runner_settings.path(), y el runner los ve en la consulta siguiente.  La
ventana toma los colores y la letra de Plasma (kdeglobals), si los hay.
"""

import argparse
import configparser
import os
import sys
import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk

import runner_settings
from runner_settings import MOST_RESULTS, RunnerSettings, good_prefix

if sys.version_info < (3, 14):
    sys.exit('krunner-org-roam needs Python 3.14 or later.')


def kde_colors() -> dict[str, str]:
    """Plasma's colours, as #rrggbb: window, text, muted, field, button,
    selection (an empty dict if kdeglobals has none)."""
    base = os.environ.get('XDG_CONFIG_HOME') or \
        os.path.expanduser('~/.config')
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.optionxform = str            # (las claves llevan mayúsculas)
    try:
        parser.read(os.path.join(base, 'kdeglobals'), encoding='utf-8')
    except (configparser.Error, UnicodeDecodeError):
        return {}

    def colour(section, key):
        try:
            r, g, b = (int(x) for x in parser[section][key].split(',')[:3])
        except (KeyError, ValueError):
            return None
        return f'#{r:02x}{g:02x}{b:02x}'

    found = {'window': colour('Colors:Window', 'BackgroundNormal'),
             'text': colour('Colors:Window', 'ForegroundNormal'),
             'muted': colour('Colors:Window', 'ForegroundInactive'),
             'field': colour('Colors:View', 'BackgroundNormal'),
             'button': colour('Colors:Button', 'BackgroundNormal'),
             'selection': colour('Colors:Selection', 'BackgroundNormal')}
    # (sin fondo ni texto no hay tema que valga)
    if not found['window'] or not found['text']:
        return {}
    return {k: v for k, v in found.items() if v}


def kde_font() -> tuple[str, int] | None:
    """Plasma's font (family, size), from kdeglobals' [General] font."""
    base = os.environ.get('XDG_CONFIG_HOME') or \
        os.path.expanduser('~/.config')
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read(os.path.join(base, 'kdeglobals'), encoding='utf-8')
        family, size = parser['General']['font'].split(',')[:2]
        return family, round(float(size))
    except (configparser.Error, UnicodeDecodeError, KeyError, ValueError):
        return None


class Dialog:

    def __init__(self, root: tk.Tk):
        self.root = root
        saved = runner_settings.load()
        self._look()

        root.title('Settings of org-roam in KRunner')
        frame = ttk.Frame(root, padding=16)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(1, weight=1)

        def label(row, text):
            ttk.Label(frame, text=text).grid(row=row, column=0, sticky='w',
                                             padx=(0, 12), pady=4)

        def muted(row, text):
            ttk.Label(frame, style='Muted.TLabel', justify='left',
                      text=text).grid(row=row, column=1, columnspan=2,
                                      sticky='w', pady=(0, 6))

        # El prefijo
        label(0, 'Prefix')
        self.prefix = tk.StringVar(value=saved.prefix)
        ttk.Entry(frame, textvariable=self.prefix, width=8).grid(
            row=0, column=1, sticky='w', pady=4)
        # La carpeta de las notas
        label(1, 'Notes folder')
        self.folder = tk.StringVar(value=saved.folder)
        ttk.Entry(frame, textvariable=self.folder, width=40).grid(
            row=1, column=1, sticky='we', pady=4)
        ttk.Button(frame, text='Browse…', command=self._pick_folder).grid(
            row=1, column=2, padx=(6, 0), pady=4)
        # La base de datos
        label(2, 'org-roam database')
        self.database = tk.StringVar(value=saved.database)
        ttk.Entry(frame, textvariable=self.database, width=40).grid(
            row=2, column=1, sticky='we', pady=4)
        ttk.Button(frame, text='Browse…', command=self._pick_database).grid(
            row=2, column=2, padx=(6, 0), pady=4)
        muted(3, 'The notes it lists are searched (those in the folder).\n'
                 'Empty, or not found: every .org file of the folder.\n'
                 f'Usually {runner_settings.DATABASE}')
        # Cuántos resultados
        label(4, 'Results, at most')
        self.results = tk.IntVar(value=saved.results)
        ttk.Spinbox(frame, from_=1, to=MOST_RESULTS, width=5,
                    textvariable=self.results).grid(row=4, column=1,
                                                    sticky='w', pady=4)
        # El editor
        label(5, 'Open with')
        self.editor = tk.StringVar(value=saved.editor)
        ttk.Entry(frame, textvariable=self.editor, width=40).grid(
            row=5, column=1, columnspan=2, sticky='we', pady=4)
        muted(6, 'Empty: Emacs (the one running, or a new one).\n'
                 'Or a command, with {file} and {line}: kate -l {line} {file}')
        self.note = ttk.Label(frame, style='Muted.TLabel', justify='left')
        self.note.grid(row=7, column=0, columnspan=3, sticky='w',
                       pady=(12, 0))
        self.prefix.trace_add('write', lambda *_: self._show_note())
        self._show_note()
        buttons = ttk.Frame(frame, padding=(0, 16, 0, 0))
        buttons.grid(row=8, column=0, columnspan=3, sticky='we')
        save = ttk.Button(buttons, text='Save', command=self.save)
        save.pack(side='right')
        ttk.Button(buttons, text='Cancel',
                   command=root.destroy).pack(side='right', padx=(0, 6))
        root.bind('<Return>', lambda e: self.save())
        root.bind('<Escape>', lambda e: root.destroy())
        save.focus_set()
        root.resizable(False, False)
        self._to_front()

    def _to_front(self):
        """Brings the window to the front: started from the runner (in
        the background), KWin would put it behind the others."""
        root = self.root
        root.lift()
        root.attributes('-topmost', True)
        root.after(300, lambda: root.attributes('-topmost', False))
        root.after(50, root.focus_force)

    def _pick_folder(self):
        chosen = filedialog.askdirectory(
            parent=self.root, mustexist=True,
            initialdir=os.path.expanduser(self.folder.get() or '~'))
        if chosen:
            self.folder.set(_tilde(chosen))

    def _pick_database(self):
        current = os.path.expanduser(self.database.get()
                                     or runner_settings.DATABASE)
        chosen = filedialog.askopenfilename(
            parent=self.root, initialdir=os.path.dirname(current),
            filetypes=[('SQLite database', '*.db'), ('All files', '*')])
        if chosen:
            self.database.set(_tilde(chosen))

    def _show_note(self):
        """How to search, with the prefix being typed."""
        prefix = good_prefix(self.prefix.get())
        if prefix is None:
            text = 'The prefix is a word, without spaces.'
        else:
            text = (f'In KRunner, type: {prefix} WORDS, or {prefix} WORDS '
                    '#tag for the notes with that tag.\n'
                    'Changes are seen at the next search.')
        self.note.config(text=text)

    def _look(self):
        """Plasma's colours and font, if kdeglobals has them."""
        style = ttk.Style(self.root)
        style.theme_use('clam')
        found = kde_font()
        if found:
            for name in ('TkDefaultFont', 'TkTextFont', 'TkMenuFont'):
                try:
                    font.nametofont(name).configure(family=found[0],
                                                    size=found[1])
                except tk.TclError:
                    pass
        c = kde_colors()
        if not c:
            style.configure('Muted.TLabel', foreground='#666666')
            return
        window, text = c['window'], c['text']
        field = c.get('field', window)
        button = c.get('button', window)
        selection = c.get('selection', '#3080aa')
        self.root.configure(background=window)
        style.configure('.', background=window, foreground=text,
                        fieldbackground=field, bordercolor=button,
                        lightcolor=button, darkcolor=button,
                        insertcolor=text, selectbackground=selection)
        style.configure('TButton', background=button)
        style.map('TButton', background=[('active', selection)])
        style.configure('TEntry', fieldbackground=field, foreground=text)
        style.configure('TSpinbox', fieldbackground=field, foreground=text,
                        arrowcolor=text, background=button)
        style.configure('Muted.TLabel', foreground=c.get('muted', text))

    def chosen(self) -> RunnerSettings:
        try:
            results = min(max(int(self.results.get()), 1), MOST_RESULTS)
        except (tk.TclError, ValueError):
            results = runner_settings.RESULTS
        return RunnerSettings(
            prefix=good_prefix(self.prefix.get()) or runner_settings.PREFIX,
            folder=self.folder.get().strip() or runner_settings.FOLDER,
            database=self.database.get().strip(),
            results=results,
            editor=self.editor.get().strip())

    def save(self):
        if good_prefix(self.prefix.get()) is None:
            messagebox.showerror(parent=self.root, message=(
                'The prefix is a word, without spaces.'))
            return
        folder = os.path.expanduser(self.folder.get().strip()
                                    or runner_settings.FOLDER)
        if not os.path.isdir(folder):
            messagebox.showerror(parent=self.root, message=(
                f'There is no folder {folder}.'))
            return
        try:
            runner_settings.save(self.chosen())
        except OSError as e:
            messagebox.showerror(parent=self.root, message=(
                f'Cannot save the settings: {e.strerror}'))
            return
        self.root.destroy()


def _tilde(path: str) -> str:
    """PATH with the home folder as ~ (shorter, and the same on every
    machine)."""
    home = os.path.expanduser('~')
    if path == home or path.startswith(home + os.sep):
        return '~' + path[len(home):]
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='The settings of org-roam in KRunner.')
    parser.parse_args(argv)
    root = tk.Tk(className='krunner-org-roam')
    Dialog(root)
    root.mainloop()


if __name__ == '__main__':
    main()
