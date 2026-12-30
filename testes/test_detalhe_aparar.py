"""Rodada 8 do detalhamento: peças aparadas no nó (a ponta da diagonal não atravessa o banzo), conferência "linha de
peça dentro de outra peça", junta da solda na face de quem manda, rótulo à esquerda quando só se alcança a peça por
lá, cota da cadeia no alto ACIMA das peças e ângulo fora das peças."""
import math

import numpy as np

from nucleo.detalhe import aparar as AP, cotas as C, projecao as P, rotulos_esq as RE
from nucleo.detalhe.formatos import Ret
from nucleo.detalhe.primitivas import prims_cota


def _anel(c, d, a, b):
    """Retângulo a × b da seção em volta de c, perpendicular à direção d (3D)."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    e1 = np.cross(d, [0.0, 1.0, 0.0]) if abs(d[1]) < 0.9 else np.array([1.0, 0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    c = np.asarray(c, float)
    return np.array([c + s * a / 2 * e1 + t * b / 2 * e2 for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def _no(montante=True):
    """Banzo contínuo em X (seção 40), diagonal a 45° e montante (seção 30) chegando no nó (0, 0, 0)."""
    xi = [(-500.0, 0, 0), (0.0, 0, 0)]
    xj = [(500.0, 0, 0), (400.0, 0, 400.0)]
    an = [_anel(xi[0], (1, 0, 0), 40, 40), _anel(xi[1], (1, 0, 1), 30, 30)]
    if montante:
        xi.append((0.0, 0, 0))
        xj.append((0.0, 0, 500.0))
        an.append(_anel(xi[2], (0, 0, 1), 30, 30))
    n = len(xi)
    return P.Geo3D(list(range(1, n + 1)), np.array(xi), np.array(xj), an, [(True, True)] * n, [[] for _ in range(n)])


def test_diagonal_termina_na_face_do_banzo():
    g = _no(montante=False)
    geo = P.projetar(g, "frontal")
    novo = AP.aparar(geo, g)
    assert [(a, b) for a, b, _ in novo.aparadas] == [(2, 1)]
    cont = np.asarray(novo.contorno)[np.asarray(novo.dono) == 1]
    assert len(cont) == 3                                     # as 2 arestas e a tampa de cima; a do nó sumiu
    assert cont.reshape(-1, 2)[:, 1].min() >= 20.0 - 1e-6    # nada abaixo da face de cima do banzo (z = 20)
    assert AP.dentro(novo) == []


def test_conferencia_acusa_linha_dentro():
    g = _no(montante=False)
    geo = P.projetar(g, "frontal")
    poli = AP._dados(geo, g)[0]["poli"]
    import dataclasses
    sujo = dataclasses.replace(geo, aparadas=[(2, 1, poli)])
    assert AP.dentro(sujo) == [(2, 1)]


def test_montante_manda_na_diagonal_e_banzo_no_montante():
    g = _no()
    novo = AP.aparar(P.projetar(g, "frontal"), g)
    pares = {(a, b) for a, b, _ in novo.aparadas}
    assert (3, 1) in pares and (2, 1) in pares and (2, 3) in pares and (1, 3) not in pares
    assert AP.dentro(novo) == []
    d = np.asarray(novo.contorno)[np.asarray(novo.dono) == 1].reshape(-1, 2)
    assert d[:, 0].min() >= 15.0 - 1e-6                      # a diagonal para na face do montante (x = 15)


def test_junta_da_solda_no_canto_da_face():
    g = _no(montante=False)
    geo = AP.aparar(P.projetar(g, "frontal"), g)

    class V:
        cx, cy, escala = 0.0, 0.0, 1.0
    V.geo = geo
    j = AP.junta(V, [1, 2], (0.0, 0.0))
    assert j is not None
    assert abs(j["ponta"][1] - 20.0) < 0.1                   # na face de cima do banzo, não no nó
    assert j["ponta"][0] < 0.0                                # do lado do vão obtuso (135°, à esquerda)
    u = np.array([math.cos(math.radians(110)), math.sin(math.radians(110))])
    assert u @ j["lado_n"] >= j["lado_c"]                     # dentro do vão entre a diagonal e o banzo
    assert np.array([0.0, -1.0]) @ j["lado_n"] < j["lado_c"]  # embaixo do banzo: não


def test_precisa_rotulo_a_esquerda():
    """Tubo horizontal à esquerda de um montante largo que atravessa o círculo: da direita a chamada cruza o
    montante."""
    xi = [(0.0, 0, -600.0), (-600.0, 0, 0)]
    xj = [(0.0, 0, 600.0), (0.0, 0, 0)]
    an = [_anel(xi[0], (0, 0, 1), 60, 60), _anel(xi[1], (1, 0, 0), 30, 30)]
    g = P.Geo3D([1, 2], np.array(xi), np.array(xj), an, [(True, True)] * 2, [[], []])
    geo = AP.aparar(P.projetar(g, "frontal"), g)
    assert RE.precisa(geo, (0.0, 0.0), 500.0)
    so = P.Geo3D([1], np.array(xi[:1]), np.array(xj[:1]), an[:1], [(True, True)], [[]])
    assert not RE.precisa(P.projetar(so, "frontal"), (0.0, 0.0), 500.0)


def test_cota_do_balanco_acima_das_pecas():
    class V:
        cx, cy, escala = 0.0, 0.0, 1.0
    g = np.array([[-100.0, 0], [100.0, 0], [-100.0, 10], [100.0, 10], [100.0, -300], [80.0, -300]])
    cs = [{"tipo": "h", "a": -100.0, "b": 100.0, "lado": 8.0, "base": -300.0, "texto": "200"}]
    C.acima(V, cs, [(-100.0, 5.0), (100.0, 5.0)], g)
    assert cs[0]["acima"] and cs[0]["base"] == 10.0
    ls = [p for p in prims_cota(cs[0], 200.0, 400.0, 1.0, 0.0, 0.0) if p[0] == "l"]
    assert min(min(p[2], p[4]) for p in ls) >= 10.0           # extensões e linha de cota acima da peça
    baixo = [{"tipo": "h", "a": -100.0, "b": 100.0, "lado": 8.0, "base": -300.0, "texto": "200"}]
    C.acima(V, baixo, [(-100.0, -290.0), (100.0, -290.0)], g)
    assert not baixo[0].get("acima")                          # nós embaixo: a cota continua embaixo


def test_angulo_fora_das_pecas():
    pecas = [np.array([[-5.0, -50], [5.0, -50], [5.0, 50], [-5.0, 50]])]
    dentro = AP.pena_angulo((0.0, 0.0), 3.0, 0.0, math.pi / 4, Ret(-1, -1, 2, 2), pecas)
    fora = AP.pena_angulo((0.0, 0.0), 20.0, 0.0, math.pi / 4, Ret(14, 14, 4, 3), pecas)
    assert dentro > fora


def test_polis_de_todas_as_barras():
    """geo.polis: um contorno por barra da vista (o nome tinha sido reusado e ficavam só os de quem manda)."""
    g = _no()
    novo = AP.aparar(P.projetar(g, "frontal"), g)
    assert len(novo.polis) == len(novo.barras) == 3 and all(p is not None for p in novo.polis)


def test_tubo_de_topo_corta_o_tubo_igual_que_passa():
    """EC detalhe B: o tubo visto de topo (círculo) e o horizontal da mesma seção passando pelo nó — as linhas do
    horizontal param no círculo (nada por dentro dele)."""
    xi = [(0.0, -300.0, 0.0), (-400.0, 0.0, 0.0), (0.0, 0.0, 0.0)]          # o horizontal em 2 trechos
    xj = [(0.0, 300.0, 0.0), (0.0, 0.0, 0.0), (400.0, 0.0, 0.0)]           # contínuos (tampa aberta no nó)
    an = [_anel(xi[0], (0, 1, 0), 100, 100), _anel(xi[1], (1, 0, 0), 100, 100), _anel(xi[2], (1, 0, 0), 100, 100)]
    g = P.Geo3D([1, 2, 3], np.array(xi), np.array(xj), an, [(True, True), (True, False), (False, True)],
                [[], [], []])
    novo = AP.aparar(P.projetar(g, "frontal"), g)
    assert sorted((a, b) for a, b, _ in novo.aparadas) == [(2, 1), (3, 1)]
    xs = np.asarray(novo.contorno)[np.asarray(novo.dono) > 0].reshape(-1, 2)[:, 0]
    assert ((xs <= -50.0 + 1e-6) | (xs >= 50.0 - 1e-6)).all()


def test_diagonal_que_passa_na_frente_nao_se_apara():
    """skid I: a diagonal fora do plano sai do nó para o lado de quem vê — onde ela sai do contorno da viga já está
    na frente dela: fica inteira (a viga é que fica oculta atrás)."""
    xi = [(-500.0, 0, 0), (0.0, 0, 0)]
    xj = [(500.0, 0, 0), (100.0, -600.0, 100.0)]                  # frontal: quem vê está em −Y
    an = [_anel(xi[0], (1, 0, 0), 40, 40), _anel(xi[1], (1, -6, 1), 30, 30)]
    g = P.Geo3D([1, 2], np.array(xi), np.array(xj), an, [(True, True)] * 2, [[], []])
    geo = P.projetar(g, "frontal")
    novo = AP.aparar(geo, g)
    assert novo.aparadas == [] and len(novo.contorno) == len(geo.contorno)
    atras = P.Geo3D([1, 2], np.array(xi), np.array([xj[0], (100.0, 600.0, 100.0)]), an, [(True, True)] * 2, [[], []])
    assert [(a, b) for a, b, _ in AP.aparar(P.projetar(atras, "frontal"), atras).aparadas] == [(2, 1)]
