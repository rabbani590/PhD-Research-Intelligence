"""Command groups added since version 2. Each module here defines register(group, cmd, A).

group(name, text) starts a command group, cmd(g, name, text, fn, *args) adds a command, A(*flags, **kw) is one argument.
fn receives the parsed arguments and returns a JSON-safe value, or raises PhdriError. Import heavy packages inside fn.
"""
from __future__ import annotations

import importlib
import pkgutil


def register_all(group, cmd, A) -> None:
    for m in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        importlib.import_module(f"{__name__}.{m.name}").register(group, cmd, A)
