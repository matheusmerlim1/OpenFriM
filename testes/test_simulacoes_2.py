"""Mais simulações pelo programa (09/dez: "simule mais casos, treliça e pórtico com várias cargas"):

- Treliça Pratt (12 m × 3 m) com rótulas pela tabela Barras e apoio de 1º gênero personalizado no PropertyManager —
  forças normais conferidas com o método dos nós resolvido aqui mesmo (independente do programa).
- Pórtico de 2 vãos × 2 pavimentos com peso próprio, permanente, sobrecarga e vento: tipos dos padrões na tabela
  Cargas, combinações geradas pela NBR 8800 no programa, análise de todas, equilíbrio, superposição, simetria,
  verificação da norma (razão refeita com os detalhes) e OpenSees × solver interno.
"""
import numpy as np
import pytest

from testes.test_simulacoes import (XZ, analisar, app, clicar, combinacao, desenhar, distribuida, esf_max,  # noqa: F401
                                    fixar, forca_nos, j, no_em, props)
from nucleo.projeto import opensees_disponivel

PERFIL_TRELICA = "W150X22.5"


def metodo_dos_nos(nos: dict, barras: list, apoios: dict, cargas: dict) -> dict:
    """Treliça plana ideal (x, z): forças normais (+ tração) pelo equilíbrio dos nós. apoios = {nó: (rx, rz)}."""
    ids = list(nos)
    col = {b: k for k, b in enumerate(barras)}
    reac = [(n, d) for n, (rx, rz) in apoios.items() for d, r in ((0, rx), (1, rz)) if r]
    A = np.zeros((2 * len(ids), len(barras) + len(reac)))
    f = np.zeros(2 * len(ids))
    for k, n in enumerate(ids):
        for (a, b), c in col.items():
            if n in (a, b):
                o = b if n == a else a
                d = np.subtract(nos[o], nos[n])
                A[2 * k:2 * k + 2, c] = d / np.linalg.norm(d)
        for i, (nr, d) in enumerate(reac):
            if nr == n:
                A[2 * k + d, len(barras) + i] = 1.0
        f[2 * k:2 * k + 2] = -np.asarray(cargas.get(n, (0.0, 0.0)))
    x = np.linalg.solve(A, f)
    return {b: x[c] for b, c in col.items()}


def test_trelica_pratt_metodo_dos_nos(j):
    """Banzos de 4 × 3 m, altura 3 m, 20 kN em cada nó do banzo superior; todas as barras rotuladas nas duas pontas
    (tabela Barras), apoio fixo à esquerda e móvel em X à direita (Personalizado: U2 U3 R1)."""
    H, P = 3000.0, 20.0
    pts = {"A": (0, 0), "B": (3000, 0), "C": (6000, 0), "D": (9000, 0), "E": (12000, 0),
           "F": (3000, H), "G": (6000, H), "I": (9000, H)}
    barras = [("A", "B"), ("B", "C"), ("C", "D"), ("D", "E"), ("F", "G"), ("G", "I"),      # banzos
              ("A", "F"), ("I", "E"),                                                       # diagonais de apoio
              ("B", "F"), ("C", "G"), ("D", "I"),                                           # montantes
              ("F", "C"), ("I", "C")]                                                       # diagonais (Pratt)
    linhas = []
    for a, b in barras:
        (xa, za), (xb, zb) = pts[a], pts[b]
        linhas.append(((xa, za), float(np.hypot(xb - xa, zb - za)), float(np.degrees(np.arctan2(zb - za, xb - xa)))))
    m = desenhar(j, XZ, linhas, PERFIL_TRELICA)
    m.padroes["DEAD"].peso_proprio = 0.0
    assert len(m.barras) == len(barras)
    # rótulas M2 + M3 nas duas pontas de todas as barras, pela tabela Barras do painel Modelo
    for f in m.barras:
        for campo in ("rel_i", "rel_j"):
            j.editor._marco_desfazer()
            j.editor._definir_campo_barra(f, campo, "M2 + M3 (rótula)") and j.editor._editou()
    assert all(b["rel_i"] and b["rel_j"] for b in m.barras.values())
    fixar(j, [(0, 0, 0)], "Rótula (fixo)")
    j.abrir_carga_clique("apoio")                            # apoio móvel em X: Personalizado
    clicar(j, (12000, 0, 0))
    j.pcc.definir("apoio", "Personalizado")
    j.pcc.definir("gdl", "U2 U3 R1")
    assert j.cc_aplicar()
    forca_nos(j, "P", [(3000, 0, H), (6000, 0, H), (9000, 0, H)], (0, 0, -P))
    combinacao(j)
    rod, = analisar(j)
    # nós da treliça: o 3º eixo (Y) fora do plano; giro dos nós sem rigidez → o programa tem de resolver mesmo assim
    esperado = metodo_dos_nos(pts, barras, {"A": (1, 1), "E": (0, 1)},
                              {n: (0.0, -P) for n in ("F", "G", "I")})
    tab = {}
    for r in j.proj.esforcos(rod):
        tab.setdefault(r["Frame"], []).append(r["P"])
    por_par = {}
    for f, b in m.barras.items():
        a = next(k for k, p in pts.items() if np.allclose(m.juntas[b["i"]], (p[0], 0, p[1])))
        c = next(k for k, p in pts.items() if np.allclose(m.juntas[b["j"]], (p[0], 0, p[1])))
        por_par[(a, c) if (a, c) in esperado else (c, a)] = np.mean(tab[f])
    for par, N in esperado.items():
        assert por_par[par] == pytest.approx(N, abs=1e-3 * P), par           # kN (+ tração)
    assert por_par[("C", "G")] == pytest.approx(-P, rel=1e-3)                 # montante central: comprime P
    assert por_par[("C", "D")] == pytest.approx(1.5 * P * 3000 / H, rel=1e-3)   # banzo inferior: M(nó I)/h


def test_portico_dois_vaos_dois_pavimentos_varias_cargas(j):
    """2 vãos de 6 m, 2 pavimentos de 3,5 m, pilares W250X32.7 engastados e vigas W310X38.7. Padrões: DEAD (peso
    próprio), PERM (3 kN/m), SC (6 kN/m), VENTO (8 kN no 1º e 12 kN no 2º pavimento). Combinações da NBR 8800
    geradas pelo programa."""
    B, H = 6000.0, 3500.0
    pil = [((x, z), H, 90) for x in (0, B, 2 * B) for z in (0, H)]
    vig = [((x, z), B, 0) for z in (H, 2 * H) for x in (0, B)]
    e = j.esb
    m = desenhar(j, XZ, pil + vig, "W250X32.7")
    e.abrir_membro("W310X38.7")                                         # vigas com outro perfil
    e._membro_sel([k for k, ln in enumerate(m.esboco["linhas"]) if abs(ln["a"][2] - ln["b"][2]) < 1])
    e.aplicar_membro()
    assert {b["secao"] for b in m.barras.values()} == {"W250X32.7", "W310X38.7"}
    fixar(j, [(0, 0, 0), (B, 0, 0), (2 * B, 0, 0)], "Engaste")
    meios = [(x + B / 2, 0, z) for z in (H, 2 * H) for x in (0, B)]
    distribuida(j, "PERM", meios, 3.0)
    distribuida(j, "SC", meios, 6.0)
    forca_nos(j, "VENTO", [(0, 0, H)], (8.0, 0, 0))
    forca_nos(j, "VENTO", [(0, 0, 2 * H)], (12.0, 0, 0))
    ed = j.editor
    for nm, t in (("DEAD", "Dead"), ("PERM", "Super Dead"), ("SC", "Live"), ("VENTO", "Wind")):
        ed.m.padroes[nm].tipo = t
        ed._editou()
    ed.cb_norma.setCurrentText("NBR 8800:2008")
    combos = ed._gerar_combos()
    assert len(combos) >= 4
    j._modelo_mudou() if hasattr(j, "_modelo_mudou") else None
    # cada padrão sozinho também (para conferir a superposição)
    for p in ("DEAD", "PERM", "SC", "VENTO"):
        j.cb_combo.setCurrentText(p)
    rods = analisar(j, combos + ["DEAD", "PERM", "SC", "VENTO"])
    por = {r.combo: r for r in rods}
    sv, Ev, gv = props(m, "W310X38.7")
    sp_, _, _ = props(m, "W250X32.7")
    peso = (sv["Area"] * 4 * B + sp_["Area"] * 6 * H) * gv / 1e3      # kN
    carga = {"DEAD": (0.0, peso), "PERM": (0.0, 3.0 * 4 * B / 1e3), "SC": (0.0, 6.0 * 4 * B / 1e3),
             "VENTO": (20.0, 0.0)}
    from nucleo.conversor_sap import expandir
    for c in combos:
        fat = dict(expandir(m, c))
        Fx = sum(f * carga[p][0] for p, f in fat.items())
        Fz = sum(f * carga[p][1] for p, f in fat.items())
        R = j.proj.reacoes(por[c])
        assert sum(r["F1"] for r in R) == pytest.approx(-Fx, abs=1e-6 + 1e-6 * abs(Fx)), c   # equilíbrio
        assert sum(r["F3"] for r in R) == pytest.approx(Fz, rel=1e-6), c
        # superposição: deslocamentos da combinação = Σ fator × deslocamentos de cada padrão (1ª ordem)
        D = sum(f * j.proj.deslocamentos_sap(por[p]) for p, f in fat.items())
        assert j.proj.deslocamentos_sap(por[c]) == pytest.approx(D, rel=1e-6, abs=1e-9), c
    # cargas de gravidade simétricas → reações verticais simétricas; vento → deriva para +X crescendo com a altura
    R = {round(m.juntas[r["Joint"]][0]): r for r in j.proj.reacoes(por["SC"])}
    assert R[0]["F3"] == pytest.approx(R[round(2 * B)]["F3"], rel=1e-6)
    assert R[round(B)]["F3"] > R[0]["F3"]                                # pilar do meio leva mais
    u1 = j.proj.deslocamentos_juntas(por["VENTO"])
    dx = {round(m.juntas[d["Joint"]][2]): d["U1"] for d in u1 if abs(m.juntas[d["Joint"]][0]) < 1e-6}
    assert 0 < dx[round(H)] < dx[round(2 * H)]
    # verificação NBR 8800 pelo programa; a razão sai das fórmulas com os detalhes guardados
    res = j.proj.verificar_aisc("1a", True, "interno")
    j._verificou(res)
    assert set(res) == set(m.barras) and j.aisc
    for f, r in res.items():
        d = r["detalhes"]
        pr = abs(d["Pr"]) / abs(d["Pc"]) if d["Pc"] else 0.0
        mx = abs(d["Mrx"]) / d["Mcx"] if d["Mcx"] else 0.0
        my = abs(d["Mry"]) / d["Mcy"] if d["Mcy"] else 0.0
        esperado = pr + 8 / 9 * (mx + my) if pr >= 0.2 else pr / 2 + mx + my
        assert r["razao"] == pytest.approx(esperado, rel=1e-6), (f, r["eq"])
        assert 0 < r["razao"] < 5
    if opensees_disponivel():                                          # o pior caso também pelo OpenSees
        pior = max(combos, key=lambda c: esf_max(j, por[c], "M3"))
        ro, = analisar(j, [pior], motor="opensees")
        assert esf_max(j, ro, "M3") == pytest.approx(esf_max(j, por[pior], "M3"), rel=2e-3)
        assert sum(r["F3"] for r in j.proj.reacoes(ro)) == pytest.approx(
            sum(r["F3"] for r in j.proj.reacoes(por[pior])), rel=1e-6)
