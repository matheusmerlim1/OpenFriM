"""Erros-32: carga de área "Uniform to Frame" × SAP2000 26 (testes/bateria_sap_erros32, valores em erros32_sap.json).

1. Two way em área NÃO retangular era aproximada por "metade em cada direção local" (com aviso) — trapézio e
   quadrilátero qualquer com M3 até 45 % fora, triângulo até 330 % (as reações dos cantos até 13 %). Medido no SAP2000
   (V2 nas estações de cada viga = a carga que ele pôs em cada borda): no quadrilátero convexo cada ponto vai para a
   borda mais próxima (bissetrizes dos cantos, o retângulo de 45° é o caso particular); no triângulo, o triângulo de
   cada borda com o centroide (1/3 em cada uma; no obtuso o pico w·hc vai para a ponta). nucleo/sap/areas_sap_bordas.
   dois_sentidos. Agora < 4e-4 (rotações com 6 casas no SAP2000).
2. Área com mais de 4 nós: o programa gravava Joint5… na mesma linha do CONNECTIVITY - AREA e o SAP2000 lia só 4 nós
   (o pentágono virava quadrilátero: 110 kN de 145 kN). Agora linhas de continuação "Area=… Joint1=…" como o SAP2000
   grava (conectividade_area), e a leitura as junta (areas_sap.nos_das_areas; antes KeyError no Joint5).

Pendentes (registrados): área côncava (o SAP2000 reparte mais que q·A) e área de 5+ nós (o SAP2000 põe a carga nos nós
dos cantos, sem carga nas barras, com uma regra ainda não achada) ficam com a aproximação de antes e aviso."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from testes.bateria_sap_erros32 import PAINEIS, Q, modelo
from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros32_sap.json").read_text(encoding="utf-8"))
IGUAIS = ["ret2", "trap2", "quad2", "tri2", "obt2", "meio2", "sem2", "ret1", "trap1", "quad1", "tri1", "incl2", "incl1",
          "incln2", "inclt2", "parede2", "parede1"]


def _of(m, pasta):
    from testes.test_erro_link_pdelta_2a import _of as of
    return of(m, pasta, "1a")


@pytest.mark.parametrize("nome", IGUAIS)
def test_carga_de_area_igual_ao_sap(tmp_path, nome):
    d = diferencas(_of(modelo(nome), tmp_path), SAP[nome])
    if max(abs(v[e][0]) for v in SAP[nome]["pontas"].values() for e in (0, 1)) < 1.0:
        d.pop("pontas.P", None)                       # só ruído (|P| < 1 N; área normal inclinada: 1e-2 N)
    r = [v for k, (v, _) in d.items() if k.startswith("desloc.R")]
    o = [v for k, (v, _) in d.items() if not k.startswith("desloc.R")]
    assert max(o) < 5e-5 and max(r) < 5e-4, sorted(d.items(), key=lambda kv: -kv[1][0])[:3]


def test_totais_por_borda_do_sap():
    """Carga em cada borda (o que o SAP2000 pôs em cada viga, da diferença de V2 entre as pontas)."""
    from nucleo.sap.areas_sap_bordas import dois_sentidos, two_way_do_sap
    tot = {"trap2": [31140, 21360, 16140, 21360], "quad2": [36431, 16198, 34211, 15660],
           "tri2": [20000] * 3, "obt2": [10000] * 3}
    for nome, esperado in tot.items():
        P = [np.array([x, y, 0.0]) for x, y in PAINEIS[nome][0]]
        assert two_way_do_sap(P)
        got = [sum((q0 + q1) / 2 * (s1 - s0) for s0, s1, q0, q1 in v) for v in dois_sentidos(P, Q).values()]
        assert got == pytest.approx(esperado, abs=1.0), nome
    assert not two_way_do_sap([np.array([x, y, 0.0]) for x, y in PAINEIS["dardo2"][0]])
    assert not two_way_do_sap([np.array([x, y, 0.0]) for x, y in PAINEIS["pent2"][0]])


def test_area_de_cinco_nos_grava_e_le_continuacao(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = modelo("pent2")
    txt = escrever_s2k(m, tmp_path / "p.$2k").read_text(encoding="utf-8")
    con = [x.split() for x in txt.splitlines() if x.split()[:1] == ["Area=1"] and "Joint1=" in x]
    assert con[0][1] == "NumJoints=5" and "Joint5=5" not in con[0] and con[1][1:] == ["Joint1=5"]
    m2 = ler_sap(tmp_path / "p.$2k")
    assert [m2.nome_junta(j) for j in m2.areas[1]["nos"]] == ["1", "2", "3", "4", "5"]
    tot = sum(r[2] for r in _of(m, tmp_path / "o")["reacoes"].values())
    assert tot == pytest.approx(Q * 29e3, rel=1e-9)                     # 145 kN (o SAP2000 também: 5 nós lidos)
    assert sum(r[2] for r in SAP["pent2"]["reacoes"].values()) == pytest.approx(Q * 29e3, rel=1e-6)


def test_nos_das_areas_junta_continuacao():
    from nucleo.sap.areas_sap import nos_das_areas
    T = {"CONNECTIVITY - AREA": [{"Area": "A", "NumJoints": 6, "Joint1": 1, "Joint2": 2, "Joint3": 3, "Joint4": 4},
                                 {"Area": "A", "Joint1": 5, "Joint2": 6},
                                 {"Area": "B", "NumJoints": 3, "Joint1": 7, "Joint2": 8, "Joint3": 9}]}
    assert nos_das_areas(T) == {"A": [1, 2, 3, 4, 5, 6], "B": [7, 8, 9]}
