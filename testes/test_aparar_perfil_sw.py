"""Aparar/Estender de perfil na gravação SOLIDWORKS (18/dez): limite de corpos/face de perfil vira o recurso nativo
Aparar/Estender (InsertWeldmentTrimFeature2 com tipo, extensão, folga, corpos e limites); plano de referência fica
na linha do membro (nó no plano). Sem SOLIDWORKS: COM simulado."""
import numpy as np

from nucleo import aparar_perfil as AP
from nucleo import esboco as S
from nucleo import modelador as MD
from nucleo import sw_aparar as SA
from nucleo import sw_gravar as G


def _modelo():
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    sec = secao_para(m, "W200X26.6", "A36")
    pil = MD.adicionar_barra(m, MD.adicionar_no(m, 1000, 0, 0), MD.adicionar_no(m, 1000, 0, 2000), sec)
    viga = MD.adicionar_barra(m, MD.adicionar_no(m, 0, 0, 1000), MD.adicionar_no(m, 1500, 0, 1000), sec)
    solta = MD.adicionar_barra(m, MD.adicionar_no(m, 0, 0, 1800), MD.adicionar_no(m, 2000, 0, 1800), sec)
    e = S.esboco_do_modelo(m)
    AP.gravar(m, e, AP.montar(m, "fim", [viga], "corpos", limites=[pil], folga=3.0))
    AP.gravar(m, e, AP.montar(m, "fim", [solta], "plano", plano={"o": (1600, 0, 0), "n": (1, 1, 0), "ref": "P"}))
    return m, pil, viga, solta


def test_plano_do_solidworks():
    m, pil, viga, solta = _modelo()
    aps, avisos = SA.plano_aparos(m)
    (ap,) = aps                                                         # o do plano fica na linha do membro
    assert ap["cond"] == 4 and ap["opcoes"] == SA.OPC_ESTENDER | SA.OPC_FOLGA and ap["folga"] == 0.003
    assert ap["corpos"] == [viga] and pil in ap["limites"] and len(ap["limites"]) == 2   # o pilar partido: 2 corpos
    assert avisos and "inclinado" in avisos[0]
    pl = G.planejar(m)
    assert pl["aparos"] == aps


class _Corpo:
    def __init__(self, caixa):
        self.caixa = caixa

    def GetBodyBox(self):
        return self.caixa


class _Doc:
    def __init__(self, corpos):
        self.corpos = corpos

    def GetBodies2(self, tipo, visiveis):
        return self.corpos

    def ClearSelection2(self, x):
        return True


class _FM:
    def __init__(self):
        self.chamadas = []

    def InsertWeldmentTrimFeature2(self, *args):
        self.chamadas.append(args)
        return type("F", (), {})()


def test_recurso_aparar_estender_nos_corpos_certos():
    m, pil, viga, solta = _modelo()
    pl = G.planejar(m)
    corpos = {}
    for mb, L in pl["membros"].items():                               # um corpo por linha, caixa em volta dela (m)
        for f, (p1, p2, _) in zip(pl["barras"][mb], L):
            lo, hi = np.minimum(p1, p2) / 1000 - 0.05, np.maximum(p1, p2) / 1000 + 0.05
            corpos[f] = _Corpo([*lo, *hi])
    fm = _FM()
    n = SA.aplicar_sw(_Doc(list(corpos.values())), fm, pl, arr=list)
    assert n == 1
    cond, opc, folga, alvo, lim = fm.chamadas[0]
    assert (cond, opc, folga) == (4, 9, 0.003)
    assert alvo == [corpos[viga]] and corpos[pil] in lim and corpos[viga] not in lim


def test_face_de_perfil_vai_como_corpos_limite():
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    sec = secao_para(m, "W200X26.6", "A36")
    pil = MD.adicionar_barra(m, MD.adicionar_no(m, 1000, 0, 0), MD.adicionar_no(m, 1000, 0, 2000), sec)
    viga = MD.adicionar_barra(m, MD.adicionar_no(m, 0, 0, 1000), MD.adicionar_no(m, 1500, 0, 1000), sec)
    AP.gravar(m, S.esboco_do_modelo(m), AP.montar(m, "fim", [viga], "plano", plano={"o": (900, 0, 1000),
                                                                                   "n": (-1, 0, 0), "barra": pil}))
    (ap,), _ = SA.plano_aparos(m)
    assert ap["corpos"] == [viga] and pil in ap["limites"] and len(ap["limites"]) == 2
