#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENSE file for details.
"""La aplicación de ajustes del runner de org-roam:

    python3 settings_dialog.py

Arriba, los ajustes: el prefijo de una búsqueda (org rosa), la carpeta de
las notas, la base de datos de org-roam (o ninguna, y entonces se lee la
carpeta entera), cuántos resultados mostrar, la orden que abre una nota y
si se ofrece una nota nueva.  Debajo, cuántas notas y encabezados se
encuentran con ellos, y una búsqueda de prueba, que responde como lo hará
KRunner y abre la nota elegida (doble clic o Enter).  Al final, el
historial de notas abiertas, que se puede borrar.

Se guardan en runner_settings.path(), y el runner los ve en la consulta
siguiente.  La ventana toma los colores y la letra de Plasma
(kdeglobals), si los hay.
"""

import argparse
import configparser
import os
import sys
import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk

import history
import notes
import opener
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

        root.title('org-roam in KRunner')
        frame = ttk.Frame(root, padding=16)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(1, weight=1)
        self.frame = frame

        def label(row, text):
            ttk.Label(frame, text=text).grid(row=row, column=0, sticky='w',
                                             padx=(0, 12), pady=4)

        def muted(row, text):
            ttk.Label(frame, style='Muted.TLabel', justify='left',
                      text=text).grid(row=row, column=1, columnspan=2,
                                      sticky='w', pady=(0, 6))

        # El prefijo, y a su lado la palabra de la nota nueva
        label(0, 'Prefix')
        words = ttk.Frame(frame)
        words.grid(row=0, column=1, columnspan=2, sticky='w', pady=4)
        self.prefix = tk.StringVar(value=saved.prefix)
        ttk.Entry(words, textvariable=self.prefix, width=8).pack(side='left')
        ttk.Label(words, text='New note keyword').pack(side='left',
                                                       padx=(16, 6))
        self.new_keyword = tk.StringVar(value=saved.new_keyword)
        ttk.Entry(words, textvariable=self.new_keyword,
                  width=8).pack(side='left')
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
        # La nota nueva
        self.new_note = tk.BooleanVar(value=saved.new_note)
        ttk.Checkbutton(frame, variable=self.new_note, text=(
            'Offer a new note with what was typed (org-roam-node-find, '
            'in Emacs)')).grid(row=7, column=1, columnspan=2, sticky='w',
                            pady=4)
        self.note = ttk.Label(frame, style='Muted.TLabel', justify='left')
        self.note.grid(row=8, column=0, columnspan=3, sticky='w',
                       pady=(8, 0))
        self.prefix.trace_add('write', lambda *_: self._show_note())
        self.new_keyword.trace_add('write', lambda *_: self._show_note())
        self._show_note()

        # Las notas que se encuentran con estos ajustes
        ttk.Separator(frame).grid(row=9, column=0, columnspan=3,
                                  sticky='we', pady=12)
        label(10, 'Notes')
        self.status = ttk.Label(frame, justify='left')
        self.status.grid(row=10, column=1, columnspan=2, sticky='w')
        # La búsqueda de prueba
        label(11, 'Try a search')
        self.query = tk.StringVar()
        query = ttk.Entry(frame, textvariable=self.query, width=40)
        query.grid(row=11, column=1, columnspan=2, sticky='we', pady=4)
        query.bind('<Down>', lambda e: self._to_results())
        query.bind('<Return>', lambda e: self._open_chosen() or 'break')
        self.tree = ttk.Treeview(frame, columns=('headline', 'where'),
                                 height=8, selectmode='browse',
                                 show='headings')
        self.tree.heading('headline', text='Headline', anchor='w')
        self.tree.heading('where', text='Where', anchor='w')
        self.tree.column('headline', width=300)
        self.tree.column('where', width=260)
        self.tree.grid(row=12, column=0, columnspan=3, sticky='nswe',
                       pady=(4, 0))
        self.tree.bind('<Double-1>', lambda e: self._open_chosen())
        self.tree.bind('<Return>', lambda e: self._open_chosen() or 'break')
        frame.rowconfigure(12, weight=1)
        self.shown: dict[str, notes.Heading] = {}
        # El historial
        label(13, 'History')
        line = ttk.Frame(frame)
        line.grid(row=13, column=1, columnspan=2, sticky='we', pady=4)
        self.remembered = ttk.Label(line)
        self.remembered.pack(side='left')
        ttk.Button(line, text='Forget', command=self._forget).pack(
            side='right')
        self._show_history()

        # (el índice se rehace al cambiar la carpeta o la base)
        self.index: notes.Index | None = None
        self.index_for: tuple[str, str] = ('', '')
        self._pending = None
        for var in (self.folder, self.database, self.query, self.results):
            var.trace_add('write', lambda *_: self._later())
        self._refresh()

        buttons = ttk.Frame(frame, padding=(0, 16, 0, 0))
        buttons.grid(row=14, column=0, columnspan=3, sticky='we')
        save = ttk.Button(buttons, text='Save', command=self.save)
        save.pack(side='right')
        ttk.Button(buttons, text='Cancel',
                   command=root.destroy).pack(side='right', padx=(0, 6))
        root.bind('<Control-s>', lambda e: self.save())
        root.bind('<Escape>', lambda e: root.destroy())
        query.focus_set()
        root.minsize(640, 0)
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

    # ---- las notas y la búsqueda de prueba -------------------------------

    def _later(self):
        """Refreshes a moment after the typing stops."""
        if self._pending is not None:
            self.root.after_cancel(self._pending)
        self._pending = self.root.after(250, self._refresh)

    def _refresh(self):
        """The index of the folder and database typed (made again if they
        changed), what it finds, and the results of the trial search."""
        self._pending = None
        folder = self.folder.get().strip() or runner_settings.FOLDER
        database = self.database.get().strip()
        if self.index is None or self.index_for != (folder, database):
            self.index = notes.Index(folder, database)
            self.index_for = (folder, database)
        try:
            self.index.refresh()
        except Exception as e:          # (una carpeta ilegible, por ejemplo)
            self.status.config(text=f'Cannot read the notes: {e}')
            return
        count, headlines = self.index.counts()
        if not count:
            text = f'No notes in {folder}.'
        else:
            source = ("from org-roam's database" if self.index.source ==
                      'database' else 'every .org file of the folder')
            text = f'{count:,} notes, {headlines:,} headlines ({source}).'
        self.status.config(text=text)
        self._search()

    def _search(self):
        self.tree.delete(*self.tree.get_children())
        self.shown = {}
        query = self.query.get()
        if not query.strip() or self.index is None:
            return
        found = self.index.search(query, self.chosen().results,
                                  history.uses(history.load()))
        for h in found:
            where = ' › '.join([h.title] + h.path) if h.level else \
                os.path.basename(h.file)
            item = self.tree.insert('', 'end', values=(h.text, where))
            self.shown[item] = h
        if found:
            first = self.tree.get_children()[0]
            self.tree.selection_set(first)
            self.tree.focus(first)

    def _to_results(self):
        if self.tree.get_children():
            self.tree.focus_set()
        return 'break'

    def _open_chosen(self):
        """The chosen result opened, as Enter does in KRunner."""
        chosen = self.tree.selection()
        h = self.shown.get(chosen[0]) if chosen else None
        if h is None:
            return
        history.record(h.key())
        opener.open_note(h.file, h.line, self.editor.get().strip())
        self._show_history()

    def _show_history(self):
        n = len(history.load())
        self.remembered.config(text=(
            'No notes opened yet.' if not n else
            f'{n} notes opened from KRunner: the bare prefix shows the '
            'last ones,\nand the most used come first among equals.'))

    def _forget(self):
        if not history.load():
            return
        if messagebox.askyesno(parent=self.root, message=(
                'Forget the notes opened so far?')):
            history.clear()
            self._show_history()

    # ---- ajustes ---------------------------------------------------------

    def _show_note(self):
        """How to search, with the prefix and the keyword being typed."""
        prefix = good_prefix(self.prefix.get())
        keyword = good_prefix(self.new_keyword.get())
        if prefix is None:
            text = 'The prefix is a word, without spaces.'
        elif keyword is None:
            text = 'The new note keyword is a word, without spaces.'
        else:
            text = (f'In KRunner, type: {prefix} WORDS, or {prefix} WORDS '
                    '#tag for the notes with that tag;\n'
                    f'{prefix} alone shows the notes opened last; '
                    f'{prefix} {keyword} [TITLE] makes a new note.\n'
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
        style.configure('TCheckbutton', indicatorbackground=field,
                        indicatorforeground=text)
        style.map('TCheckbutton', background=[('active', window)])
        style.configure('Treeview', background=field, fieldbackground=field,
                        foreground=text)
        style.configure('Treeview.Heading', background=button,
                        foreground=text)
        style.map('Treeview', background=[('selected', selection)])
        style.map('Treeview.Heading', background=[('active', selection)])

    def chosen(self) -> RunnerSettings:
        try:
            results = min(max(int(self.results.get()), 1), MOST_RESULTS)
        except (tk.TclError, ValueError):
            results = runner_settings.RESULTS
        return RunnerSettings(
            prefix=good_prefix(self.prefix.get()) or runner_settings.PREFIX,
            new_keyword=good_prefix(self.new_keyword.get())
            or runner_settings.NEW_KEYWORD,
            folder=self.folder.get().strip() or runner_settings.FOLDER,
            database=self.database.get().strip(),
            results=results,
            editor=self.editor.get().strip(),
            new_note=self.new_note.get())

    def save(self):
        if good_prefix(self.prefix.get()) is None:
            messagebox.showerror(parent=self.root, message=(
                'The prefix is a word, without spaces.'))
            return
        if good_prefix(self.new_keyword.get()) is None:
            messagebox.showerror(parent=self.root, message=(
                'The new note keyword is a word, without spaces.'))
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
        description='The settings of org-roam in KRunner, with a trial '
                    'search.')
    parser.parse_args(argv)
    root = tk.Tk(className='krunner-org-roam')
    Dialog(root)
    root.mainloop()


if __name__ == '__main__':
    main()
