# krunner-org-roam: the headlines of org-roam notes in KRunner.
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License as published by the
# Free Software Foundation, either version 3 of the License, or (at your
# option) any later version. This program is distributed WITHOUT ANY
# WARRANTY; see the LICENSE file, or <https://www.gnu.org/licenses/>.
#
# Build with packaging/build-rpm.sh, which makes the source tarball. The
# version of the program is this spec's Version (tools/release.py reads it).

Name:           krunner-org-roam
Version:        1.1.1
Release:        1%{?dist}
Summary:        The headlines of org-roam notes in KRunner

License:        GPL-3.0-or-later
URL:            https://github.com/nivaca/krunner-org-roam
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch

BuildRequires:  python3-devel
BuildRequires:  desktop-file-utils
# For %check, which runs the tests with the runner's D-Bus modules.
BuildRequires:  python3-dbus
BuildRequires:  python3-gobject-base

Requires:       python3 >= 3.14
Requires:       python3-dbus
Requires:       python3-gobject-base
# The settings window is Tk.
Requires:       python3-tkinter
# Notes open in Emacs, unless another editor is set.
Recommends:     emacs

%description
A runner for KRunner (KDE Plasma 6) that searches the headlines and titles
of org-roam notes as you type: "org supposition" gives every headline that
has the word, with the note and the headlines above it, and "#tag" keeps
the tagged ones. The notes are those in org-roam's database (or every Org
file of a folder). Enter opens the note in Emacs at the headline; the
actions copy an Org link to it and open the settings, and a new note can
be made with org-roam's capture.

%prep
%autosetup -n %{name}-%{version}

%build
# Nothing to build: the program is Python.

%install
# The runner's modules (not install.py and uninstall.py, which write the
# same files as this package, for the user, from a checkout).
install -d %{buildroot}%{_datadir}/%{name}
for f in history.py krunner_org_roam.py notes.py opener.py \
         runner_settings.py settings_dialog.py; do
    install -pm 0644 "$f" %{buildroot}%{_datadir}/%{name}/
done
%py_byte_compile %{python3} %{buildroot}%{_datadir}/%{name}

subst() {
    sed -e 's|@VERSION@|%{version}|' -e 's|@PYTHON@|%{python3}|' \
        -e 's|@DATADIR@|%{_datadir}/%{name}|' "$1"
}
install -d %{buildroot}%{_datadir}/krunner/dbusplugins \
    %{buildroot}%{_datadir}/dbus-1/services
subst packaging/org-roam.desktop.in \
    > %{buildroot}%{_datadir}/krunner/dbusplugins/org-roam.desktop
subst packaging/io.github.nivaca.OrgRoamKRunner.service.in \
    > %{buildroot}%{_datadir}/dbus-1/services/io.github.nivaca.OrgRoamKRunner.service
subst packaging/krunner-org-roam-settings.desktop.in \
    > krunner-org-roam-settings.desktop
desktop-file-install --dir=%{buildroot}%{_datadir}/applications \
    krunner-org-roam-settings.desktop

%check
desktop-file-validate \
    %{buildroot}%{_datadir}/applications/krunner-org-roam-settings.desktop
! grep -rl '@[A-Z_]*@' %{buildroot}%{_datadir}/krunner \
    %{buildroot}%{_datadir}/dbus-1 %{buildroot}%{_datadir}/applications
# The tests of the program, in parallel (each file in a process of its
# own; the release tools' tests need git, and stay out).
%{python3} tools/test.py test_notes test_runner test_settings test_history
# The installed runner loads (with D-Bus) and finds a headline in a note
# made here, with no settings of the builder's.
export HOME="$PWD/check-home" XDG_CONFIG_HOME= XDG_STATE_HOME=
mkdir -p "$HOME/roamnotes"
printf '#+title: Ockham\n* Supposition\n' > "$HOME/roamnotes/a.org"
cd %{buildroot}%{_datadir}/%{name}
%{python3} -c '
import krunner_org_roam
found = krunner_org_roam.Runner().Match("org suppos")
assert found[0][1] == "Supposition", found
'
cd -

%files
%license LICENSE
%doc README.md
%{_datadir}/%{name}/
%{_datadir}/krunner/dbusplugins/org-roam.desktop
%{_datadir}/dbus-1/services/io.github.nivaca.OrgRoamKRunner.service
%{_datadir}/applications/krunner-org-roam-settings.desktop

%changelog
* Tue Dec 08 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.1.1-1
- "New org-roam note" from the first letter of the keyword (org !, org !n...)

* Tue Dec 08 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.1-1
- org !new [TITLE]: a new note without searching, by org-roam-node-find in a new
  Emacs frame; the keyword is a setting

* Tue Dec 08 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.0.1-1
- The licence in LICENSE; the list of third-party software; the DOI in the
  README; the tag signed with the key's address as the tagger's

* Tue Dec 08 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.0-1
- First package: the runner, started by D-Bus, for every user; its
  settings app in the application menu
