"""Casca-3 (2): flambagem linear e 2ª ordem (P-Delta) na análise em CASCAS — a rigidez geométrica das cascas pelas
tensões de membrana (nucleo/casca_kg). Antes: 2ª ordem caía em "zero-size array" (sem barras) e a flambagem em
"nenhuma barra comprimida".

Medido (W200X26.6; SAP2000 26 com o mesmo modelo convertido, testes/bateria_sap_casca3 → casca3_sap.json):
- placa quadrada apoiada, compressão uniforme: σcr = 4·π²E/(12(1−ν²))·(t/b)² — malha 16 × 16 +0,33 %, 24 × 24 −0,04 %;
- coluna birrotulada de 3 m: λ casca 712,7 × SAP 714,0 (−0,18 %) × barra 724,4 (−1,6 %; o SAP em cascas também fica
  1,4 % abaixo da barra: a alma flexível da casca) × Euler 728,0;
- viga de 6 m com momento uniforme (FLT): λ casca 52,74 × SAP 52,24 (+0,96 %); a barra não tem FLT (só o normal);
- pilar engastado com 50 kN + 1 kN: amplificação da 2ª ordem casca 1,03674 × SAP 1,03662 × barra 1,03664.
(Com o giro normal do SAP2000 nas cascas — erros-34, nucleo/casca_giro — a coluna foi de 717,2 a 712,7 e a FLT de 53,01
a 52,74: os dois mais perto do SAP.)"""
import json
from pathlib import Path

import numpy as np
import pytest

SAP = json.loads(Path(__file__).with_name("casca3_sap.json").read_text(encoding="utf-8"))


def _placa(n=16, a=1000.0, b=1000.0, t=10.0, E=200000.0, nu=0.3):
    from nucleo.modelo import Modelo, No
    mod, ids = Modelo(), {}
    for j in range(n + 1):
        for i in range(n + 1):
            k = len(mod.nos) + 1
            ids[i, j] = k
            r = [False] * 6
            r[2] = i in (0, n) or j in (0, n)                 # apoio simples nas 4 bordas
            r[0] = i == 0
            r[1] = i == 0 and j == 0
            mod.nos.append(No(k, a * i / n, b * j / n, 0.0, restricao=tuple(r)))
    for j in range(n + 1):                                    # 1 N/mm de compressão na borda x = a
        mod.nos[ids[n, j] - 1].carga = (-b / n * (0.5 if j in (0, n) else 1.0), 0, 0, 0, 0, 0)
    mod.cascas = [{"nos": [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]], "E": E, "nu": nu, "t": t,
                   "tipo": "casca", "area": 1} for j in range(n) for i in range(n)]
    return mod


def test_placa_apoiada_em_compressao_igual_a_teoria():
    from nucleo.flambagem_partes import flambagem
    lam, vec, _ = flambagem(_placa(16), 3, lote=False)
    teo = 4 * np.pi ** 2 * 200000.0 / (12 * (1 - 0.09)) * (10 / 1000) ** 2 * 10      # Ncr (N/mm), k = 4
    assert abs(lam[0] / teo - 1) <= 0.005
    assert abs(lam[1] / (teo * 6.25 / 4) - 1) <= 0.03                                 # 2º modo: m = 2, k = 6,25


def test_kg_simetrica_e_nula_em_translacao_rigida():
    from nucleo.casca_kg import kg_cascas
    mod = _placa(4)
    d = np.zeros((len(mod.nos), 6))
    d[:, 0] = -np.array([n.x for n in mod.nos]) * 1e-6          # encurtamento uniforme (compressão em x)
    KG = kg_cascas(mod, d).toarray()
    assert np.allclose(KG, KG.T, atol=1e-12 * np.abs(KG).max())
    for g in range(3):                                          # translação de corpo rígido: nenhuma força
        u = np.zeros(KG.shape[0])
        u[g::6] = 1.0
        assert np.abs(KG @ u).max() <= 1e-10 * np.abs(KG).max()
    assert KG[2, 2] < 0                                         # compressão: KG negativa (tração +)
    assert kg_cascas(mod, np.zeros_like(d)).nnz == 0


@pytest.mark.parametrize("caso", ["coluna", "flt"])
def test_flambagem_em_cascas_igual_ao_sap(tmp_path, caso):
    from testes import bateria_sap_casca3 as B
    of = B.openfrim(caso, tmp_path)["lam"]
    sap = SAP[caso]["SAP"]["lam"]
    assert abs(of / sap - 1) <= (0.005 if caso == "coluna" else 0.015)
    if caso == "coluna":                                        # e a barra (Euler, eixo fraco) a ~2 %
        assert abs(of / SAP[caso]["OF"]["barras"]["lam"] - 1) <= 0.02


def test_segunda_ordem_em_cascas_igual_ao_sap_e_a_barra(tmp_path):
    from testes import bateria_sap_casca3 as B
    of, sap = B.openfrim("balanco", tmp_path), SAP["balanco"]["SAP"]
    amp, amp_sap = of["U1_2a"] / of["U1_1a"], sap["U1_2a"] / sap["U1_1a"]
    assert abs(amp / amp_sap - 1) <= 3e-4
    bar = SAP["balanco"]["OF"]["barras"]
    assert abs(amp / (bar["U1_2a"] / bar["U1_1a"]) - 1) <= 3e-4
    assert abs(of["U1_1a"] / sap["U1_1a"] - 1) <= 0.005


def test_segunda_ordem_em_cascas_sem_barra_fecha_o_equilibrio(tmp_path):
    """Sem barra (todas viram cascas) a lista de normais é vazia: a convergência vai pelos deslocamentos."""
    from nucleo import casca_config as CC, equilibrio as EQ
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes import bateria_sap_casca3 as B
    m, _ = B.modelo("balanco")
    CC.definir_modelo(m, "cascas")
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "b.$2k"), tmp_path / "c")
    rod = pj.rodar("C1", "2a", "interno")
    mod = pj.malha("C1")[0]
    assert len(mod.barras) == 0 and rod.final.esforcos.shape[0] == 0
    assert EQ.exato(mod, rod.final) <= 1e-9
    assert not getattr(rod.final, "negativos", None)


def test_modo_de_flambagem_preenche_os_nos_do_corpo_rigido(tmp_path):
    """Os nós escravos do corpo rígido (eliminados) voltam no modo: u = T·u'."""
    from nucleo import casca_config as CC
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes import bateria_sap_casca3 as B
    m, _ = B.modelo("coluna")
    CC.definir_modelo(m, "cascas")
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "c.$2k"), tmp_path / "c")
    rod = pj.rodar("C1", "flamb", "interno")
    mod = pj.malha("C1", False)[0]
    phi = rod.final.modos[0][1]
    nos, eqs = mod.restricoes_lin[0]
    X = np.array([[mod.no(n).x, mod.no(n).y, mod.no(n).z] for n in nos])
    m0 = nos[0] - 1
    for k, n in enumerate(nos[1:], 1):
        esperado = phi[m0, :3] + np.cross(phi[m0, 3:], X[k] - X[0])
        assert np.allclose(phi[n - 1, :3], esperado, atol=1e-9 * np.abs(phi).max())
    assert np.abs(phi[[n - 1 for n in nos[1:]], :3]).max() > 0


def test_flambagem_em_cascas_so_tracao_avisa_sem_excecao_estranha(tmp_path):
    from nucleo import casca_config as CC
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes import bateria_sap_casca3 as B
    m, b = B.modelo("coluna")
    m.padroes["DEAD"].nos = [(j, [-x for x in F]) for j, F in m.padroes["DEAD"].nos]       # tração
    CC.definir_modelo(m, "cascas")
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "t.$2k"), tmp_path / "c")
    with pytest.raises(RuntimeError, match="nenhuma casca ou barra comprimida"):
        pj.rodar("C1", "flamb", "interno")


def test_segunda_ordem_solta_a_lu_anterior_antes_de_fatorar(tmp_path, monkeypatch):
    """Galpão em cascas (270 mil GDL): duas LU (~2,3 GB reservados cada) não cabiam juntas e a 2ª iteração do P-Delta
    caía em MemoryError — a LU da iteração anterior tem de estar solta quando a próxima é fatorada."""
    import gc
    import weakref
    from nucleo import casca_config as CC, solver_montagem as SM
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes import bateria_sap_casca3 as B
    vivas, chamadas = [], []
    orig = SM._resolver_livre

    def espia(*a):
        gc.collect()
        chamadas.append(sum(w() is not None for w in vivas))
        x, r = orig(*a)
        if r is not None:
            vivas.append(weakref.ref(r))
        return x, r
    monkeypatch.setattr(SM, "_resolver_livre", espia)
    m, _ = B.modelo("balanco")
    CC.definir_modelo(m, "cascas")
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "b.$2k"), tmp_path / "c")
    pj.rodar("C1", "2a", "interno")
    assert len(chamadas) >= 2 and vivas and max(chamadas) == 0


def test_flambagem_em_barras_fatora_na_ordem_de_antes(tmp_path, monkeypatch):
    """A ordem pelos nós (casca-3) vale só para as cascas: na flambagem em barras ela mudava o λ do galpão em 1e-10
    (o galpão em barras não pode mudar) — fator_simetrico sem nos."""
    from nucleo import solver_rapido as SR
    from nucleo.projeto import Projeto
    from testes.modelos_galpao import galpao
    nos, orig = [], SR.fator_simetrico
    monkeypatch.setattr(SR, "fator_simetrico", lambda A, n=None: nos.append(n) or orig(A, n))
    pj = Projeto(tmp_path / "g.$2k", tmp_path / "g", galpao(4, 10, n_combos=1, n_strength=1))
    pj.rodar(pj.combos[0], "flamb", "interno")
    assert nos and all(n is None for n in nos)
