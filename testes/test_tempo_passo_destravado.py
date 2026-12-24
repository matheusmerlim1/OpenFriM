"""Rodada 28 de tempo — o passo a passo da memória calcula os comprimentos destravados do modelo (normas.destravado.
fatores, os k de TODAS as barras: ~75 ms no galpão de 1 913 barras) uma vez por memória (modelo congelado) em vez de
uma vez por barra: no modo "todos" (cada elemento) eram N × 75 ms (galpão: ~2,4 min só nisso). Mesmo texto, os
mesmos números; fora do modelo congelado (a Referência, a tela) a conta continua a cada chamada."""
import tempfile

import pytest

from nucleo import cache_disco as CD
from nucleo import passo_a_passo as PP
from nucleo.normas import destravado as DT
from nucleo.referencia_html import DocHtml
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


@pytest.fixture(scope="module")
def proj():
    p = Projeto.novo(tempfile.mkdtemp())
    p.sap = galpao(2, 4, n_combos=2, n_strength=1)
    p.atualizar()
    return p


def _texto(proj, barras):
    out = []
    for f in barras:
        d = DocHtml()
        PP.flambagem(d, proj, f)
        out.append("".join(d.partes))
    return out


def test_uma_conta_por_memoria_e_o_mesmo_texto(proj, tmp_path, monkeypatch):
    barras = sorted(proj.sap.barras)[::7]
    antes = _texto(proj, barras)                          # fora de congelado: como sempre
    n = []
    orig = DT.fatores
    monkeypatch.setattr(DT, "fatores", lambda *a, **k: (n.append(1), orig(*a, **k))[1])
    CD.ativar(proj, tmp_path / "cache")
    try:
        with CD.congelado(proj):
            depois = _texto(proj, barras)
        assert len(n) == 1 and depois == antes
        with CD.congelado(proj):                          # outra memória do mesmo modelo: a guardada vale
            _texto(proj, barras[:2])
        assert len(n) == 1
        j = next(iter(proj.sap.juntas))                   # modelo editado: outra chave, outra conta
        proj.sap.juntas[j] = proj.sap.juntas[j] + 5.0
        with CD.congelado(proj):
            _texto(proj, barras[:2])
        assert len(n) == 2
        _texto(proj, barras[:2])                          # fora de congelado: conta a cada chamada
        assert len(n) == 4
    finally:
        CD.desativar(proj)
