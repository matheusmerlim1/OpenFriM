"""Erros-18 (26/dez), REGISTRO sem correção: compressão da cantoneira simples de abas esbeltas na AISC 360-16 × SAP2000
26. Pilares em balanço de 600 mm (L 100×3, 80×3, 150×5, 60×2, 120×4, 90×6; b/t 15 a 33): o Pc do programa fica 1 a 8 %
ABAIXO do do SAP2000 (a favor da segurança; maior nas abas largas com o mesmo b/t: 150×5 −7,9 %, 60×2 −1,6 %).
O c2 exato da E7.1 (erros-18) não explica (0,2 %): a diferença está no Fe da flexo-torção (E4) ou na largura efetiva
com σ = Fcr — pendente para a próxima rodada. Valores do SAP2000 26 em erro_cantoneira_esbelta_sap.json."""
import json
from pathlib import Path

import numpy as np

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


def test_pc_da_cantoneira_esbelta_abaixo_do_sap_pendente(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(escrever_s2k(modelo(), tmp_path / "m.$2k"), tmp_path / "p")
    res = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])
    for f, r in res.items():
        s = SAP[pj.sap.nome_barra(f)]
        rel = abs(r["detalhes"]["Pc"]) / s["Pc"]
        assert 0.91 < rel <= 1.0 + 1e-6, (pj.sap.nome_barra(f), rel)          # pendente: SAP2000 até 8 % acima
        assert s["classe"] == "Slender"
