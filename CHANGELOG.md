# Changelog

All notable changes to krunner-org-roam. The releases, with their files,
are on [GitHub](https://github.com/nivaca/krunner-org-roam/releases).

## Unreleased

- The Zenodo deposit holds the source of the tag as a `.zip`
  (`krunner-org-roam-VERSION-source.zip`, made by `git archive`), with its
  signature, a signed `SHA256SUMS` and the public key; before, it was a
  `.tar.gz`. `dist/` no longer keeps a copy of it: the ZIP of the release,
  kept there, has the same files. `tools/zenodo.py` still takes a deposit
  with a `.tar.gz`, as older drafts have.

## 1.1.1 — 2026-12-08

- "New org-roam note" is offered from the first letter of the keyword
  (`org !`, `org !n`, `org !ne`), so that other KRunner plugins, such as
  file search, do not take the first row while it is typed; this only
  when the keyword begins with a sign, as `!new` does.

## 1.1 — 2026-12-08

- `org !new` makes a new note without searching: its only match opens a
  new Emacs frame with `org-roam-node-find`, which asks for the note;
  `org !new TITLE` has the title already typed there. The keyword (`!new` as usual) is a
  setting, beside the prefix in the settings app (`new_keyword` in
  `settings.ini`), and works even when the new note at the end of the
  results is turned off.
- "New note: WORDS", at the end of the results, also opens
  `org-roam-node-find` in a new frame, with the words already typed,
  instead of starting org-roam's capture from a timer.
- Closing or cancelling that frame no longer opens Emacs again a few
  seconds later. The runner took any error of `emacsclient` (and an Emacs
  busy with a question) for a missing Emacs server, and started a new
  Emacs with the same command; now it looks for the server's socket, and
  starts an Emacs of its own only when there is none.

## 1.0.1 — 2026-12-08

- The release script (`tools/release.py`) makes the tag with
  nicolasvaughan@proton.me, the address of the signing key, as the
  tagger's, so that GitHub shows the tag as verified; the commits keep
  their own address.
- The licence is in `LICENSE` (it was `LICENCE.txt`).
- `docs/THIRD-PARTY.md` and `docs/TERCEROS_es.md` list the free software
  the runner uses, with its authors and licences.
- The README gives the DOI of the releases on Zenodo.

## 1.0 — 2026-12-08

- First version: the headlines of org-roam notes in KRunner (KDE
  Plasma 6). After the prefix `org`, some words give the headlines and
  the titles of the notes that have them, in the headline itself or above
  it, without regard to case, accents or apostrophes; `#tag` keeps the
  notes and headlines with that tag, inherited ones included. Aliases
  (`ROAM_ALIASES`) are searched too, and `ROAM_EXCLUDE` is honoured.
- The notes opened from KRunner come first among equal results, and the
  prefix alone shows the last ones opened.
- The last result offers a new note with what was typed, made by
  org-roam's capture in Emacs.
- The notes are the files listed in org-roam's database, inside the notes
  folder; without a database, every `.org` file of the folder. The
  headlines are read from the files, and a file is read again only when
  it changes.
- Enter opens the note in Emacs at the headline, unfolded (by
  `emacsclient`, or in a new Emacs); another editor can be set, with
  `{file}` and `{line}`. The actions copy an Org link to the headline (by
  ID when it has one) and open the settings.
- A settings app ("org-roam in KRunner" in the application menu, `org ?`,
  or `python3 settings_dialog.py`) for the prefix, the notes folder, the
  database, the number of results, the editor and the new note, kept in
  `~/.config/krunner-org-roam/settings.ini`. It shows how many notes and
  headlines they find, has a trial search that opens the results, and
  can forget the history; it takes Plasma's colours and font.
- `install.py` and `uninstall.py`, and tests that run in parallel
  (`tools/test.py`).
- A signed RPM, built on Copr (nivaca/krunner-org-roam) before the
  release on GitHub, with a ZIP of the source, the signatures, and the
  public key; the source is deposited on Zenodo.
