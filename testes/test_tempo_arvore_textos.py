"""Árvore ao abrir o modelo grande (rodada 7 de tempo, 23/dez): o texto do Membro estrutural (comprimento total) e a
resultante do peso próprio somavam 17 mil np.linalg.norm, uma por barra. Agora os comprimentos saem numa conta só
(nos_meio_lote.comprimentos_barras) — os mesmos floats e a mesma ordem de soma: textos e resultantes iguais bit a
bit às contas de antes (copiadas abaixo)."""
from __future__ import annotations

import numpy as np

from nucleo import arvore_modelo as A
from nucleo.memoria_calculo import calculos as C
from nucleo.carga_clique import comprimento
from nucleo.sap.nos_meio_lote import comprimentos_barras
from testes.modelos_grandes import andaime_grande


def _modelo():
    m = andaime_grande(5, 2, 3, n_combos=1)
    rng = np.random.default_rng(7)
    for j in m.juntas:                                   # coordenadas "feias" (o último bit importa)
        m.juntas[j] = m.juntas[j] + rng.normal(size=3) * 1e-3 * rng.choice([1, 1e3, 1e-6])
    return m


def _texto_antigo(m, chave, barras):
    s, card, ang = chave
    mat = m.secoes.get(s, {}).get("Material", "")
    L = sum(float(np.linalg.norm(m.juntas[m.barras[f]["j"]] - m.juntas[m.barras[f]["i"]])) for f in barras)
    txt = f"{s}" + (f" ({mat})" if mat else "") + f" — {len(barras)} barra(s), {L / 1000:.2f} m"
    return txt, L


def _peso_antigo(m, p):
    pad = m.padroes[p]
    F = np.zeros(3)
    for f, b in m.barras.items():
        s = m.secoes[b["secao"]]
        g = m.materiais.get(s.get("Material"), {}).get("gama", 0.0)
        F[2] -= pad.peso_proprio * float(s.get("Area", 0.0)) * comprimento(m, f) * g
    return F / 1e3


def test_comprimentos_iguais_ao_norm():
    m = _modelo()
    assert comprimentos_barras(m) == [comprimento(m, f) for f in m.barras]
    fs = list(m.barras)[::3]
    assert comprimentos_barras(m, fs) == [comprimento(m, f) for f in fs]
    assert comprimentos_barras(m, []) == []


def test_texto_membro_igual():
    m = _modelo()
    for ch, fs in A.grupos_membros(m).items():
        txt, L = _texto_antigo(m, ch, fs)
        assert A.texto_membro(m, ch, fs).startswith(txt)
        assert sum(comprimentos_barras(m, fs)) == L


def test_resultante_do_peso_proprio_igual():
    m = _modelo()
    p = next(p for p, pad in m.padroes.items() if pad.peso_proprio)
    m.padroes[p].nos = []                                # só o peso próprio
    m.padroes[p].barras, m.padroes[p].pontos = [], []
    assert C.resultantes_padrao(m, p).tobytes() == _peso_antigo(m, p).tobytes()
