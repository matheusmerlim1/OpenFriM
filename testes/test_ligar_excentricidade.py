"""Excentricidade real dos tubos do andaime (pedido de 16/dez): o feixe de tubos encostados vira uma linha no CENTRO
dos tubos, e o tubo que encosta em qualquer tubo do feixe liga no feixe com a barra de abraçadeira do eixo dele até a
linha do feixe (comprimento e direção reais). Também: pares/paralelos vetorizados dão o mesmo que a busca antiga."""
import numpy as np
import pytest

from nucleo import abracadeiras as AB
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo.projeto import Projeto

D = 48.3
H = 1000.0                                         # N


def _feixe_e_transversal(tmp_path, comp_trav=1000.0, z_trav=149.0):
    """3 tubos Ø48,3 empilhados (z = 0/50/100, de x = 0 a 3000, engastados em x = 0) e uma transversal (em y)
    apoiada em cima do tubo de cima (eixo em z_trav), cruzando em x = 2000, com H em x no cruzamento."""
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", D, tw=3.2)
    for z in (0.0, 50.0, 100.0):
        a = M.adicionar_no(m, 0, 0, z)
        M.adicionar_barra(m, a, M.adicionar_no(m, 3000, 0, z), "T48")
        M.definir_apoio(m, a, M.APOIOS["Engaste"])
    meio = M.adicionar_no(m, 2000, 0, z_trav)
    M.adicionar_barra(m, M.adicionar_no(m, 2000, -comp_trav / 2, z_trav), meio, "T48")
    M.adicionar_barra(m, meio, M.adicionar_no(m, 2000, comp_trav / 2, z_trav), "T48")
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    M.carga_nodal(m, "LIVE", meio, (H, 0, 0, 0, 0, 0))
    M.definir_combinacao(m, "L", [("LIVE", 1.0)])
    return m, Projeto(tmp_path / "p.$2k", tmp_path / "t", m)


def test_tres_empilhados_e_transversal_no_de_cima(tmp_path):
    """Caso real: a linha ficava no tubo de baixo (z = 0) e a transversal em cima (z = 149) não se ligava (> 60 mm).
    Agora a linha fica no meio (z = 50) e a barra de abraçadeira vai de 149 a 50: 99 mm, a distância real."""
    m, _ = _feixe_e_transversal(tmp_path)
    r = LT.ligar(m)
    assert len(r["feixes"]) == 1 and r["feixes"][0][1] == 3
    assert not r["isolados"] and not r["grupos_soltos"] and len(r["barras_novas"]) == 1
    feixe = r["feixes"][0][0]
    assert all(m.juntas[m.barras[f][q]][2] == pytest.approx(50.0) for f in feixe for q in ("i", "j"))
    b = m.barras[r["barras_novas"][0]]
    pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
    assert np.allclose(pi, (2000, 0, 50)) and np.allclose(pj, (2000, 0, 149))   # tubo 1 = feixe (mais comprido)
    assert np.linalg.norm(pj - pi) == pytest.approx(99.0)
    assert not b.get("exc_j")                      # o tubo 2 (transversal) está no próprio eixo
    assert [j for j in m.restricoes if np.allclose(m.juntas[j], (0, 0, 50))]          # o engaste foi junto


def _momentos_da_barra(p, f):
    rod = p.rodar("L", "1a", "interno")
    pontas = AB._pontas(p.esforcos(rod))
    Fi, Mi = AB.no_da_barra(p.sap, f, "i", pontas[f][0])
    Fj, Mj = AB.no_da_barra(p.sap, f, "j", pontas[f][1])
    return pontas, Fi, Mi, Fj, Mj


def test_momento_na_barra_e_f_vezes_e_real(tmp_path):
    """Balanço: H na transversal passa pela barra de abraçadeira (99 mm) até o feixe. Equilíbrio da barra: o momento
    na ponta do feixe é H·e real; na ponta da transversal, ~0 — e a abraçadeira (lado do tubo 2 = transversal) não
    leva o F·e de novo."""
    m, p = _feixe_e_transversal(tmp_path)
    f = LT.ligar(m)["barras_novas"][0]
    pontas, Fi, Mi, Fj, Mj = _momentos_da_barra(p, f)
    assert np.linalg.norm(Fi) == pytest.approx(H / 1e3, rel=1e-3)
    assert np.linalg.norm(Mi + Mj) == pytest.approx(H / 1e3 * 0.099, rel=1e-3)     # kN·m: F × e real
    assert np.linalg.norm(Mj) < 1e-6
    ab = [x for x in AB.abracadeiras(m) if x.get("ligacao") == f][0]
    e = AB.esforcos(m, ab, pontas)
    assert e["MB"] < 1e-6 and e["MT"] < 1e-6 and e["Fs1"] == pytest.approx(H / 1e3 / 3, rel=1e-3)


def test_tubo_2_no_feixe_momento_no_eixo_real(tmp_path):
    """Transversal mais comprida = tubo 1; o feixe é o tubo 2 e a ponta j da barra fica no centro dele. O momento da
    abraçadeira é tomado no eixo REAL do tubo de cima (exc_j = +50 mm em z): H × 49 mm, não H × 99 mm."""
    m, p = _feixe_e_transversal(tmp_path, comp_trav=4000.0)
    f = LT.ligar(m)["barras_novas"][0]
    b = m.barras[f]
    assert np.allclose(m.juntas[b["i"]], (2000, 0, 149)) and np.allclose(m.juntas[b["j"]], (2000, 0, 50))
    assert b["exc_j"] == pytest.approx([0, 0, 50.0])
    pontas, *_ = _momentos_da_barra(p, f)
    ab = [x for x in AB.abracadeiras(m) if x.get("ligacao") == f][0]
    e = AB.esforcos(m, ab, pontas)
    assert e["MT"] * e["tubos"] == pytest.approx(H / 1e3 * 0.049, rel=1e-3)        # por tubo: ÷ 3
    p.sap.barras[f].pop("exc_j")                                                     # sem o ajuste: no centro (99 mm)
    assert AB.esforcos(m, ab, pontas)["MT"] * e["tubos"] == pytest.approx(H / 1e3 * 0.099, rel=1e-3)


def test_excentricidade_gravada_e_lida(tmp_path):
    m, p = _feixe_e_transversal(tmp_path, comp_trav=4000.0)
    f = LT.ligar(m)["barras_novas"][0]
    p.salvar(tmp_path / "exc.$2k")
    from nucleo.conversor_sap import ler_sap
    m2 = ler_sap(tmp_path / "exc.$2k")
    g = [k for k, b in m2.barras.items() if b.get("exc_j")]
    assert len(g) == 1 and m2.barras[g[0]]["exc_j"] == pytest.approx(m.barras[f]["exc_j"])


# ---- otimização: mesmo resultado que a busca antiga (todos os pares em Python) ---------------------------------

def _pares_antigo(tubos, dist_max, sobra):
    geo = LT._geo(tubos)
    out = []
    for i in range(len(geo)):
        for j in range(i + 1, len(geo)):
            r = LT._mais_proximos(*geo[i], *geo[j], sobra)
            if r is None or r[2] > dist_max:
                continue
            s, t, d = r
            vi, vj = abs(geo[i][1][2]) > 0.99, abs(geo[j][1][2]) > 0.99
            out.append((j, t, i, s, d) if vj and not vi or (vi == vj and geo[j][2] > geo[i][2]) else (i, s, j, t, d))
    return out


def _paralelos_antigo(tubos, dist_max, tol=1.0):
    geo = LT._geo(tubos)
    out = []
    for i in range(len(geo)):
        ai, ui, Li = geo[i]
        for j in range(i + 1, len(geo)):
            aj, uj, Lj = geo[j]
            if abs(float(ui @ uj)) < 1 - 1e-6:
                continue
            w = aj - ai
            perp = w - (w @ ui) * ui
            if not tol < float(np.linalg.norm(perp)) <= dist_max:
                continue
            t0, t1 = sorted((float(w @ ui), float((aj + Lj * uj - ai) @ ui)))
            s0, s1 = max(t0, 0.0), min(t1, Li)
            if s1 - s0 > tol:
                out.append((i, j, s0, s1))
    return out


def _andaime_sintetico(nx=8, ny=5, nz=6, passo=2000.0, alt=2000.0):
    """Andaime de tubos soltos (como lido do SOLIDWORKS): montantes, longarinas ao lado (y + D), travessas por cima
    (z + D) e algumas longarinas duplas (feixe) — centenas de tubos, com ruído de 0,2 mm."""
    rng = np.random.default_rng(7)
    t = []
    ru = lambda: rng.uniform(-0.2, 0.2, 3)        # noqa: E731
    for i in range(nx):
        for j in range(ny):
            t.append(((i * passo, j * passo, 0) + ru(), (i * passo, j * passo, nz * alt) + ru()))
    for k in range(1, nz + 1):
        z = k * alt
        for j in range(ny):
            t.append(((-150, j * passo + D, z) + ru(), ((nx - 1) * passo + 150, j * passo + D, z) + ru()))
            if j % 2 == 0:                          # longarina dupla: feixe
                t.append(((-150, j * passo + 2 * D, z) + ru(), ((nx - 1) * passo + 150, j * passo + 2 * D, z) + ru()))
        for i in range(nx):
            t.append(((i * passo + D, -150, z + D) + ru(), (i * passo + D, (ny - 1) * passo + 150, z + D) + ru()))
    return [(np.asarray(a), np.asarray(b)) for a, b in t]


def test_pares_e_paralelos_iguais_a_busca_antiga():
    tubos = _andaime_sintetico()
    assert len(tubos) > 100
    for dm in (60.0, 1.25 * D):
        assert LT.pares(tubos, dm, 200.0) == _pares_antigo(tubos, dm, 200.0)
        assert LT.paralelos(tubos, dm) == _paralelos_antigo(tubos, dm)


def test_andaime_medio_ligado_por_inteiro():
    """Centenas de tubos: todos ligados, feixes = longarinas duplas, uma abraçadeira por cruzamento real."""
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", D, tw=3.2)
    tubos = _andaime_sintetico()
    for a, b in tubos:
        M.adicionar_barra(m, M.adicionar_no(m, *a), M.adicionar_no(m, *b), "T48")
    esperados = len([p for p in _pares_antigo(tubos, 1.25 * D, 200.0)])
    r = LT.ligar(m)
    assert len(r["feixes"]) == 6 * 3 and all(n == 2 for _, n in r["feixes"])    # 6 níveis × 3 longarinas duplas
    assert not r["isolados"] and not r["grupos_soltos"] and r["coincidentes"] == 0
    # cada par real vira uma abraçadeira; a travessa que encosta nos 2 tubos da longarina dupla no mesmo lugar fica
    # com uma só (6 níveis × 3 duplas × 8 travessas)
    assert r["abracadeiras"] == esperados - 6 * 3 * 8


def test_ligar_duas_vezes_nao_duplica(tmp_path):
    m, _ = _feixe_e_transversal(tmp_path)
    LT.ligar(m)
    n = len(m.barras)
    r = LT.ligar(m)
    assert r["barras_novas"] == [] and len(m.barras) == n and not r["isolados"]
