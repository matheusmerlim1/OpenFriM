"""Tempo r62 (2): "NBR 8800 + NBR 14762" e "NBR 14762:2010" com lote (nucleo.normas.lote / kl_global_lote) para as
formas que não são formadas a frio (tubo, I laminado): elas vão só pela NBR 8800 — a mesma razão —, então o lote da
NBR 8800 escolhe a combinação que governa e a norma inteira roda só nela. U, cantoneira e composto continuam pelo
laço. Resultado igual ao de antes (sem lote), com e sem o KL pela flambagem global."""
import pytest

from nucleo import modelador as M
from nucleo.normas import NORMAS, nbr14762 as N
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


def _galpao(tmp_path, norma, kl):
    m = galpao(3, 8, n_combos=5, n_strength=5)
    m.secoes["C150X12.2"] = dict(M.secao_catalogo("C150X12.2", "A36"), SectionName="C150X12.2")
    for f, b in m.barras.items():                    # algumas terças e diagonais em U (formado a frio)
        if b["secao"] in ("W150X22.5", "Pipe65XS") and f % 3 == 0:
            b["secao"] = "C150X12.2"
    m.verificacao = {"Norma": norma, **({"KLGlobal": "Yes"} if kl else {})}
    d = tmp_path / ("kl" if kl else "sem")
    d.mkdir()
    return Projeto.abrir(str(M.escrever_s2k(m, d / "g.$2k")), d / "trab")


@pytest.mark.parametrize("kl", [False, True])
@pytest.mark.parametrize("norma", ["NBR 8800 + NBR 14762", "NBR 14762:2010"])
def test_lote_igual_ao_laco(tmp_path, monkeypatch, norma, kl):
    proj = _galpao(tmp_path, norma, kl)
    formas = []
    prep, raz = NORMAS[norma]["lote"]
    assert prep is N.preparar_lote
    monkeypatch.setitem(NORMAS[norma], "lote", (lambda sec, *a, **k: (formas.append(sec.forma),
                                                                       prep(sec, *a, **k))[1], raz))
    novo = proj.verificar_aisc("1a", motor="interno")
    assert {"Pipe", "I/Wide Flange", "Channel"} <= set(formas)
    monkeypatch.setitem(NORMAS[norma], "lote", (None, None))
    func, n = NORMAS[norma]["func"], []
    monkeypatch.setitem(NORMAS[norma], "func", lambda *a, **k: (n.append(1), func(*a, **k))[1])
    proj.rodadas.clear()
    velho = proj.verificar_aisc("1a", motor="interno", opcoes=None, combos=None, metodo=None,
                                norma=norma)                 # outra chave do cache: calculada de novo
    assert n and novo.keys() == velho.keys() and novo
    for f in velho:
        assert repr(novo[f]) == repr(velho[f]), f
    assert {r["secao"] for r in novo.values()} >= {"C150X12.2", "W310X52", "Pipe80XS"}
    if kl:
        assert sum("kl_global" in (r["detalhes"] or {}) for r in novo.values()) > len(novo) // 4


def test_frio_sem_lote():
    from nucleo.normas.aisc360_16 import Secao
    u = Secao("U", "Channel", d=100.0, bf=50.0, tf=3.0, tw=3.0, A=600.0, Ix=1e6, Iy=1.5e5, J=1800.0, Sx=2e4, Sy=4e3,
              Zx=2.4e4, Zy=8e3)
    assert N.preparar_lote(u, 2e5, 0.3, 250.0, 1000.0, "Normais (γa1 = 1,10)") is None
    tubo = Secao("T", "Pipe", d=88.9, tw=5.0, A=1318.0, Ix=1.1e6, Iy=1.1e6, J=2.2e6, Sx=2.5e4, Sy=2.5e4, Zx=3.4e4,
                 Zy=3.4e4)
    assert N.preparar_lote(tubo, 2e5, 0.3, 250.0, 1000.0, "Normais (γa1 = 1,10)") is not None
