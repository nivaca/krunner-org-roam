Free software used by krunner-org-roam
======================================

*(Español: [TERCEROS_es.md](TERCEROS_es.md))*

krunner-org-roam is free software, under the GNU General Public License,
version 3 or later (GPL-3.0-or-later).  It uses the free software listed
here: the libraries it imports, the programs it runs or reads, and the
interfaces it follows.  No code of these projects was copied into it.
Licences are given as SPDX identifiers.  All of them allow their use by a
program under the GPL 3.

Libraries
---------

- **Python** and its standard library, with **Tkinter** (for the
  settings app) — Python Software Foundation;
  <https://www.python.org>; PSF-2.0.  Tkinter uses **Tcl/Tk**
  (<https://www.tcl-lang.org>; TCL).
- **dbus-python** — the freedesktop.org D-Bus project;
  <https://gitlab.freedesktop.org/dbus/dbus-python>; MIT.  The runner
  speaks with KRunner through it.
- **PyGObject** — the GNOME project;
  <https://gitlab.gnome.org/GNOME/pygobject>; LGPL-2.1-or-later.  Only
  its GLib main loop is used, for D-Bus.

Programs and formats
--------------------

- **org-roam** — Jethro Kuan and its contributors;
  <https://github.com/org-roam/org-roam>; GPL-3.0-or-later.  Its code was
  not copied, and only its behaviour was followed.  The runner reads the
  table `files` of org-roam's SQLite database, to know which notes are
  indexed.  It reads `ROAM_ALIASES` as org-roam does (words, or several in
  double quotes) and leaves out what has `ROAM_EXCLUDE`, as org-roam does.
  It makes new notes by calling org-roam's own functions
  (`org-roam-capture-`, `org-roam-node-create`) in the running Emacs.
- **Org mode** — Carsten Dominik, Bastien Guerry, Ihor Radchenko and its
  contributors; <https://orgmode.org>; GPL-3.0-or-later.  The runner
  parses the Org syntax of the notes (headlines, tags, TODO keywords,
  priorities, property drawers, links) with its own small parser, and
  calls Org's functions in Emacs to unfold a headline
  (`org-fold-show-context`, `org-reveal`, `org-fold-show-entry`).
- **GNU Emacs** — the Free Software Foundation;
  <https://www.gnu.org/software/emacs/>; GPL-3.0-or-later.  Notes are
  opened with `emacsclient`, or in a new Emacs.
- **KRunner** — KDE; <https://invent.kde.org/frameworks/krunner>; LGPL.
  The runner implements KRunner's D-Bus interface `org.kde.krunner1`,
  and the settings app reads Plasma's colours and font from
  `kdeglobals`.

My own projects
---------------

The installer, the test runner (`tools/test.py`) and the release tools
(`packaging/build-rpm.sh`, `tools/release.py`, `tools/sign_release.py`,
`tools/zenodo.py`) come from my earlier runners, krunner-py-wk and
krunner-py-words, under the same licence.
