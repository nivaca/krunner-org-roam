# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# This file is part of krunner-org-roam. See the LICENCE.txt file for details.
"""Las notas abiertas desde KRunner: cuántas veces y cuándo, en
~/.local/state/krunner-org-roam/history.json

    {"/home/x/roamnotes/a.org::Supposition": [3, 1765200000.0], ...}

Cada clave es Heading.key() (el archivo y el texto del encabezado, no su
línea).  Sirve para dos cosas: entre resultados iguales van primero los
más usados, y el prefijo solo («org ») muestra los últimos abiertos.  Se
guardan a lo sumo MOST entradas; se olvidan primero las más viejas.
"""

from __future__ import annotations

import json
import os
import time

#  Cuántas notas se recuerdan
MOST = 200


def path() -> str:
    """Where the history is kept (XDG_STATE_HOME is honoured)."""
    base = os.environ.get('XDG_STATE_HOME') or \
        os.path.expanduser('~/.local/state')
    return os.path.join(base, 'krunner-org-roam', 'history.json')


def load() -> dict[str, list]:
    """key -> [times opened, when last]; {} if there is none, or if it
    cannot be read."""
    try:
        with open(path(), encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    # (solo las entradas bien formadas)
    return {k: [int(v[0]), float(v[1])] for k, v in data.items()
            if isinstance(v, list) and len(v) == 2
            and all(isinstance(x, (int, float)) for x in v)}


def save(data: dict[str, list]) -> None:
    os.makedirs(os.path.dirname(path()), exist_ok=True)
    tmp = path() + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=0)
    os.replace(tmp, path())


def record(key: str, now: float | None = None) -> None:
    """KEY was opened now (errors of the disk are ignored: the history
    is only a help)."""
    data = load()
    count = data.get(key, [0, 0.0])[0]
    data[key] = [count + 1, time.time() if now is None else now]
    if len(data) > MOST:
        newest = sorted(data.items(), key=lambda kv: kv[1][1])[-MOST:]
        data = dict(newest)
    try:
        save(data)
    except OSError:
        pass


def uses(data: dict[str, list]) -> dict[str, int]:
    """key -> times opened."""
    return {k: v[0] for k, v in data.items()}


def recent(data: dict[str, list]) -> list[str]:
    """The keys, the last opened first."""
    return [k for k, _ in sorted(data.items(), key=lambda kv: -kv[1][1])]


def clear() -> None:
    try:
        os.remove(path())
    except FileNotFoundError:
        pass
