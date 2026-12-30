"""Tempo r63 (3): figuras matplotlib da memória guardadas (nucleo/memoria_calculo/figura_guardada) — planta e croquis
dos chumbadores e desenho das seções: o mesmo conteúdo não vai de novo ao matplotlib, na mesma sessão nem (com o
cache da memória ativo) noutra; os mesmos bytes; conteúdo, idioma ou código do desenho diferentes desenham de novo."""
import sys

import pytest

from nucleo import cache_disco as CD
from nucleo import idioma
from nucleo import modelador as M
from nucleo.memoria_calculo import figura_guardada as FG
from nucleo.memoria_calculo import secao_chumbador_fig as F
from nucleo.memoria_calculo import secao_memoria as SM, secao_props as SP
from testes.test_chumbadores_figuras import projeto


@pytest.fixture(scope="module")
def caso(tmp_path_factory):
    from nucleo import chumbadores as CH, chumbadores_combos as CC, chumbadores_croqui as CQ
    p = projeto(tmp_path_factory.mktemp("galpao"))
    res = CH.resultados(p, CC.rodadas(p, [p.rodar("C1", "1a", "interno")]))
    return p, res, CQ.configuracoes(res)


def _contar(monkeypatch, mod, nome):
    feitos = []
    orig = getattr(mod, nome)
    monkeypatch.setattr(mod, nome, lambda *a: (feitos.append(1), orig(*a))[1])
    return feitos


def test_planta_e_croqui_guardados(caso, tmp_path, monkeypatch):
    p, res, cfgs = caso
    FG._sessao.clear()
    pl, cq = _contar(monkeypatch, F, "_planta"), _contar(monkeypatch, F, "_croqui")
    a, La = F.planta(p.sap, res, cfgs, tmp_path / "a.png")
    b, Lb = F.planta(p.sap, res, cfgs, tmp_path / "b.png")
    assert len(pl) == 1 and a.read_bytes() == b.read_bytes() and La == Lb
    ca = F.croqui(cfgs[0], tmp_path / "ca.png")
    cb = F.croqui(cfgs[0], tmp_path / "cb.png")
    assert len(cq) == 1 and ca.read_bytes() == cb.read_bytes()
    F.croqui({**cfgs[0], "letra": "Z"}, tmp_path / "cz.png")             # outro título: desenha
    assert len(cq) == 2
    FG._sessao.clear()
    c, _ = F.planta(p.sap, res, cfgs, tmp_path / "c.png")                # desenhado de novo: os mesmos bytes
    assert len(pl) == 2 and c.read_bytes() == a.read_bytes()


def test_disco_noutra_sessao(caso, tmp_path, monkeypatch):
    p, res, cfgs = caso
    CD.ativar(p, tmp_path / "cache")
    try:
        FG._sessao.clear()
        pl = _contar(monkeypatch, F, "_planta")
        a, _ = F.planta(p.sap, res, cfgs, tmp_path / "a.png", p)
        FG._sessao.clear()                                                 # "outra sessão"
        b, _ = F.planta(p.sap, res, cfgs, tmp_path / "b.png", p)
        assert len(pl) == 1 and a.read_bytes() == b.read_bytes()
        assert list((tmp_path / "cache" / FG.TIPO).glob("*.pkl"))
        s = dict(M.secao_catalogo("W310X52", "A36"), SectionName="W310X52")
        sm = _contar(monkeypatch, SM, "_desenhar")
        with FG.projeto(p):
            SM._FEITAS.clear()
            x = SM.figura("W310X52", s, SP.desenvolver(s), tmp_path / "x.png")
            SM._FEITAS.clear()
            y = SM.figura("W310X52", s, SP.desenvolver(s), tmp_path / "y.png")
        assert len(sm) == 1 and x.read_bytes() == y.read_bytes()
    finally:
        CD.desativar(p)
        SM._FEITAS.clear()


def test_chave_muda_com_idioma_codigo_e_conteudo(monkeypatch):
    mod = (sys.modules[F.__name__],)
    k = FG.chave("t", {"a": 1.0}, mod)
    assert k == FG.chave("t", {"a": 1.0}, mod) and k != FG.chave("t", {"a": 1.5}, mod)
    assert FG.chave("t", {"a": object()}, mod) is None                  # sem hash estável: não guarda
    monkeypatch.setitem(FG._fontes, F.__file__, b"outro codigo")
    assert FG.chave("t", {"a": 1.0}, mod) != k
    monkeypatch.undo()
    antes = idioma.atual()
    try:
        idioma.definir("en")
        assert FG.chave("t", {"a": 1.0}, mod) != k
    finally:
        idioma.definir(antes)
