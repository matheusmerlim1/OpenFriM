"""Verificações que rodam as combinações que faltam (abraçadeiras e tubos pela EN 12811, fadiga): todas de uma vez
por Projeto.rodar_varias (OpenSees em lote, paralelo) em vez de uma a uma num laço — rodada 3 de tempo, 17/dez:
"Analisar abraçadeiras" do andaime de 17 000 barras e 23 combinações 55,8 → 26,3 s, resultado bit a bit igual.
Conferido por contagem (uma chamada a rodar_varias com todas as combinações) e contra o laço antigo."""
import numpy as np
import pytest

from nucleo import abracadeiras as AB
from nucleo import tubos_en12811 as TE
from nucleo import tubos_soltos as TS
from nucleo.projeto import Projeto
from nucleo.projeto_rodadas import rodar_faltantes
from testes import modelos_grandes as MG


@pytest.fixture
def proj(tmp_path):
    TS.limpar()
    return Projeto(tmp_path / "m.$2k", tmp_path / "t", MG.andaime_solto(3, 1, 2, 3))


def _contar(p, monkeypatch):
    n = {"varias": [], "rodar": 0}
    rv, rd = p.rodar_varias, p.rodar

    def varias(cs, *a, **k):
        n["varias"].append(list(cs))
        return rv(cs, *a, **k)

    def rodar(*a, **k):
        n["rodar"] += 1
        return rd(*a, **k)
    monkeypatch.setattr(p, "rodar_varias", varias)
    monkeypatch.setattr(p, "rodar", rodar)
    return n


def _igual(a, b):
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_igual(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(_igual(x, y) for x, y in zip(a, b))
    if isinstance(a, np.ndarray):
        return np.array_equal(a, b)
    return a == b


def test_abracadeiras_rodam_as_combinacoes_de_uma_vez(proj, tmp_path, monkeypatch):
    combos = list(proj.combos)
    ref = Projeto(tmp_path / "r.$2k", tmp_path / "tr", proj.sap)
    for c in combos:                                   # o laço antigo: uma rodada por vez
        ref.rodar(c, "1a", "interno")
    antigo = AB.verificar(ref, combos)
    n = _contar(proj, monkeypatch)
    novo = AB.verificar(proj, combos)
    assert n["varias"] == [combos]                     # uma chamada, todas as combinações
    assert n["rodar"] == len(combos)                   # rodar_varias (interno 1ª ordem, em sequência) chama rodar
    assert _igual(novo, antigo)                        # bit a bit (razões, Ed, tubos EN 12811)
    n["varias"].clear()
    AB.verificar(proj, combos)                         # já rodadas: nada a rodar
    assert n["varias"] == []


def test_tubos_en_e_faltantes(proj, monkeypatch):
    combos = list(proj.combos)
    proj.rodar(combos[0], "1a", "interno")
    n = _contar(proj, monkeypatch)
    TE.verificar(proj, combos)
    assert n["varias"] == [combos[1:]]                 # só as que faltam


def test_erro_da_primeira_combinacao_que_falha_sobe(proj, monkeypatch):
    combos = list(proj.combos)
    erro = RuntimeError("falhou")
    monkeypatch.setattr(proj, "rodar_varias", lambda cs, *a, **k: [None, erro, RuntimeError("outra")])
    with pytest.raises(RuntimeError, match="falhou"):
        rodar_faltantes(proj, combos, "1a", "interno")
