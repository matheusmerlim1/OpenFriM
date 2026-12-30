"""Texto sobre linha nas folhas do galpão (conferência do checklist, 29/dez): o ângulo fechado da mão francesa
("34°" e "19,1°" medidos do banzo, sobre as diagonais) passa a ser medido da outra barra de referência (o pilar:
56° / 70,9°) quando ali há lugar; o texto "T1 (DET. B)" da marca de treliça não cai sobre o pilar nem sobre a mão
francesa; o triângulo de inclinação só entra se os textos dele não ficam sobre uma barra."""
from types import SimpleNamespace

import numpy as np

from nucleo.detalhe import detalhe_lugar as DL, formatos as F, trelicas_tipo as TT
from nucleo.detalhe.inclinacao import notas_inclinacao


def _no_mao_francesa():
    """Nó no topo do pilar: banzo horizontal (eixo + bordas), pilar para baixo e duas diagonais fechadas."""
    S = [((-40, 0), (40, 0)), ((-40, 1), (40, 1)), ((-40, -1), (40, -1)), ((0, 0), (0, -40)), ((1, 0), (1, -40)),
         ((-1, 0), (-1, -40))]
    for ang in (-19.1, -34.0):
        d = np.array([np.cos(np.radians(ang)), np.sin(np.radians(ang))])
        n = np.array([-d[1], d[0]])
        S += [(tuple(np.zeros(2) + k * n), tuple(40 * d + k * n)) for k in (-1.0, 0.0, 1.0)]
    return np.array(S, float)


def test_angulo_fechado_usa_a_outra_referencia():
    S = _no_mao_francesa()
    cs = []
    for ang in (19.1, 34.0):
        d = np.array([np.cos(np.radians(-ang)), np.sin(np.radians(-ang))])
        cs.append({"texto": f"{ang:g}°", "pts": [(0, 0), (9, 0), tuple(9 * d)],
                   "alts": [(f"{90 - ang:g}°", [(0, 0), (0, -9), tuple(9 * d)])]})
    ocup: list = []
    DL.angulos(cs, S, ocup, 45.0)
    assert [c["texto"] for c in cs] == ["70.9°", "56°"]
    assert all("alts" not in c for c in cs)
    assert sum(DL.ret_segs(r, S) for r in ocup) == 0


def test_texto_da_marca_fora_das_linhas():
    S = np.array([((0, 0), (0, 30)), ((40, 0), (40, 30)), ((40, 20), (30, 30)), ((2, 31), (38, 31))], float)
    out = [{"ret": (2.0, 18.0, 38.0, 30.0), "texto": "T1 (DET. B)"}]
    TT._textos_marcas(out, S)
    x, y = out[0]["tpos"]
    from nucleo.detalhe.largura import largura
    r = F.Ret(x, y, largura("T1 (DET. B)", TT.H_MARCA), TT.H_MARCA)
    assert DL.ret_segs(r, S) == 0


def test_inclinacao_vira_nota_com_seta_na_diagonal():
    eixo = np.array([[(0, 0), (400, 0)], [(0, 0), (300, -300)]], float)
    v = SimpleNamespace(id="lig:1", escala=5.0, cx=0.0, cy=0.0, circulo=400.0, geo=SimpleNamespace(
        eixos=eixo, contorno=np.zeros((0, 2, 2)), barras=[1, 2]))
    angs = [{"pts": [(0, 0), (9, 0), (9 / np.sqrt(2), -9 / np.sqrt(2))], "barra": 2}] * 2
    out = notas_inclinacao(v, angs)
    assert [c["texto"] for c in out] == ["Inclinação 100 : 100"]          # iguais = uma nota
    assert out[0]["barra"] == 2 and out[0]["tipo"] == "dinc"


def test_no_solto_no_detalhe_de_elevacao_ganha_o_el_e_bloco_entra_nas_linhas():
    from nucleo.detalhe import detalhe_auto as DA
    m = SimpleNamespace(juntas={7: (0.0, 0.0, 5000.0)}, restricoes={})
    v = SimpleNamespace(id="d:1", nome="frontal", circulo=300.0, escala=10.0, cx=0.0, cy=5000.0,
                        local=lambda x, y: (x / 10.0, (y - 5000.0) / 10.0))
    els = DA._niveis(m, v, {7: ((1, 2, 3), (0.0, 5000.0))}, [])
    assert [e["texto"] for e in els] == ["EL +5000"]
    v.nome = "superior"
    assert DA._niveis(m, v, {7: ((1, 2, 3), (0.0, 5000.0))}, []) == []
    quad = np.array([(-200, 0), (200, 0), (200, 300), (-200, 300)], float)
    v2 = SimpleNamespace(escala=10.0, cx=0.0, cy=0.0, geo=SimpleNamespace(eixos=np.zeros((0, 2, 2)),
                                                                          contorno=np.zeros((0, 2, 2)), blocos=[quad]))
    assert len(DL.segs_geo(v2)) == 4


def test_trelica_unica_sem_tabela_e_sem_cota_repetida():
    from nucleo.detalhe import estado as E
    from testes.detalhe_completo import detalhar
    from testes.detalhe_modelos_tipicos import galpao
    est = E.novo()
    est["opcoes"]["ligacoes"] = True
    m = galpao(vaos=(3000.0,), prof=())
    d, _e = detalhar(m, est)
    vs = [v for fo in d.folhas for v in fo.vistas if str(v.id).startswith("tre:")]
    assert vs and all(getattr(v, "tabela", None) is None for v in vs)
    for fo in d.folhas:
        for c in [c for v in fo.vistas for c in v.cotas]:
            t = str(c.get("texto", ""))
            if " = " in t:
                a, b = t.rsplit(" = ", 1)
                assert a != b
