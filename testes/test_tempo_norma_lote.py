"""Verificar norma em lote (nucleo.normas.lote, rodada 9 de tempo, 18/dez): o resultado de cada barra tem de ser o
MESMO (bit a bit, mesmo tipo) do laço antigo — por_barra com um dict por estação e a verificar_barra da norma com
todas as combinações — copiado abaixo como referência. Perfis I, U, tubo, feixe de tubos em ação conjunta e
cantoneira; estações NaN, nulas, empates entre combinações, combinações com acréscimo de 1/3 e seção com divisor nulo."""
import math
import time
from types import SimpleNamespace

import numpy as np
import pytest

from nucleo.conversor_sap import FORMAS_VERIFICADAS
from nucleo.edicao.secoes import secao_catalogo
from nucleo import perfil_editavel as PE
from nucleo.normas import NORMAS
from nucleo.normas import lote as LT
from nucleo.normas.aisc360_16 import Secao
from nucleo.sap.props_sap import de_projeto

PERFIS = ["W150X13", "C75X6.1", "Pipe50XXS", "Pipe100XXS"]


def _modelo(nb: int, ncomb: int, seed: int, nula: bool = False, so: str | None = None):
    """Modelo sintético (barras, seções, materiais, juntas) e os esforços de cada combinação no formato de
    saida_sap.esforcos_colunas (kN, kN·m), com barras ausentes, NaN, zeros e empates entre combinações."""
    rng = np.random.default_rng(seed)
    secoes = {p: secao_catalogo(p, "A36") for p in PERFIS}
    secoes["L100"] = PE.secao("L100", "A36", "L", dict(d=100, bf=100, tf=10, tw=10, r=8))
    secoes["C200"] = PE.secao("C200", "A36", "C", dict(d=200, bf=75, tf=10, tw=6, r=8))
    conj = dict(secoes["Pipe100XXS"], SectionName="FEIXE", Conjunto="sim")
    conj["I22"] = conj["I22"] * 3.0
    conj["Z22"] = conj["Z22"] * 2.0
    secoes["FEIXE"] = conj
    nomes = list(secoes)
    secoes["NULA"] = dict(secoes["Pipe50XXS"], SectionName="NULA", Z33=0.0,       # Mn = 0: divisão por zero
                          FromFile=True)       # como da biblioteca: o SAP2000 (e props_sap.de_projeto) não recalcula
    mats = {"A36": {"E": 200000.0, "nu": 0.3, "Fy": 250.0}}
    for s in secoes.values():
        s["Material"] = "A36"
    juntas, barras = {}, {}
    for f in range(1, nb + 1):
        juntas[2 * f] = np.array([0.0, 0.0, 0.0])
        juntas[2 * f + 1] = np.array([float(rng.choice([800.0, 1500.0, 3000.0, 6000.0])), 0.0, 0.0])
        sc = nomes[int(rng.integers(len(nomes)))] if f > 3 else ("NULA" if nula else nomes[0])
        barras[f] = {"i": 2 * f, "j": 2 * f + 1, "secao": so or sc}
    sap = SimpleNamespace(barras=barras, secoes=secoes, materiais=mats, juntas=juntas)
    combos, base = [], None
    for c in range(ncomb):
        fr, xs = [], []
        for f in range(1, nb + 1):
            if rng.random() < 0.1:
                continue                               # barra sem estações nesta combinação
            n = int(rng.integers(2, 7))
            L = float(juntas[2 * f + 1][0])
            fr += [f] * n
            xs += list(np.linspace(0.0, L, n))
        m = len(fr)
        cols = {k: rng.normal(size=m) * esc for k, esc in
                zip(("P", "V2", "V3", "T", "M2", "M3"), (200.0, 20.0, 20.0, 1.0, 15.0, 40.0))}
        cols["P"][rng.random(m) < 0.05] = 0.0
        cols["M3"][rng.random(m) < 0.05] = 0.0
        cols["M2"][rng.random(m) < 0.003] = np.nan
        if c == 0:
            base = (fr, xs, cols)
        combos.append((f"C{c}", {"frame": fr, "x": xs}, cols))
    if ncomb > 2:                                      # C2 = cópia da C0: empate (vale a 1ª)
        fr, xs, cols = base
        combos[2] = ("C2", {"frame": list(fr), "x": list(xs)}, {k: v.copy() for k, v in cols.items()})
    return sap, combos


def _antigo(sap, combos, norma, metodo, opc):
    """O laço de Projeto.verificar_aisc antes do lote (estacoes_norma + verificar_barra por barra)."""
    func = NORMAS[norma]["func"]
    por = {f: {} for f in sap.barras}
    for nome, est, cols in combos:
        vals = [list(cols[k] * m) for k, m in zip(("P", "V2", "V3", "T", "M2", "M3"), (1e3, 1e3, 1e3, 1e6, 1e6, 1e6))]
        linhas = [{"x": x, "P": P, "V2": V2, "V3": V3, "T": T, "M2": M2, "M3": M3}
                  for x, P, V2, V3, T, M2, M3 in zip(est["x"], *vals)]
        fr = est["frame"]
        k, n = 0, len(fr)
        while k < n:
            f, j = fr[k], k
            while j < n and fr[j] == f:
                j += 1
            por[f].setdefault(nome, []).extend(linhas[k:j])
            k = j
    saida, itens = {}, []
    for f, b in sorted(sap.barras.items()):
        if not por[f]:
            continue
        s = sap.secoes[b["secao"]]
        if str(s.get("Shape", "")) not in FORMAS_VERIFICADAS + (("Angle",) if norma.startswith("AISC 360") or "14762" in norma
                                                                 else ()) + LT.FORMAS_SO_AISC.get(norma[:8], ()):
            continue
        mat = sap.materiais[s["Material"]]
        L = float(np.linalg.norm(sap.juntas[b["j"]] - sap.juntas[b["i"]]))
        sec = Secao.do_sap(de_projeto(s, b["secao"]))     # propriedades com que o SAP2000 dimensiona (r24)
        r = func(sec, mat["E"], mat["nu"], mat["Fy"], L, por[f], metodo, **opc)
        saida[f] = {"secao": b["secao"], "L": L, "Lx": L, "Ly": L, "razao": r.razao, "eq": r.tipo, "combo": r.combo,
                    "estacao": r.estacao, "detalhes": r.detalhes, "metodo": metodo, "norma": norma}
        itens.append((sec, mat["E"], mat["nu"], mat["Fy"], L, f))
    if norma in ("AISC ASD 1989", "API RP 2A-WSD"):   # fa ≥ F'e sem razão (erros-15): etapa comum, como no lote
        from nucleo.normas.instavel import marcar
        marcar(saida)
    if norma.startswith("AISC 360"):                  # cortante (cap. G): etapa comum depois da PMM, como no lote
        LT._cortante(saida, itens, [LT.Combo(n, e, c) for n, e, c in combos], metodo)
    return saida


def _novo(sap, combos, norma, metodo, opc):
    return LT.verificar_modelo(sap, [LT.Combo(n, e, c) for n, e, c in combos], norma, metodo, opc)


def _iguais(a, b) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_iguais(a[k], b[k]) for k in a)
    if isinstance(a, (float, np.floating)):
        return (a == b or (a != a and b != b)) and math.copysign(1, a) == math.copysign(1, b)
    return a == b


CASOS = [(n, m) for n in NORMAS for m in NORMAS[n]["metodos"]]


@pytest.mark.parametrize("norma,metodo", CASOS)
@pytest.mark.parametrize("seed,ncomb", [(1, 5), (2, 1), (3, 3)])
def test_lote_igual_ao_laco_antigo(norma, metodo, seed, ncomb):
    sap, combos = _modelo(160, ncomb, seed)
    opc = {"combos_13": {"C1", "C3"}, "cm": 0.85}
    a, b = _antigo(sap, combos, norma, metodo, opc), _novo(sap, combos, norma, metodo, opc)
    assert a.keys() == b.keys() and a
    for f in a:
        assert _iguais(a[f], b[f]), (f, a[f], b[f])
    if ncomb > 2:
        assert any(r["combo"] for r in a.values())


def test_lote_sem_combinacoes_e_combinacao_repetida():
    sap, combos = _modelo(40, 3, 5)
    opc = {"combos_13": set(), "cm": 0.85}
    assert _novo(sap, [], "AISC 360-16", "ASD", opc) == {}
    rep = [combos[0], combos[1], combos[0]]                 # repetida: estações juntas, como antes
    a, b = _antigo(sap, rep, "AISC 360-16", "ASD", opc), _novo(sap, rep, "AISC 360-16", "ASD", opc)
    assert all(_iguais(a[f], b[f]) for f in a) and a.keys() == b.keys()


@pytest.mark.parametrize("norma", ["AISC 360-16", "NBR 8800:2008", "AISC ASD 1989"])
def test_divisor_nulo_levanta_o_mesmo_erro(norma):
    sap, combos = _modelo(30, 3, 9, nula=True)
    opc = {"combos_13": set(), "cm": 0.85}
    erros = []
    for f in (_antigo, _novo):
        try:
            f(sap, combos, norma, NORMAS[norma]["metodos"][0], opc)
            erros.append(None)
        except Exception as e:  # noqa: BLE001
            erros.append((type(e), str(e)))
    assert erros[0] == erros[1]


def test_tempo_lote_mais_rapido():
    """Limite folgado: o lote tem de ser bem mais rápido que o laço antigo nos tubos de andaime (no modelo de 17 mil
    barras, 3,6 → 0,7 s)."""
    sap, combos = _modelo(3000, 12, 7, so="Pipe50XXS")
    opc = {"combos_13": set(), "cm": 0.85}
    ta = tn = 1e9
    for _ in range(2):
        t = time.perf_counter()
        a = _antigo(sap, combos, "AISC 360-16", "LRFD", opc)
        ta = min(ta, time.perf_counter() - t)
        t = time.perf_counter()
        b = _novo(sap, combos, "AISC 360-16", "LRFD", opc)
        tn = min(tn, time.perf_counter() - t)
    assert all(_iguais(a[f], b[f]) for f in a)
    assert tn < 0.6 * ta, (tn, ta)
