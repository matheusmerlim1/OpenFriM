"""Regerar feature (Andaime, Pega viga, Mão francesa) mais rápido no modelo grande (rodada 3 de tempo, 17/dez: no
andaime com pega viga e mão francesa de 6 900 barras, editar o Andaime-1 levava 7–11 s → 2,3 s; seis edições
14,6 → 6,3 s, modelo bit a bit igual): nós novos de importar_linhas num índice que cresce (antes a matriz de todos
os nós era refeita a cada nó), barras antigas refeitas só depois de partir uma, apoio dos pés e barras da viga do
pega viga por filtro largo numpy + o mesmo teste exato, nó solto removido sem varrer o modelo. Cada troca confere
com a conta antiga (copiada aqui) e por contagem."""
import numpy as np
import pytest

from nucleo import modelador as M
from nucleo import pega_viga as PV
from nucleo import trelica3d as T3
from nucleo.edicao import filtro_geo as FG
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.constantes import _proximo


def _adicionar_no_antigo(m, x, y, z, tol=0.5):
    p = np.array([x, y, z], float)
    if m.juntas:
        ks = list(m.juntas)
        for k in FG.perto(FG.pontos(m.juntas.values()), p, tol):
            if np.linalg.norm(m.juntas[ks[k]] - p) <= tol:
                return ks[k]
    j = _proximo(m.juntas)
    m.juntas[j] = p
    return j


def _pontos_aleatorios(n=600, semente=3):
    r = np.random.default_rng(semente)
    base = r.uniform(-5000, 5000, (n // 3, 3)).round(1)
    pts = [base[k % len(base)] + r.uniform(-0.6, 0.6, 3) * (k % 4 == 0) for k in range(n)]   # repetidos e quase
    return pts + [base[0] + np.array([1.0, 0, 0]), base[1] + np.array([0, 0.5, 0])]          # na tolerância exata


def test_nos_novos_iguais_ao_adicionar_no():
    m1, m2 = M.novo_modelo(), M.novo_modelo()
    for m in (m1, m2):
        m.juntas = {7: np.zeros(3), 3: np.array([10.0, 0, 0])}       # chaves fora de ordem
    idx = NB._NosNovos(m2)
    for tol in (0.5, 1.0):
        a = [_adicionar_no_antigo(m1, *p, tol=tol) for p in _pontos_aleatorios()]
        b = [idx.no(*p, tol=tol) for p in _pontos_aleatorios()]
        assert a == b
    assert list(m1.juntas) == list(m2.juntas)
    assert all(np.array_equal(m1.juntas[k], m2.juntas[k]) for k in m1.juntas)


def test_importar_linhas_sem_refazer_a_matriz_por_no(monkeypatch):
    n = {"pontos": 0}
    orig = NB.pontos

    def conta(seq):
        n["pontos"] += 1
        return orig(seq)
    monkeypatch.setattr(NB, "pontos", conta)
    m = M.novo_modelo()
    s = M.secao_para(m, "W310X38.7")
    linhas = [((x, 0.0, 0.0), (x, 0.0, 3000.0)) for x in range(0, 40000, 1000)] + \
             [((0.0, 0.0, z), (39000.0, 0.0, z)) for z in (1000.0, 2000.0)]
    fs = NB.importar_linhas(m, linhas, s)
    assert len(fs) == 38 + 2 * 3 + 2            # verticais das pontas partidas pelas horizontais
    assert n["pontos"] <= 8                     # antes: 2 por trecho (+ 2 por nó novo no fim) — centenas


def test_nos_perto_de_igual_ao_laco_antigo():
    juntas = {k + 1: p for k, p in enumerate(_pontos_aleatorios(300))}
    pes = [juntas[5], juntas[40] + np.array([0.999, 0, 0]), juntas[90] + np.array([1.0, 0, 0]),
           np.array([1e5, 0, 0])]
    antigo = [j for j, c in juntas.items() if any(np.linalg.norm(c - p) <= 1.0 for p in pes)]
    assert FG.nos_perto_de(juntas, pes, 1.0) == antigo and len(antigo) >= 3


def _barras_da_viga_antiga(m, t, fora=()):
    a, b = PV.eixo(t)[:2]
    L = float(np.linalg.norm(b - a))
    u = (b - a) / L
    fora, out = set(fora), []
    from nucleo.ligar_tubos import eh_ligacao
    for f, x in m.barras.items():
        if f in fora or eh_ligacao(m, f):
            continue
        ps = [np.asarray(m.juntas[x[q]], float) - a for q in ("i", "j")]
        if all(np.linalg.norm(np.cross(p, u)) <= PV.TOL and -PV.TOL <= float(p @ u) <= PV.TOL + L for p in ps):
            out.append(f)
    return out


def test_pega_viga_barras_da_viga_e_regerar_iguais():
    m = M.novo_modelo()
    s = M.secao_para(m, "W310X38.7")
    f = M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 3000.0), M.adicionar_no(m, 6000.0, 0, 3000.0), s)
    for dz in (0.999, 1.0, 1.001, 0.5):                         # barras quase no eixo (limite da tolerância)
        M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 3000.0 + dz), M.adicionar_no(m, 6000.0, 0, 3000.0 + dz), s)
    M.adicionar_barra(m, M.adicionar_no(m, -1.0, 0, 3000.0), M.adicionar_no(m, 6001.0, 0, 3000.0), s)
    t = T3.nova(m, PV.TIPO, [], **PV.dados_da_barra(m, f))
    for fora in ((), t["barras"]):
        assert PV.barras_da_viga(m, t, fora) == _barras_da_viga_antiga(m, t, fora)
    antes = len(m.juntas)
    T3.editar(m, t["nome"], pv_n=4)
    assert PV.barras_da_viga(m, t, t["barras"]) == _barras_da_viga_antiga(m, t, t["barras"])
    T3.apagar(m, t["nome"])                                     # nós soltos saem (remover_no sem varrer)
    assert len(m.juntas) <= antes and all(
        any(j in (b["i"], b["j"]) for b in m.barras.values()) for j in m.juntas)


def test_remover_no_solto_igual(monkeypatch):
    m = M.novo_modelo()
    j = M.adicionar_no(m, 0, 0, 0)
    M.definir_apoio(m, j, (True,) * 6)
    m.padroes["DEAD"].nos.append((j, np.ones(6)))
    NB.remover_no(m, j, solto=True)
    assert j not in m.juntas and j not in m.restricoes and not m.padroes["DEAD"].nos


@pytest.mark.parametrize("tol", [0.5, 1.0])
def test_nos_no_eixo_superconjunto(tol):
    juntas = {k + 1: p for k, p in enumerate(_pontos_aleatorios(400, 5))}
    a, b = np.array([-5000.0, -100, 20]), np.array([5000.0, 200, -30])
    L = float(np.linalg.norm(b - a))
    u = (b - a) / L
    for k in range(50):                                         # pontos em cima do eixo e no limite
        juntas[1000 + k] = a + u * (L * k / 49) + np.cross(u, [0, 0, 1]) / np.linalg.norm(np.cross(u, [0, 0, 1])) * (tol * (k % 3) / 2)
    exatos = {j for j, p in juntas.items() if np.linalg.norm(np.cross(p - a, u)) <= tol and -tol <= (p - a) @ u <= L + tol}
    assert exatos and exatos <= FG.nos_no_eixo(juntas, a, u, L, tol)
