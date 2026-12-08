# Changelog

All notable changes to krunner-org-roam.

## 1.0 — Unreleased

- First version: the headlines of org-roam notes in KRunner (KDE
  Plasma 6). After the prefix `rn`, some words give the headlines and the
  titles of the notes that have them, in the headline itself or above it,
  without regard to case or accents; `#tag` keeps the notes and headlines
  with that tag, inherited ones included.
- The notes are the files listed in org-roam's database, inside the notes
  folder; without a database, every `.org` file of the folder. The
  headlines are read from the files, and a file is read again only when
  it changes.
- Enter opens the note in Emacs at the headline, unfolded (by
  `emacsclient`, or in a new Emacs); another editor can be set, with
  `{file}` and `{line}`. The actions copy an Org link to the headline (by
  ID when it has one) and open the settings.
- A settings window (`rn ?`, the application menu, or
  `python3 settings_dialog.py`) for the prefix, the notes folder, the
  database, the number of results and the editor, kept in
  `~/.config/krunner-org-roam/settings.ini`; it takes Plasma's colours
  and font.
- `install.py` and `uninstall.py`, and tests that run in parallel
  (`tools/test.py`).
