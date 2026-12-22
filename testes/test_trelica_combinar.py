"""Combinar em treliça (pedido de 18/dez): barras soltas — inclusive os pedaços que vêm do SOLIDWORKS, um membro por
perfil e linhas partidas — são reconhecidas como Treliça (banzos, montantes, diagonais, planta, passo, seção, pontas,
perfil/orientação/inserção/excentricidade por função) e viram a feature Treliça-N editável; o que não é treliça
regular é recusado com o motivo e nada muda; cargas, apoios e ligações com o resto do modelo ficam."""
import itertools

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import modelador as M
from nucleo import perfil_3d as P3
from nucleo import trelica3d as T3
from nucleo import trelica_combinar as C
from nucleo import trelica_geo as TG
from nucleo import trelica_reconhecer as R

L1 = 'L 1.1/2"x1/8"'
U3 = 'U 3"x1.1/2"x1/8"'
CASO_A = dict(tubos=4, b0=300.0, h0=300.0, planta="passo", planta_n=2, p_banzo=L1, p_montante=L1, p_diagonal=L1,
              p_planta=L1, i_banzo="vertice")
CASO_B = dict(tubos=2, h0=300.0, p_banzo=U3, p_montante=L1, p_diagonal=L1)
# ref_h: a treliça plana deitada volta com a linha no banzo de baixo (22/dez) — mesma geometria, linha em outro lugar
# (test_trelica_canto_sentido confere)
IGNORAR = ("barras", "linhas", "t", "nome", "_perdidas", "ref_h")


def trelica(comp=3000.0, **par):
    m = M.novo_modelo()
    ln = S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (comp, 0, 0))
    base = dict(painel=500.0, padrao="warren_m", pontas="nenhuma")
    return m, T3.nova(m, "linha", [ln["id"]], **{**base, **par})


def soltar(m, t) -> list[int]:
    """Tira a feature (as barras ficam no modelo, soltas — como depois de importar do SOLIDWORKS sem marcador)."""
    T3.lista(S.esboco_do_modelo(m)).remove(t)
    return list(t["barras"])


def diferencas(t2: dict, t: dict) -> dict:
    out = {}
    for k in t:
        if k in IGNORAR or (k == "b0" and int(t["tubos"]) == 2):       # plana: a largura não entra
            continue
        a, b = t2.get(k), t[k]
        if isinstance(b, float) and isinstance(a, (int, float)) and abs(a - b) < 1e-6:
            continue
        if a != b:
            out[k] = (a, b)
    return out


def solidos(m, fs) -> list:
    """Centro e tamanho do sólido de cada barra (geometria + perfil + orientação + inserção + excentricidade)."""
    out = []
    for f in fs:
        P = np.vstack(P3.solido(m, f)[0])
        q = sorted([tuple(m.juntas[m.barras[f]["i"]]), tuple(m.juntas[m.barras[f]["j"]])])
        out.append((tuple(np.round(q[0], 1)), tuple(np.round(q[1], 1)), tuple(np.round(P.mean(axis=0), 1)),
                    round(float(np.ptp(P, axis=0).sum()), 1)))
    return sorted(out)


@pytest.mark.parametrize("caso", ["A", "B"])
def test_os_dois_casos_combinados_ficam_iguais_ao_original(caso):
    m, t = trelica(**(CASO_A if caso == "A" else CASO_B))
    antes, fs = solidos(m, t["barras"]), soltar(m, t)
    r = C.reconhecer(m, fs)
    assert not r["avisos"] and "painéis de 500 mm" in r["resumo"]
    t2 = C.combinar(m, fs, r["par"], r["a"], r["b"])
    assert t2["nome"] == "Treliça-1" and T3.lista(S.esboco_do_modelo(m)) == [t2]
    assert diferencas(t2, t) == {} and solidos(m, t2["barras"]) == antes
    T3.editar(m, t2["nome"], painel=750.0, p_diagonal="Pipe50STD")    # editável e regenerável como as outras
    assert round(np.linalg.norm(r["b"] - r["a"]) / 750.0) == 4 and \
        {m.barras[f]["secao"] for f in t2["barras"]} >= {"Pipe50STD"}


@pytest.mark.parametrize("n,padrao,faces,planta,pontas,rot", [
    (2, "x", "todas", "nenhum", "ambas", 0.0), (2, "pratt", "todas", "nenhum", "nenhuma", 30.0),
    (2, "warren", "todas", "nenhum", "inicio", -45.0), (3, "howe", "todas", "nenhum", "fim", 0.0),
    (3, "simples", "laterais", "nenhum", "nenhuma", 15.0), (4, "x", "horizontais", "extremos", "nenhuma", 0.0),
    (4, "warren", "todas", "todos", "ambas", 20.0), (4, "pratt", "laterais", "passo", "nenhuma", 0.0)])
def test_reconhece_padroes_faces_planta_pontas_e_giro(n, padrao, faces, planta, pontas, rot):
    """Treliça inclinada, linhas partidas e sentido invertido, com ruído de 0,1 mm (SOLIDWORKS): mesmos parâmetros."""
    a, b = np.array([100.0, 200, 300]), np.array([3100.0, 1200, 800])
    par = dict(tubos=n, b0=400.0, h0=300.0, painel=500.0, padrao=padrao, rot=rot, faces_d=faces, planta=planta,
               planta_n=2, pontas=pontas, recuo0=50.0 if pontas != "nenhuma" else 0.0,
               recuo1=-40.0 if pontas != "nenhuma" else 0.0)
    rng = np.random.default_rng(3)
    obs = []
    for x, y, p in R.gerar(a, b, par):
        pedacos = [(x, (x + y) / 2), ((x + y) / 2, y)] if p == "banzo" and np.linalg.norm(y - x) > 100 else [(y, x)]
        obs += [(q0 + rng.uniform(-0.1, 0.1, 3), q1 + rng.uniform(-0.1, 0.1, 3)) for q0, q1 in pedacos]
    g = R.geometria(obs)
    for k in ("tubos", "padrao", "planta", "pontas", "faces_d"):
        assert g["par"][k] == par[k], k
    if planta == "passo":
        assert g["par"]["planta_n"] == 2
    assert g["par"]["h0"] == pytest.approx(300.0, abs=1.0)
    assert g["par"]["rot"] == pytest.approx(rot, abs=0.5) or n == 4                  # caixão: giro de 90° em 90°
    assert R.iguais(np.array([np.r_[x, y] for x, y, _ in g["segs"]]),
                    np.array([np.r_[x, y] for x, y, _ in R.gerar(a, b, par)]), 2.0)[0]


def test_giro_inclusao_e_excentricidade_por_funcao():
    m, t = trelica(comp=2000.0, **{**CASO_A, "g_diagonal": 90.0, "e_diagonal": 12.0, "g_montante": 180.0})
    antes, fs = solidos(m, t["barras"]), soltar(m, t)
    t2 = C.combinar(m, fs)
    assert diferencas(t2, t) == {} and solidos(m, t2["barras"]) == antes


@pytest.mark.parametrize("estrago, motivo", [
    ("passo", "passo irregular"), ("perfil", "perfis diferentes"), ("solta", "fora do padrão"),
    ("diagonal", "padrão"), ("poucas", "escolha as barras")])
def test_nao_trelica_e_recusada_sem_mexer_no_modelo(estrago, motivo):
    m, t = trelica(**CASO_B)
    fs = soltar(m, t)
    J = m.juntas
    if estrago == "passo":                                    # um montante fora do lugar (painéis desiguais)
        f = next(f for f in fs if abs(J[m.barras[f]["i"]][0] - 1000) < 1 and abs(J[m.barras[f]["j"]][0] - 1000) < 1)
        for k in ("i", "j"):                                  # (o nó leva junto banzos e diagonais)
            J[m.barras[f][k]] = J[m.barras[f][k]] + [60.0, 0, 0]
    elif estrago == "perfil":
        f = next(f for f in fs if m.barras[f]["secao"].startswith("L"))
        from nucleo.edicao.secoes import secao_para
        m.barras[f]["secao"] = secao_para(m, "Pipe50STD")
    elif estrago == "solta":
        fs += M.importar_linhas(m, [((1000, 0, 150), (1000, 900, 150))], m.barras[fs[0]]["secao"])
    elif estrago == "diagonal":                               # uma diagonal no sentido errado
        f = next(f for f in fs if abs(J[m.barras[f]["i"]][0] - J[m.barras[f]["j"]][0]) > 1 and
                 abs(J[m.barras[f]["i"]][2] - J[m.barras[f]["j"]][2]) > 1)
        a, b = J[m.barras[f]["i"]], J[m.barras[f]["j"]]
        fs = [g for g in fs if g != f] + M.importar_linhas(m, [((a[0], 0, b[2]), (b[0], 0, a[2]))], m.barras[f]["secao"])
    else:
        fs = fs[:2]
    estado = (dict(m.barras), len(S.esboco_do_modelo(m)["linhas"]))
    with pytest.raises(ValueError, match=motivo):
        C.combinar(m, fs)
    assert (dict(m.barras), len(S.esboco_do_modelo(m)["linhas"])) == estado and not T3.lista(S.esboco_do_modelo(m))


def test_cargas_apoios_e_ligacao_com_o_resto_ficam():
    m, t = trelica(**CASO_B)
    J = m.juntas
    fs = soltar(m, t)
    no = next(j for j, c in J.items() if np.allclose(c, (1500, 0, 150)))         # banzo de cima, no meio
    pe = next(j for j, c in J.items() if np.allclose(c, (0, 0, -150)))
    viga = M.importar_linhas(m, [((1500, 0, 150), (1500, 2000, 150))], m.barras[fs[0]]["secao"])[0]
    M.definir_apoio(m, pe, (True, True, True, False, False, False))
    M.carga_nodal(m, "DEAD", no, (0, 0, -1000.0, 0, 0, 0))
    banzo = next(f for f in fs if {tuple(J[m.barras[f][k]]) for k in ("i", "j")} == {(1500.0, 0, 150.0),
                                                                                      (2000.0, 0, 150.0)})
    M.carga_distribuida(m, "DEAD", banzo, "Gravity", 2.0)
    t2 = C.combinar(m, fs)
    assert not t2.get("_perdidas")
    assert m.barras[viga]["i"] in {m.barras[f][k] for f in t2["barras"] for k in ("i", "j")}   # viga ainda ligada
    assert any(np.allclose(J[j], (0, 0, -150)) and r[0] for j, r in m.restricoes.items())
    p = m.padroes["DEAD"]
    assert any(np.allclose(J[j], (1500, 0, 150)) and F[2] == -1000.0 for j, F in p.nos)
    cb = [c for c in p.barras if c.barra in t2["barras"]]
    assert len(cb) == 1 and {tuple(J[m.barras[cb[0].barra][k]]) for k in ("i", "j")} == {(1500.0, 0, 150.0),
                                                                                         (2000.0, 0, 150.0)}


def test_marcador_do_solidworks():
    m, t = trelica(**CASO_B)
    mk = C.marcadores(m)
    assert set(mk) == set(t["barras"])
    assert {v.split(" · ")[1] for v in mk.values()} == {"banzo", "montante", "diagonal"}
    assert C.ler_marcador("Treliça-1 · banzo · U 76.2x38.1x3.175") == ("Treliça-1", "banzo")
    assert C.ler_marcador("Membro estrutural1") is None and C.ler_marcador("W250 · algo") is None


def test_todos_os_padroes_da_trelica_voltam():
    """Cada padrão × nº de banzos gerado pelo programa, solto e combinado, dá os mesmos parâmetros geométricos."""
    for n, padrao in itertools.product((2, 3, 4), TG.PADROES):
        m, t = trelica(comp=2000.0, tubos=n, b0=300.0, h0=250.0, padrao=padrao)
        r = C.reconhecer(m, soltar(m, t))
        assert {k: r["par"][k] for k in ("tubos", "padrao")} == {"tubos": n, "padrao": padrao}
