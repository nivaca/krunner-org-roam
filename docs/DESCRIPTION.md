How krunner-org-roam was made
=============================

krunner-org-roam puts the headlines of org-roam notes in KRunner, the
launcher of KDE Plasma 6: one types `rn` and a few words, and the
headlines and titles of the notes that have them appear; Enter opens the
note in Emacs, at that headline.  Nicolas Vaughan made it in December
2026.  It came after three other runners of mine for KRunner (krunner-abbr,
krunner-py-wk and krunner-py-words), and it follows their design.  I keep
some 750 notes in `~/roamnotes`, and org-roam's own search in Emacs finds
them by title only; a headline deep inside a note was found only by a
full-text search, with all its noise.  Here I explain how it was made, in
two stages.

krunner-org-roam is free software, under the GNU General Public License,
version 3 or later.  It is written in Python, which is under the Python
Software Foundation License, and it uses dbus-python (MIT licence) and
PyGObject (LGPL 2.1 or later) to speak with D-Bus, and Tkinter (part of
Python) for its settings window.  It reads the database of org-roam, the
Emacs package of Jethro Kuan (GPL 3 or later), and it asks Emacs and Org
mode (GPL 3 or later) to open the notes, but it takes no code from them:
it only reads the table of files of that database, and sends Emacs a few
lines of Lisp that call Org's own functions.  The installer and the test
runner come from my earlier runners.

Nicolas Vaughan is Associate Professor of Literature at the School of Arts
and Humanities of the Universidad de los Andes, Bogotá, Colombia.

1. A first version
------------------

The first question was where the headlines are.  org-roam keeps a SQLite
database of its notes, and I expected the headlines to be there.  They
are not, or only some of them: the database has a node for each file and
for each headline that has an ID, and in my notes no headline has one.
Of 2,193 things worth finding (747 titles and about 1,450 headlines), the
database knew only the titles.  So the runner reads the headlines from
the files themselves, and uses the database for what it does know: which
files org-roam has indexed.  Its paths are kept as Emacs prints strings,
in double quotes, so they are unquoted first.  The database is opened
read-only, because Emacs may be writing to it; if it is missing or cannot
be read, the runner takes every `.org` file of the notes folder.

The parser is small, and does only what the search needs.  The preamble
gives the title (`#+title`, or else the file name), the tags of the file
(`#+filetags`) and its ID, from the property drawer at the top.  Each
headline loses its TODO keyword, its priority, its statistics cookies and
its tags, and a link in it is shown by its description.  Its ID is looked
for in the drawer that follows it, after a planning line if there is
one.  Each headline remembers the headlines above it and inherits their
tags and those of the file.  One of my notes begins at the second level,
with no headline of the first; the parser does not assume that levels
go one by one.

Reading the whole library takes about 40 milliseconds, so it is done once
when the runner starts.  After that, each file is read again only when
its date or its size has changed, and the list of files is checked at
most every two seconds; a check of the 747 files takes some 15
milliseconds.  A note saved in Emacs is found at the next search, and
nothing watches the folder.

The search compares the words without case or accents, since many of my
notes are in Spanish ("galerias" finds "Galerías").  Every word must be in
the headline, or in the headlines above it, or in the title of its note,
so that `rn ockham supp` finds "Supposition" in a note on Ockham.  A word
in the headline counts more than one above it, and more if it begins a
word; a headline that is exactly the query, or begins with it, goes
first.  A `#tag` in the query keeps only the headlines that have the tag.

Enter opens the note in Emacs.  `emacsclient +LINE` would leave the
headline folded and the frame behind the others, so the runner sends
instead a short form of Lisp that visits the file, goes to the line,
unfolds the headline with Org's functions and brings the frame to the
front.  With `-r` emacsclient makes a frame when the server has none.
When no Emacs is running, emacsclient fails and a new Emacs is started.
Another editor can be set, as a command line with `{file}` and `{line}`.
The other action copies an Org link to the headline: by ID when it has
one, else to the file and the headline's text.

The rest follows my earlier runners: the D-Bus interface of KRunner, the
match that opens the settings (`rn ?`), the three files that
`install.py` writes, and a settings window in Tkinter, for the prefix,
the folder, the database, the number of results and the editor.

2. The look of the settings window
----------------------------------

The settings windows of krunner-py-wk and krunner-py-words borrow the
dark theme of their programs.  This runner has no program behind it, and
a Tkinter window in its own grey looked out of place on a dark desktop.
So the window reads Plasma's colours and font from `kdeglobals` (those of
the window, the fields, the buttons and the selection) and gives them to
Tkinter's `clam` theme.  Without that file it keeps Tkinter's own.

Testing
-------

The program has 46 tests in `tests/`.  They check the parsing of a note
(title, tags, IDs after a planning line, TODO words, links, inherited
tags, a note that begins at the second level), the reading of an org-roam
database made for the test (and the fall back to the folder when it is
broken), the order of the results, the search without accents and with
tags, that a changed file is read again and an unchanged one is not, the
settings file, the matches and actions of the runner without a D-Bus
session, the commands that open a note (emacsclient, a new Emacs,
another editor), and the files of the installer.  They use notes made for
them, never mine.  `tools/test.py` runs them all at the same time, each
file in a process of its own, in under a second.

Other things were checked by hand: the runner was started on the session
bus and asked by D-Bus, as KRunner asks, over my 747 notes; the Lisp form
it sends was read back by the running Emacs, with a file name that has
quotes in it; and the settings window was drawn on a virtual screen to
see its colours.  The program has 10 Python files, around 1,750 lines.
