#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENCE.txt file for details.
"""Quita el runner de org-roam para el usuario actual: los tres archivos
que escribió install.py y el runner que esté corriendo; luego KRunner se
reinicia.

    python3 uninstall.py

(Es lo mismo que python3 install.py --uninstall.  Esta carpeta, las notas
y los ajustes quedan como están.)
"""

import install

if __name__ == '__main__':
    install.main(['--uninstall'])
