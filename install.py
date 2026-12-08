#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENCE.txt file for details.
"""Instala (o, con --uninstall, quita) el runner de org-roam para el
usuario actual:

    ~/.local/share/krunner/dbusplugins/org-roam.desktop    avisa a KRunner
    ~/.local/share/dbus-1/services/SERVICE.service          lo arranca
    ~/.local/share/applications/krunner-org-roam-settings.desktop
                                            los ajustes, en el menú

    python3 install.py [--uninstall]

(uninstall.py es lo mismo que --uninstall.)  Después se reinicia KRunner,
que vuelve a arrancar cuando se le llama.
"""

import argparse
import os
import signal
import subprocess
import sys

from krunner_org_roam import HERE, PATH, PREFIX, SERVICE, VERSION

DATA = os.environ.get('XDG_DATA_HOME') or \
    os.path.expanduser('~/.local/share')
PLUGIN = os.path.join(DATA, 'krunner', 'dbusplugins', 'org-roam.desktop')
STARTER = os.path.join(DATA, 'dbus-1', 'services', SERVICE + '.service')
MENU = os.path.join(DATA, 'applications',
                    'krunner-org-roam-settings.desktop')
PROGRAM = 'krunner_org_roam.py'

DESKTOP = f"""[Desktop Entry]
Name=org-roam
Comment=The headlines of your org-roam notes: {PREFIX} WORDS, or {PREFIX} WORDS #tag
Icon=emacs
Type=Service
X-KDE-PluginInfo-Author=Nicolas Vaughan
X-KDE-PluginInfo-Email=nicolasvaughan@proton.me
X-KDE-PluginInfo-Name=org-roam
X-KDE-PluginInfo-Version={VERSION}
X-KDE-PluginInfo-License=GPL-3.0-or-later
X-KDE-PluginInfo-EnabledByDefault=true
X-Plasma-API=DBus
X-Plasma-API-Minimum-Version=2.0
X-Plasma-DBusRunner-Service={SERVICE}
X-Plasma-DBusRunner-Path={PATH}
X-Plasma-Runner-Min-Letter-Count=3
"""


def exec_arg(arg: str) -> str:
    """ARG quoted for an Exec line, as the desktop entry specification asks
    (in double quotes, which D-Bus's .service files take as well)."""
    if arg and not any(c in arg for c in ' \t\n"\'\\><~|&;$*?#()`'):
        return arg
    for c in '\\"`$':
        arg = arg.replace(c, '\\' + c)
    return f'"{arg}"'


def command(program: str) -> str:
    """La línea de comandos que corre PROGRAM (de esta carpeta), para una
    línea Exec."""
    return ' '.join(exec_arg(a) for a in (sys.executable,
                                          os.path.join(HERE, program)))


def menu() -> str:
    return ('[Desktop Entry]\nType=Application\n'
            'Name=org-roam in KRunner\n'
            'Name[es]=org-roam en KRunner\n'
            'Comment=Settings of the org-roam runner, with a trial search\n'
            'Comment[es]=Ajustes del lanzador de org-roam, con una búsqueda '
            'de prueba\n'
            f'Exec={command("settings_dialog.py")}\n'
            'Icon=emacs\n'
            'Categories=Settings;Utility;\n'
            'Keywords=org-roam;org;notes;krunner;emacs;\n')


def service() -> str:
    return (f'[D-BUS Service]\nName={SERVICE}\n'
            f'Exec={command(PROGRAM)}\n')


def stop_runner() -> None:
    """Detiene el runner si está corriendo: los procesos de Python cuyo
    programa es krunner_org_roam.py (no un editor o una consola que solo
    lo nombran)."""
    program = os.path.realpath(os.path.join(HERE, PROGRAM))
    for pid in os.listdir('/proc'):
        if not pid.isdigit():
            continue
        try:
            with open(f'/proc/{pid}/cmdline', 'rb') as f:
                argv = f.read().split(b'\0')
        except OSError:
            continue
        if len(argv) < 2 or b'python' not in os.path.basename(argv[0]):
            continue
        script = argv[1].decode(errors='replace')
        if os.path.realpath(script) == program:
            try:
                os.kill(int(pid), signal.SIGTERM)
            except OSError:
                pass


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Install the org-roam runner for KRunner.')
    parser.add_argument('--uninstall', action='store_true',
                        help='remove the runner')
    args = parser.parse_args(argv)
    if args.uninstall:
        for path in (PLUGIN, STARTER, MENU):
            if os.path.exists(path):
                os.remove(path)
                print(f'Removed {path}')
    else:
        for path, text in ((PLUGIN, DESKTOP), (STARTER, service()),
                           (MENU, menu())):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
            print(f'Wrote {path}')
    #  (D-Bus reads its .service files again: it does not watch a folder
    #  made after the session started)
    subprocess.run(['busctl', '--user', 'call', 'org.freedesktop.DBus',
                    '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                    'ReloadConfig'], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # (el menú de aplicaciones ve la entrada de los ajustes enseguida)
    subprocess.run(['kbuildsycoca6'], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # (un runner que ya corre seguiría con sus archivos viejos)
    stop_runner()
    subprocess.run(['kquitapp6', 'krunner'], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('KRunner restarted.')


if __name__ == '__main__':
    main()
