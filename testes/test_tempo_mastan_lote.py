"""Rodada 31 de tempo — montar_mastan com os nós dos trechos das barras feitos juntos (mastan._nos_adiados: a mesma
conta xi + di + (xj + dj − xi − di)·(c / L) em numpy, termo a termo, e o para_mastan em colunas) e a grade direta em
_cortes quando a carga distribuída cobre a barra inteira (de 0 a L: nenhum corte a mais). Andaime de 5 170 barras
(23 460 elementos): ~0,196 → ~0,159 s por montagem. A malha inteira (nós, barras, seções, cargas, vínculos, mapa)
é a mesma da montagem de antes (mastan.EM_LOTE = False) bit a bit, sinal do zero e tipos incluídos."""
import dataclasses
import struct

import numpy as np
import pytest

from nucleo.sap import mastan as MA
from nucleo.sap.mastan import montar_mastan
from testes import bateria_sap_modelos as BS
from testes import modelos_grandes as MG


def _bits(v):
    """Forma comparável bit a bit (floats pelo binário, arrays pelos bytes, dataclasses campo a campo)."""
    if isinstance(v, bool) or v is None or isinstance(v, (int, str)):
        return (type(v).__name__, v)
    if isinstance(v, (float, np.floating)):
        return (type(v).__name__, struct.pack("<d", float(v)))
    if isinstance(v, np.ndarray):
        return ("nd", v.dtype.str, v.shape, v.tobytes())
    if dataclasses.is_dataclass(v):
        return (type(v).__name__, tuple((f.name, _bits(getattr(v, f.name))) for f in dataclasses.fields(v)))
    if isinstance(v, dict):
        return ("dict", tuple((_bits(k), _bits(x)) for k, x in v.items()))
    if isinstance(v, (list, tuple, set, frozenset)):
        return (type(v).__name__, tuple(_bits(x) for x in (sorted(v) if isinstance(v, (set, frozenset)) else v)))
    return (type(v).__name__, repr(v))


MODELOS = [
    ("andaime", lambda: MG.andaime_grande(3, 1, 2, 1)),
    ("andaime_cabos", lambda: MG.andaime_grande(2, 1, 2, 1, cabos=True)),
    ("andaime_solto", lambda: MG.andaime_solto(3, 1, 2, 1)),
    ("andaime_malhas", lambda: MG.andaime_malhas(2, 2, 1, 1)),
    ("portico", lambda: MG.portico(2)),
    ("portico_misto", lambda: MG.portico_misto()),
    ("portico_misto_casca", lambda: MG.portico_misto(casca=True)),
    ("viga", BS.viga), ("portico_plano", BS.portico_plano), ("portico_espacial", BS.portico_espacial),
    ("trelica_u", BS.trelica_u), ("trelica_l", BS.trelica_l), ("portico_tubos", BS.portico_tubos),
    ("releases_mola", lambda: BS.releases(mola=True)), ("inclinada", BS.inclinada),
    ("apoio_elastico", BS.apoio_elastico), ("combinacao", BS.combinacao),
]


@pytest.mark.parametrize("nome,fazer", MODELOS, ids=[n for n, _ in MODELOS])
def test_malha_igual_a_de_antes(nome, fazer, monkeypatch):
    m = fazer()
    for combo in list(m.combos)[:3]:
        for trecho in (500.0, 1700.0):
            reg_novo, reg_antes = {}, {}
            novo = montar_mastan(m, combo, trecho_max=trecho, registro=reg_novo)
            monkeypatch.setattr(MA, "EM_LOTE", False)
            antes = montar_mastan(m, combo, trecho_max=trecho, registro=reg_antes)
            monkeypatch.setattr(MA, "EM_LOTE", True)
            assert all(n is not None for n in novo[0].nos)
            assert _bits(novo) == _bits(antes), (nome, combo, trecho)
            assert _bits(reg_novo) == _bits(reg_antes)


def test_atalhos_usados_no_andaime(monkeypatch):
    """O andaime (carga distribuída de 0 a L em toda barra) passa pelos dois atalhos."""
    m = MG.andaime_grande(3, 1, 2, 1)
    chamadas = []
    orig = MA._nos_adiados
    monkeypatch.setattr(MA, "_nos_adiados", lambda nos, ad, desl: (chamadas.append(len(ad)), orig(nos, ad, desl)))
    mod, mapa = montar_mastan(m, next(iter(m.combos)))
    assert chamadas and chamadas[0] > len(m.barras)
    b = next(iter(m.barras))
    cortes = MA._cortes(m.barras[b], b, 2000.0, 500.0, {b: [(None, [(0.0, 2000.0, 1.0, 1.0)])]}, {}, {}, {})
    assert cortes == [0.0, 500.0, 1000.0, 1500.0, 2000.0, []]
    parcial = MA._cortes(m.barras[b], b, 2000.0, 500.0, {b: [(None, [(0.0, 700.0, 1.0, 1.0)])]}, {}, {}, {})
    assert parcial == [0.0, 500.0, 700.0, 1000.0, 1500.0, 2000.0, []]
