"""Rodada 9 (30/dez — coordenador: "basket E: a chamada do Item 17 cruza a diagonal"): o rótulo de um item com mais
de uma peça na vista (a viga dividida no nó) vai para a OUTRA peça do item quando a escolhida só é alcançada
cruzando outra peça ou com a seta junto de nó/canto (nucleo/detalhe/chamada_livrar; detalhe_auto._rotulos guarda
as outras peças do item em c["outras"])."""
from types import SimpleNamespace

import numpy as np

from nucleo.detalhe import chamada_livrar as CLV


def _vista():
    """Viga horizontal em 2 peças (1: esquerda, 2: direita) e um montante (3) subindo do nó; rótulos à direita."""
    def ret(x0, y0, x1, y1):
        return [[(x0, y0), (x1, y0)], [(x0, y1), (x1, y1)]]
    cont = ret(-20, -1, 0, 1) + ret(0, -1, 20, 1) + [[(-1, 1), (-1, 20)], [(1, 1), (1, 20)]]
    geo = SimpleNamespace(barras=[1, 2, 3], dono=np.array([0, 0, 1, 1, 2, 2]), contorno=np.array(cont, float),
                          eixos=np.array([[(-20, 0), (0, 0)], [(0, 0), (20, 0)], [(0, 0), (0, 20)]], float),
                          blocos=())
    return SimpleNamespace(geo=geo, escala=1.0, cx=0.0, cy=0.0, circulo=25.0, meia=(25.0, 25.0))


def test_rotulo_vai_para_a_outra_peca_do_item():
    v = _vista()
    c = {"tipo": "drot", "texto": "Item 17: Tubo", "barra": 1, "outras": [2], "ponta": (-10.0, 1.0),
         "pos": (30.0, 5.0)}
    CLV.livrar(v, [c], [])
    assert c["barra"] == 2 and c["ponta"][0] > 1.0                  # a peça do lado da coluna, sem cruzar o montante
    d = dict(c, barra=1, ponta=(-10.0, 1.0), outras=[])
    CLV.livrar(v, [d], [])
    assert d["barra"] == 1                                         # sem outra peça do item: fica na dela


def test_chamada_sai_de_cima_do_texto_do_angulo():
    """Basket C: a chamada do banzo inferior passava pelo "39,7°" (arco_livre.marcar guarda v.caixas_ang)."""
    from nucleo.detalhe.formatos import Ret
    v = _vista()
    v.caixas_ang = [Ret(-4.0, 2.0, 4.0, 2.0)]
    c = {"tipo": "drot", "texto": "Banzo", "barra": 1, "ponta": (-15.0, 1.0), "pos": (30.0, 5.0)}
    X = CLV._Ctx(v, [c], [], None)
    assert X.caixas(c["ponta"], c["pos"])                         # antes: passa no texto
    CLV.livrar(v, [c], [])
    assert not CLV._Ctx(v, [c], [], None).caixas(c["ponta"], c["pos"])


def test_vaga_limpa_antes_da_primeira_que_melhora():
    """Basket C: a 1ª vaga abaixo da coluna melhorava a nota mas a chamada ainda cruzava o montante; a seguinte era
    limpa — _vaga com aceita fica com a limpa (sem ela, a 1ª que melhora)."""
    X = SimpleNamespace(rp=100.0, escolher=lambda c: None)

    def tenta(mudar, desfazer, aceita=None):
        mudar()
        if aceita is None or aceita():
            return True
        desfazer()
        return False
    c = {"texto": "Banzo", "pos": (30.0, 0.0), "ponta": (0.0, 0.0)}
    assert CLV._vaga(X, c, [c], tenta, lambda: c["pos"][1] == -10.0) and c["pos"][1] == -10.0
    c["pos"] = (30.0, 0.0)
    assert CLV._vaga(X, c, [c], tenta) and abs(c["pos"][1]) == 5.0
