"""Abraçadeiras em lote por combinação (18/dez, nucleo.abracadeiras_lote): o resultado de nucleo.abracadeiras.verificar
tem de ser IGUAL (==, bit a bit) ao do laço antigo — uma linha (dict) de cada vez, nucleo.abracadeiras._pontas/
esforcos/avaliar, tubos_en12811.acumular e feixe_conjunto.acumular_pa — nos casos: abraçadeiras que giram (tubos
afastados, barras de ligação), rígidas (m.abracadeiras_rigidas), feature sem afastamento (contraventamento), feixe
em ação conjunta (PA_F) e a transversal mantida rígida. Mais a busca do tubo de cada barra com tubos inclinados."""
import time
from types import SimpleNamespace

import numpy as np

from nucleo import abracadeira_giro as AG
from nucleo import abracadeiras as AB
from nucleo import feixe_conjunto as FC
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo import tubos_en12811 as TE
from nucleo.projeto import Projeto
from testes.test_abracadeira_giro import _andaime_vento
from testes.test_abracadeiras import _contrav
from testes.test_abracadeiras_rapido import _antigo
from testes.test_feixe_conjunto import _balanco
from testes.test_ligar_excentricidade import _feixe_e_transversal


def _verificar_antigo(proj, combos, classe="B", gama_f=1.5, gama_m=1.1):
    """O laço de nucleo.abracadeiras.verificar antes do lote (17/dez), como referência."""
    m = proj.sap
    giro = AG.giram(m)
    rig = AG.rigidas(m) if giro else set()
    abs_ = AB.abracadeiras(m)
    pior, pior_t, pior_pa, btub = {}, {}, {}, TE.barras_tubo(m)
    eix = AB.Eixos(m)
    for c in combos:
        rod = proj.rodadas.get((c, "1a")) or proj.rodar(c, "1a", "interno")
        linhas = proj.esforcos(rod)
        pontas = AB._pontas(linhas)
        TE.acumular(pior_t, m, linhas, c, btub, gama_f, gama_m)
        FC.acumular_pa(pior_pa, m, linhas, c, btub, classe, gama_f, gama_m)
        for i, ab in enumerate(abs_):
            gira = giro and ab.get("ligacao") not in rig
            e = AB.esforcos(m, ab, pontas, momentos=not gira, eixos=eix)
            r = AB.avaliar(ab["tipo"], e, classe, gama_f, gama_m, giro=gira)
            if giro and not gira:
                mom = f"{AG.AVISO_RIGIDA} (MB = {r['Ed']['MB']:.3f}, MT = {r['Ed']['MT']:.3f} kN·m)"
                r["aviso"] = "; ".join(x for x in (mom, r["aviso"]) if x)
            if i not in pior or r["razao"] > pior[i]["razao"]:
                pior[i] = {**{x: ab[x] for x in ("no", "tipo", "feature", "papel2")},
                           "tubo2": [f for f, _ in ab["tubo2"]], "combo": c, "tubos": e["tubos"], **r}
    return {"abracadeiras": [pior[i] for i in range(len(abs_))] + [pior_pa[f] for f in sorted(pior_pa)],
            "classe": classe, "gama_f": gama_f, "gama_m": gama_m, "combos": list(combos), "norma": AB.NORMA,
            "giro": giro, "tubos_en": TE.resultado(pior_t, combos, gama_f, gama_m) if pior_t else None}


def _mais_combos(m, base):
    """Combinações extras com fatores diferentes por padrão (a pior troca de combinação entre as abraçadeiras)."""
    nomes = [base]
    for k, fs in enumerate(((1.0, -1.5, 0.5), (2.0, 0.2, -1.0), (0.3, 1.2, 2.0))):
        M.definir_combinacao(m, f"X{k}", list(zip(m.padroes, fs)))
        nomes.append(f"X{k}")
    return nomes


def _igual(p, combos):
    novo = AB.verificar(p, combos)
    ref = _verificar_antigo(p, combos)
    assert novo == ref
    return novo


def test_andaime_afastado_giram_e_rigidas_igual_ao_antigo(tmp_path):
    for rig in (False, True):
        m, p = _andaime_vento(tmp_path, rigidas=rig, nome=f"a{int(rig)}")
        res = _igual(p, _mais_combos(m, "D"))
        assert res["giro"] is (not rig) and len(res["abracadeiras"]) > 50 and res["tubos_en"]["tubos"]
        assert len({x["combo"] for x in res["abracadeiras"]}) > 1


def test_contraventamento_sem_afastamento_igual_ao_antigo(tmp_path):
    p, _ = _contrav(tmp_path)
    res = _igual(p, _mais_combos(p.sap, "W"))
    assert {x["tipo"] for x in res["abracadeiras"]} == {"RA", "SW"}


def test_feixe_conjunto_e_transversal_rigida_igual_ao_antigo(tmp_path):
    m, p, _ = _balanco(tmp_path)
    res = _igual(p, _mais_combos(m, "L"))
    assert any(x["tipo"] == FC.TIPO for x in res["abracadeiras"])
    m2, p2 = _feixe_e_transversal(tmp_path / "b")
    LT.ligar(m2)
    p2 = Projeto(tmp_path / "b" / "q.$2k", tmp_path / "b" / "tq", m2)
    res = _igual(p2, _mais_combos(m2, "L"))
    assert not res["abracadeiras"][0]["giro"]                                # mantida rígida: conta escalar


def test_busca_do_tubo_com_tubos_inclinados_igual_a_barra_a_barra():
    rng = np.random.default_rng(7)
    tubos, juntas, barras = [], {}, {}
    for k in range(60):
        a = rng.uniform(-5000, 5000, 3)
        b = a + rng.normal(size=3) * 3000
        tubos.append((a, b, "x"))
        for s0, s1 in ((0.0, 0.4), (0.4, 1.0), (0.2, 0.7)):                 # barras no eixo (e uma sobreposta)
            juntas[len(juntas)] = a + s0 * (b - a)
            juntas[len(juntas)] = a + s1 * (b - a) + rng.normal(size=3) * 0.3
            barras[len(barras) + 1] = {"i": len(juntas) - 2, "j": len(juntas) - 1}
    for k in range(40):                                                     # soltas
        juntas[len(juntas)] = rng.uniform(-5000, 5000, 3)
        juntas[len(juntas)] = rng.uniform(-5000, 5000, 3)
        barras[len(barras) + 1] = {"i": len(juntas) - 2, "j": len(juntas) - 1}
    tubos.insert(5, tubos[9])                                               # repetido: fica o primeiro
    m = SimpleNamespace(juntas=juntas, barras=barras)
    fs = list(barras)
    t0 = time.perf_counter()
    novo = AB._tubos_das_barras(m, fs, tubos, bloco=13)
    assert time.perf_counter() - t0 < 5.0
    assert novo == [_antigo(m, f, tubos) for f in fs]
    assert novo.count(None) >= 30
