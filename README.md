krunner-org-roam
================

Version 1.0.

The headlines of your [org-roam](https://www.orgroam.com/) notes in
KRunner (KDE Plasma 6): type `rn` and some words, and the headlines that
have them appear, with the titles of the notes.

    rn supposition          headlines and titles with "supposition"
    rn ockham supp          every word, in the headline or above it
    rn rosa #latin          only the notes (or headlines) tagged latin

The search ignores case and accents (`galerias` finds "Galerías"), and
each word may be the beginning of a word or any part of it.  A word that
is not in the headline itself may be in the headlines above it or in the
title of its note: `rn ockham supp` finds the headline "Supposition" of
the note "Ockham on signification".  The headlines that are just the
words come first, then those that begin with them, then the rest.

Under each match KRunner shows where it is (the title of the note and the
headlines above it, or the file name for a note) and its tags, those of
the note (`#+filetags`) and of the headlines above included.

Enter opens the note in Emacs, at that headline, unfolded: in the Emacs
that is running (by `emacsclient`, in its frame, or a new one if it has
none), or else in a new Emacs.  The actions copy an Org link to the
headline (`[[id:…][…]]` if it has an ID, else a link to the file and the
headline) and open the settings.

Which notes
-----------

The notes are those that org-roam has indexed: the runner reads the list
of files from org-roam's database (`~/.emacs.d/org-roam.db` as usual),
the files inside the notes folder (`~/roamnotes` as usual).  Without a
database, or if it cannot be read, it takes every `.org` file of the
folder and its subfolders (not the hidden ones, such as `.git`).

The headlines are read from the files themselves, since org-roam's
database keeps only the headlines that have an ID.  The whole library is
read when the runner starts (747 notes and about 1,400 headlines take
some 40 milliseconds); after that, a file is read again only when it has
changed, and the files are checked at most every two seconds.  A note
saved in Emacs is found at the next search.

Settings
--------

In KRunner, `rn ?` (or `rn settings`) gives a single match, "org-roam
settings", that opens a small window with the settings.  So do
"org-roam in KRunner" in the application menu, the Settings action of
each match, and `python3 settings_dialog.py`:

- the prefix that starts a search (`rn` as usual): a word, without
  spaces;
- the notes folder (`~/roamnotes` as usual);
- org-roam's database (`~/.emacs.d/org-roam.db` as usual); empty, every
  `.org` file of the folder;
- how many results to show, at most (12 as usual);
- the command that opens a note: empty for Emacs, or another one with
  `{file}` and `{line}`, such as `kate -l {line} {file}`.

They are kept in `~/.config/krunner-org-roam/settings.ini`, and seen at
the next search.  The window takes the colours and the font of Plasma.

Installing
----------

It needs Python 3.14 or later, and the D-Bus bindings of Python, which
Fedora KDE usually has already:

    $ sudo dnf install python3-dbus python3-gobject

(and `python3-tkinter` for the settings window).  Then:

    $ python3 install.py

This writes three files, and restarts KRunner:

- `~/.local/share/krunner/dbusplugins/org-roam.desktop`: tells KRunner
  about the runner.  KRunner sends it every query; the runner answers
  only those that start with the prefix.
- `~/.local/share/dbus-1/services/io.github.nivaca.OrgRoamKRunner.service`:
  lets D-Bus start `krunner_org_roam.py` the first time KRunner needs it.
  It stays running, with the headlines in memory, so each query is quick.
- `~/.local/share/applications/krunner-org-roam-settings.desktop`: the
  settings, in the application menu.

`python3 uninstall.py` (or `python3 install.py --uninstall`) removes
them, stops the runner and restarts KRunner; this folder, the notes and
the settings are left as they are.  After changing the program, run
`install.py` again (it also stops the running runner).  The runner can be
turned off in System Settings > Search > KRunner.

How it works
------------

- `krunner_org_roam.py`: the D-Bus runner (the interface
  `org.kde.krunner1`: Actions, Match, Run), and the opening of a note in
  Emacs.
- `notes.py`: which files, the reading of their titles, tags, IDs and
  headlines, and the search; it knows nothing of D-Bus.
- `settings_dialog.py`: the settings window; `runner_settings.py`: the
  file that keeps them.
- `install.py`: the three files above; `uninstall.py` removes them.
- `tests/`: `python3 tools/test.py` runs them, each file in a process of
  its own, all at the same time (they use notes made for them, never
  yours).

To see what it does, stop it (`python3 -c 'import install;
install.stop_runner()'`) and start it by hand, `python3
krunner_org_roam.py`: its errors are written to the terminal.

Licence
-------

GNU General Public License, version 3 or later (see LICENCE.txt).
© 2026 Nicolas Vaughan <nicolasvaughan@proton.me>.
