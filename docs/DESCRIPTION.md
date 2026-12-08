How krunner-org-roam was made
=============================

krunner-org-roam puts the headlines of org-roam notes in KRunner, the
launcher of KDE Plasma 6: one types `org` and a few words, and the
headlines and titles of the notes that have them appear; Enter opens the
note in Emacs, at that headline.  Nicolas Vaughan made it in December
2026.  It came after three other runners of mine for KRunner (krunner-abbr,
krunner-py-wk and krunner-py-words), and it follows their design.  I keep
some 750 notes in `~/roamnotes`, and org-roam's own search in Emacs finds
them by title only; a headline deep inside a note was found only by a
full-text search, with all its noise.  Here I explain how it was made, in
five stages.

krunner-org-roam is free software, under the GNU General Public License,
version 3 or later.  It is written in Python, which is under the Python
Software Foundation License, and it uses dbus-python (MIT licence) and
PyGObject (LGPL 2.1 or later) to speak with D-Bus, and Tkinter (part of
Python) for its settings window.  It reads the database of org-roam, the
Emacs package of Jethro Kuan (GPL 3 or later), and it asks Emacs and Org
mode (GPL 3 or later) to open the notes, but it takes no code from them:
it only reads the table of files of that database, and sends Emacs a few
lines of Lisp that call Org's own functions.
[THIRD-PARTY.md](THIRD-PARTY.md) lists all of them, with their authors
and licences.  The installer and the test
runner, like the packaging and the release tools, come from my earlier
runners.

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
so that `ockham supp` finds "Supposition" in a note on Ockham.  A word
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
match that opens the settings (`?` after the prefix), the three files that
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

3. A settings app, and a few more things
----------------------------------------

The first prefix was `rn`, short but hard to remember; it became `org`.
Then the settings window grew into a small app.  Its settings did not say
whether they were right: a folder could be mistyped, or the database be
somewhere else, and one learned it only in KRunner, by finding nothing.
Now the app says, as one types, how many notes and headlines the folder
and the database find, and whether they come from the database or from
the folder; and it has a search box that answers as KRunner will, with
the settings not yet saved, and opens the chosen result.  To share that
code, the opening of a note left the runner for a module of its own,
`opener.py`, which knows nothing of D-Bus.

Four smaller things came with it.  org-roam searches the aliases of a
note (`ROAM_ALIASES`) and leaves out what has `ROAM_EXCLUDE`, and the
runner does the same; an excluded headline is still the parent of those
below it.  Apostrophes are ignored, because "Ockham's Razor" was not an
exact match for `ockham razor` or `ockhams razor`, and an exact match is
now compared without punctuation.  The notes opened from KRunner are
counted, in a small file under `~/.local/state`: among equal results the
most used come first, and the prefix alone shows the last ones opened.
And when no note has the name typed, the last result offers to make one,
by org-roam's own capture, so that my templates are used.  Emacs may ask
which template, and emacsclient would wait for the answer, so the capture
ran from a timer, after emacsclient had returned (until stage 5).

Trying it over D-Bus showed a trap of my own making: a runner started by
hand while another held the name waited in D-Bus's queue, silent, and
the queries went to the old one.  Now it asks for the name without a
queue, and stops with a message if the name is taken.

4. Packaging and releases
-------------------------

The release follows that of krunner-py-words.  `packaging/build-rpm.sh`
builds the RPM from the checkout, and signs it with my key;
`tools/release.py` runs the tests, makes the signed RPM and a ZIP of the
source, signs every file (`FILE.asc`, `SHA256SUMS` and its signature) and
checks each signature with only the published key, sends the source RPM
to Copr and waits for it, and only then tags, pushes and publishes on
GitHub; the source goes to Zenodo.  If the Copr build fails, nothing is
published.  The spec's `%check` runs the tests in parallel, with the same
runner as at home, and then makes a note in an empty home folder and asks
the installed runner for it.  Unlike krunner-py-words, the package needs
no other program of mine: Emacs is only recommended, since another editor
can be set.

The version 1.0.1 came the same day, with no change to the program.  The
licence moved to `LICENSE`, the free software the runner uses and what it
follows of org-roam got a list of their own, the README gave the DOI of
the deposit, and the tags began to carry the address of the signing key
as the tagger's, so that GitHub can show them as verified.

5. A keyword for a new note
---------------------------

The version 1.1, the same day, added a way to make a note without
searching.  Until then a new note could be made only at the end of a
search, as its last match, and only when no note had that name.  Now
`org !new` gives a single match, "New org-roam note".  My first try
asked for the title in Emacs' minibuffer, from the same timer that
started the capture, and it locked Emacs: in a timer C-g does nothing,
and Emacs 31 enters a "single-keyboard mode" when the minibuffer opens
outside a command, which left the frame locked ("Frame is locked").  I
reproduced it with a separate Emacs daemon, a frame in a terminal and
stand-ins for org-roam's functions.  Binding `inhibit-quit` and
`multiple-terminals-merge-keyboards` around the question made it work
there, but not in the real window.  So I made it simpler: the runner
opens a new frame (`emacsclient -c`) and calls `org-roam-node-find` in
it, with the title already typed if one follows the keyword.  The
question then belongs to that frame, C-g works as anywhere else, and
org-roam does the rest as usual (it also lets one pick a note that is
already there).  The last match of a search, "New note: WORDS", went the
same way, and the timer is gone.

That worked, but closing the frame without making the note brought the
same question back a few seconds later.  The runner took any error of
emacsclient for a missing Emacs server, and then started an Emacs of
its own with the same command; a frame closed before its question was
answered is such an error, and so is an Emacs that does not answer
because a question is open in another frame (while org-roam-node-find
waits, the server serves no one else).  Now the runner tries the
server's socket instead of asking Emacs anything: the socket accepts a
connection even when Emacs is busy, and only when it is not there does
the runner start an Emacs.  The new frame is started and left alone, as
it may stay open as long as one likes.

While `!new` was being typed, the runner searched for `!`, `!n` and
`!ne` (punctuation does not count in a search, so for "ne"), and other
plugins of KRunner, file search among them, took the first row; the
first try of `org !new` opened a note that had "new" in its title.  So
the match for a new note now shows from the first letter of the keyword,
when nothing follows it.  Only for a keyword that begins with a sign: a
plain word such as `new` would take every search that begins with "n".

After the keyword the rest is the title as it was typed, so `#` is not a tag there,
as it is in a search.  The keyword, `!new` as usual, became a setting,
beside the prefix in the settings app; like the prefix it is one word,
and it is compared without regard to case.  It works even when the new
note at the end of a search is turned off, since asking for it by name
is another thing.

Testing
-------

The program has 101 tests in `tests/`.  They check the parsing of a note
(title, tags, IDs after a planning line, TODO words, links, inherited
tags, aliases, excluded headlines, a note that begins at the second
level), the reading of an org-roam database made for the test (and the
fall back to the folder when it is broken), the order of the results, the
search without accents or apostrophes and with tags, that a changed file
is read again and an unchanged one is not, the history and the order it
gives, the settings file, the matches and actions of the runner without a
D-Bus session (the recent notes, the new note), the commands that open a
note or make one (emacsclient, a new Emacs, another editor), the files of
the installer, that the runner's version is the spec's, and the release
tools (the signatures, checked with a throwaway key, what stays in
`dist/`, and the deposit for Zenodo).  They use notes made for them,
never mine.  `tools/test.py` runs them all at the same time, each file in
a process of its own, in about six seconds, and the RPM runs those of the
program when it is built.

Other things were checked by hand: the runner was started on the session
bus and asked by D-Bus, as KRunner asks, over my 747 notes; the Lisp form
it sends was read back by the running Emacs, with a file name that has
quotes in it; the settings app was drawn on a virtual screen, with a
trial search, to see its colours and its results; and the RPM was built
once, unsigned, to see its `%check` pass.  For `org !new`, a separate
Emacs daemon with stand-ins for org-roam's functions, its frames in a
terminal driven by tmux, showed each way of asking for the title, and
the last one was tried in a real window.  The program has 36 files,
around 6,700 lines; 4,660 of them are Python, 1,670 in the program itself
and the rest in the tests and the release tools.
