"""KL pela flambagem global com partes independentes (23/dez): num modelo com estruturas sem nó em comum, cada barra
usa o λ da SUA parte (nucleo.flambagem_partes) — antes o 1º modo do modelo inteiro (o da parte mais fraca) entrava
no KL de todas as barras. Cada parte tem de sair igual ao modelo só com ela; modelo de uma parte, como antes."""
import numpy as np
import pytest

from nucleo import flambagem_partes as FP
from nucleo import modelador as M
from nucleo.projeto import Projeto
from nucleo.solver import flambagem_elastica


def _portico(m, x0, perfil, H, B, P):
    """Pórtico plano em y = x0 (2 pilares engastados + viga), compressão P (N) no topo de cada pilar."""
    sec = perfil
    if sec not in m.secoes:
        m.secoes[sec] = M.secao_catalogo(perfil, "A36")
        m.secoes[sec]["SectionName"] = sec
    n = [M.adicionar_no(m, *q) for q in ((0, x0, 0), (0, x0, H), (B, x0, H), (B, x0, 0))]
    fs = [M.adicionar_barra(m, n[i], n[j], sec) for i, j in ((0, 1), (1, 2), (2, 3))]
    for k in (0, 3):
        M.definir_apoio(m, n[k], M.APOIOS["Engaste"])
    for k in (1, 2):
        M.carga_nodal(m, "P", n[k], (0.02 * P, 0, -P, 0, 0, 0))
    return fs


def _modelo(tmp_path, partes, nome):
    m = M.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["P"] = M.Padrao("P")
    fs = [_portico(m, *p) for p in partes]
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
    m.combos["C2"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 0.6)]}
    m.verificacao = {"Norma": "NBR 8800:2008", "KLGlobal": "Sim"}
    d = tmp_path / nome
    d.mkdir()
    return Projeto.abrir(M.escrever_s2k(m, d / "m.$2k"), d / "trab"), fs


A = (0.0, "W150X13", 4000.0, 5000.0, 150e3)          # pórtico esbelto: λ baixo
B = (8000.0, "W310X38.7", 3000.0, 4000.0, 120e3)     # pórtico robusto: λ alto


def test_cada_parte_igual_ao_modelo_isolado(tmp_path):
    pj, (fa, fb) = _modelo(tmp_path, [A, B], "junto")
    ra = pj.verificar_aisc("1a", motor="interno")
    rod = pj.rodadas[("C1", "flamb")]
    assert rod.final.partes and len(rod.final.partes["lambdas"]) == 2
    for part, fs in ((A, fa), (B, fb)):
        pi, (fi,) = _modelo(tmp_path, [part], f"so{len(fs)}{part[1]}")
        ri = pi.verificar_aisc("1a", motor="interno")
        assert pi.rodadas[("C1", "flamb")].final.partes is None
        for f, g in zip(fs, fi):
            kj, ki = ra[f]["detalhes"].get("kl_global"), ri[g]["detalhes"].get("kl_global")
            assert (kj is None) == (ki is None)
            if ki:
                for c in ("lambda", "KL3", "KL2", "N"):
                    assert kj[c] == pytest.approx(ki[c], rel=1e-9), (f, c)
                assert kj["partes"] == 2 and "partes" not in ki
            assert ra[f]["razao"] == pytest.approx(ri[g]["razao"], rel=1e-9)
            assert ra[f]["combo"] == ri[g]["combo"]
    lam_a = ra[fa[0]]["detalhes"]["kl_global"]["lambda"]
    lam_b = ra[fb[0]]["detalhes"]["kl_global"]["lambda"]
    assert lam_a < lam_b                                       # o λ do pórtico robusto não é o do esbelto
    assert min(m[0] for m in rod.modos) == pytest.approx(min(rod.final.partes["lambdas"]), rel=1e-9)


def test_uma_parte_como_antes(tmp_path):
    pj, (fa,) = _modelo(tmp_path, [A], "um")
    r = pj.verificar_aisc("1a", motor="interno")
    rod = pj.rodadas[("C1", "flamb")]
    assert rod.final.partes is None
    mod = pj.malha("C1")[0]
    lam, vec = flambagem_elastica(mod)
    lam2, vec2, partes = FP.flambagem(mod)
    assert partes is None and np.array_equal(lam, lam2) and np.array_equal(vec, vec2)
    k = r[fa[0]]["detalhes"]["kl_global"]
    assert set(k) == {"kx", "ky", "kz", "KL3", "KL2", "Lz", "lambda", "N", "L"}
    assert k["lambda"] == min(x for x, _ in rod.modos if x > 0)


def test_rotulos_apoio_nao_une_e_link_une(tmp_path):
    pj, _ = _modelo(tmp_path, [A, B], "rot")
    mod = pj.malha("C1")[0]
    from nucleo.flambagem_esparsa import matrizes
    K, _, _ = matrizes(mod, np.zeros(len(mod.barras)))
    lab = FP.rotulos_nos(mod, K)
    assert sorted(set(lab.tolist())) == [0, 1]
    m = pj.sap                                                  # link entre os dois pórticos: uma parte só
    ns = sorted(m.juntas)
    a = next(n for n in ns if m.juntas[n][1] == 0 and m.juntas[n][2] > 0)
    b = next(n for n in ns if m.juntas[n][1] == 8000 and m.juntas[n][2] > 0)
    M.adicionar_link(m, a, b, M.prop_link_para(m, [True] * 6))
    pj.atualizar()
    mod = pj.malha("C1")[0]
    K, _, _ = matrizes(mod, np.zeros(len(mod.barras)))
    assert set(FP.rotulos_nos(mod, K).tolist()) <= {0, -1}


def test_memoria_mostra_o_lambda_de_cada_parte(tmp_path):
    from nucleo.detalhes_verificacao import entradas_kl
    from nucleo.memoria_calculo.criterios import kl_partes
    pj, (fa, fb) = _modelo(tmp_path, [A, B], "mem")
    r = pj.verificar_aisc("1a", motor="interno")
    linhas = kl_partes(r)
    assert linhas[0][0] == "Partes independentes" and linhas[0][1].startswith("2 estruturas sem nó em comum")
    assert [x for x, _ in linhas[1:]] == ["λ da parte 1", "λ da parte 2"]
    ka = r[fa[0]]["detalhes"]["kl_global"]
    assert ka["parte"] == 1 and ("Parte independente do modelo (sem nó em comum)", 1, "/ 2") in entradas_kl(
        r[fa[0]]["detalhes"])
    pu, (fu,) = _modelo(tmp_path, [A], "mem1")
    ru = pu.verificar_aisc("1a", motor="interno")
    assert kl_partes(ru) == [] and not any("Parte" in e[0] for e in entradas_kl(ru[fu[0]]["detalhes"]))
