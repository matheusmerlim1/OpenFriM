"""Regressões de QA na fonte: todo .py compila sem aviso (ex.: '\\w' solto em docstring, 22/dez)."""
from __future__ import annotations

import pathlib
import warnings

RAIZ = pathlib.Path(__file__).resolve().parents[1]


def test_fontes_compilam_sem_aviso_de_escape():
    ruins = []
    for p in sorted(RAIZ.glob("*/**/*.py")) + sorted(RAIZ.glob("*.py")):
        if any(parte.startswith(".") for parte in p.parts) or "docs" in p.parts:
            continue
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            compile(p.read_text(encoding="utf-8"), str(p), "exec")
        ruins += [f"{p.name}: {x.message}" for x in w]
    assert not ruins, ruins
