"""Compressão da cantoneira simples de abas esbeltas na AISC 360-16 × SAP2000 26 (erros-18 registrou, erros-19
corrigiu). Pilares em balanço de 600 mm (L 100×3, 80×3, 150×5, 60×2, 120×4, 90×6; b/t 15 a 33): o Pc do programa
ficava 1 a 8 % ABAIXO do do SAP2000 (maior nas abas largas com o mesmo b/t: 150×5 −7,9 %, 60×2 −1,6 %). Causa: a E4
com Cw = 0; o SAP2000 põe Cw = t³·(b'³ + d'³)/36 (b' = b − t/2) — o termo π²·E·Cw/L² pesa mais nas abas largas e
curtas. Resíduo de 0,2 % igual nas seis: c2 = 1,49 da Tab. E7.1 (não a expressão exata do I/U soldado). Agora
−0,04 % a +0,09 %. Valores do SAP2000 26 em erro_cantoneira_esbelta_sap.json."""
import json
from pathlib import Path

import numpy as np
import pytest

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import FIXO, _base, _combo, cantoneira

SAP = json.loads(Path(__file__).with_name("erro_cantoneira_esbelta_sap.json").read_text(encoding="utf-8"))["barras"]
L = [(100, 100, 3), (80, 80, 3), (150, 150, 5), (60, 60, 2), (120, 120, 4), (90, 90, 6)]


def modelo(H=600.0):
    """Um balanço (base engastada) por cantoneira, 10 kN de compressão no topo, sem peso próprio."""
    m = _base(0.0)
    p = Padrao("P", 0.0)
    for k, (d, b, t) in enumerate(L):
        nm = f"L{k + 1}"
        m.secoes[nm] = cantoneira(nm, d, b, t)
        a, c = NB.adicionar_no(m, k * 2000.0, 0, 0), NB.adicionar_no(m, k * 2000.0, 0, H)
        NB.adicionar_barra(m, a, c, nm)
        m.restricoes[a] = FIXO
        p.nos.append((c, np.array([0, 0, -10000.0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def test_pc_da_cantoneira_esbelta_igual_ao_sap(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(escrever_s2k(modelo(), tmp_path / "m.$2k"), tmp_path / "p")
    res = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])
    for f, r in res.items():
        s = SAP[pj.sap.nome_barra(f)]
        rel = abs(r["detalhes"]["Pc"]) / s["Pc"]
        assert abs(rel - 1) < 0.002, (pj.sap.nome_barra(f), rel)              # antes: até 8 % abaixo
        assert s["classe"] == "Slender"


def test_cw_da_cantoneira_pela_linha_media():
    """Cw = t³·(b'³ + d'³)/36 quando a seção não traz Cw; o da seção, quando traz."""
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.normas.aisc_cantoneira import C2_CANTONEIRA, cw_cantoneira
    s = Secao(nome="L", forma="Angle", d=150.0, bf=150.0, tf=5.0, tw=5.0, A=1475.0, Ix=1.0, Iy=1.0, J=1.0)
    assert cw_cantoneira(s) == pytest.approx(2 * 5.0 ** 3 * 147.5 ** 3 / 36)
    s.Cw = 123.0
    assert cw_cantoneira(s) == 123.0
    assert C2_CANTONEIRA == 1.49
