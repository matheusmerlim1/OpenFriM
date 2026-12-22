"""Verificação das barras de concreto mais rápida (rodada 4 de tempo do Analisar, 22/dez): a razão radial N–M (70
bisseções) era chamada por combinação × caso de momento; agora uma vez por caso com as estações de todas as
combinações juntas (nucleo.concreto.verificacao._pmm_lote). Conferido contra o caminho antigo (uma chamada por
combinação): resultado da verificação IGUAL bit a bit — pilares retangulares e circulares, vigas, NBR 6118 e ACI 318."""
import time

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo import modelos_prontos as MP
from nucleo.concreto import armadura as AR
from nucleo.concreto import interacao as I
from nucleo.concreto import materiais as MA
from nucleo.concreto import secoes as SC
from nucleo.concreto import verificacao as V
from nucleo.projeto import Projeto


def _lote_antigo(Ns, casos):
    """Uma razao_radial por combinação e caso (o _pmm de antes)."""
    out = []
    for N, cs in zip(Ns, casos):
        rs = [I.razao_radial(curvas, N, Ms) for curvas, Ms in cs]
        out.append(rs[0] if len(rs) == 1 else np.maximum(*rs))
    return out


def _predio(circular=False, pav=2):
    sap = MP.gerar("predio", {"vaos_x": 2, "vaos_y": 2, "pavimentos": pav})
    mat = MA.garantir_concreto(sap, 30)
    cp = AR.padrao("pilar")
    cp["pilar"].update(n_b=3, n_h=3, d_canto=16, d_face=12.5)
    SC.criar(sap, "P30X50", "Rectangular", 300, 500, mat, cp)
    SC.criar(sap, "V20X50", "Rectangular", 200, 500, mat, AR.padrao("viga"))
    if circular:
        SC.criar(sap, "PC40", "Circle", 400, 400, mat, AR.padrao("pilar"))
    for k, (f, b) in enumerate(sap.barras.items()):
        d = sap.juntas[b["j"]] - sap.juntas[b["i"]]
        b["secao"] = ("PC40" if circular and k % 2 else "P30X50") if abs(d[2]) > 1 else "V20X50"
    pads = list(sap.padroes)
    for k in range(5):
        M.definir_combinacao(sap, f"X{k}", [(pd, 1.0 + 0.3 * ((k + i) % 4)) for i, pd in enumerate(pads)])
    return sap


def _igual(a, b):
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_igual(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(_igual(x, y) for x, y in zip(a, b))
    if isinstance(a, np.ndarray):
        return np.array_equal(a, b)
    if isinstance(a, float) and np.isnan(a):
        return isinstance(b, float) and np.isnan(b)
    return a == b


@pytest.mark.parametrize("circular", [False, True])
@pytest.mark.parametrize("norma", ["NBR 6118:2023", "ACI 318-19"])
def test_verificacao_igual_ao_caminho_antigo(tmp_path, monkeypatch, circular, norma):
    from nucleo.concreto.normas import definir
    sap = _predio(circular)
    try:
        definir(sap, norma)
    except (KeyError, ValueError):
        pytest.skip(f"norma {norma} não cadastrada")
    p = Projeto(tmp_path / "c.$2k", tmp_path / "t", sap)
    novo = p.verificar_aisc("1a", motor="interno")
    assert novo and all(r["detalhes"].get("concreto") for r in novo.values())
    monkeypatch.setattr(V, "_pmm_lote", _lote_antigo)
    p2 = Projeto(tmp_path / "d.$2k", tmp_path / "u", sap)
    antigo = p2.verificar_aisc("1a", motor="interno")
    assert _igual(novo, antigo)


def test_lote_casos_raros():
    assert V._pmm_lote([], []) == []
    c = I.curva({"Es": 2e5, "fy": 435, "lam": 0.8, "fc_bloco": 0.85 * 30 / 1.4, "ecu": 0.0035, "ec2": 0.002,
                 "esu": 0.01, "phi": lambda et: 1.0}, "Rectangular", 300, 500, [(-200, 16), (200, 16)])
    Ns = [np.array([0.0, 1e5]), np.array([]), np.array([-1e5, 5e5, 0.0])]
    Ms = [np.array([0.0, 2e7]), np.array([]), np.array([1e7, -3e7, 0.0])]
    casos = [[([(c, c)], [m])] for m in Ms]
    novo, ant = V._pmm_lote(Ns, casos), _lote_antigo(Ns, casos)
    assert len(novo) == 3 and all(np.array_equal(a, b) for a, b in zip(novo, ant))


def test_tempo_folgado(tmp_path):
    sap = _predio(pav=4)
    p = Projeto(tmp_path / "c.$2k", tmp_path / "t", sap)
    p.rodar_varias(p.combos, "1a", "interno")
    t0 = time.perf_counter()
    assert p.verificar_aisc("1a", motor="interno")
    assert time.perf_counter() - t0 < 30.0          # medido: ~0,5 s (antes ~6 s)
