"""Erros-35: modificadores de rigidez de MEMBRANA das áreas (AREA STIFFNESS MODIFIERS) como no SAP2000.

Antes a tabela só dava aviso e a análise usava 1,0. Medido no SAP2000 26 (testes/bateria_sap_erros34, caso "mod":
quadrado de 1 elemento, f11 0,5, f22 0,7, f12 0,3, m11 0,4, m22 0,6, m12 0,8, v13 0,9, v23 0,2, os 24 GDL presos):
nos eixos 1-2 da área D11·f11, D22·f22, D12·√(f11·f22), D33·f12; penalidade e ampulheta do giro × f12
(nucleo/casca_giro.d_modificada). Bloco u, v, θz × SAP2000: ~3e-10 (antes 1,0: até ~100 % no termo de cortante).
Os de flexão/cortante seguem com aviso (a placa do SAP2000 não é a MITC4 do programa)."""
import json
from pathlib import Path

import numpy as np
import pytest

SAP = json.loads(Path(__file__).with_name("erros34_sap.json").read_text(encoding="utf-8"))
MOD = SAP["mod"]["mod"]
I3 = [6 * k + d for k in range(4) for d in (0, 1, 5)]
E, NU, T = 200000.0, 0.3, 10.0


def _projeto(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros34 import TODOS, modelo
    m, ids = modelo("quadrado", TODOS)
    m.areas[list(m.areas)[0]]["mod"] = list(MOD)
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    return pj, ids


def test_membrana_igual_a_do_sap2000_e_volta_do_s2k(tmp_path):
    """Gravado no .$2k e lido de volta; a K da malha (k_cascas_modelo, a da análise) = a do SAP2000."""
    from nucleo.areas_lote import k_cascas_modelo
    pj, ids = _projeto(tmp_path)
    a = pj.sap.areas[list(pj.sap.areas)[0]]
    assert a["mod"] == pytest.approx(MOD)
    av = " | ".join(map(str, pj.sap.avisos))
    assert "m11, m22, m12, v13, v23" in av and "f11" not in av
    geo = pj.malha_geo("C1")
    (K,) = k_cascas_modelo(geo, geo.cascas)
    mp = pj.mapa("C1")
    ordem = [mp["juntas"][i] for i in ids]                   # nós da malha na ordem dos nós da área
    c = geo.cascas[0]
    p = [c["nos"].index(n) for n in ordem]
    from nucleo.sap.constantes import SAP_PARA_MASTAN as M
    T6 = np.kron(np.eye(2), M)                               # GDL da malha (MASTAN2) → SAP2000
    Kg = np.zeros((24, 24))
    for i, a_ in enumerate(p):
        for j, b_ in enumerate(p):
            Kg[6 * i:6 * i + 6, 6 * j:6 * j + 6] = T6.T @ K[6 * a_:6 * a_ + 6, 6 * b_:6 * b_ + 6] @ T6
    Ks = np.array(SAP["mod"]["K"])
    u, g = [0, 1, 3, 4, 6, 7, 9, 10], [2, 5, 8, 11]
    Km, Kms = Kg[np.ix_(I3, I3)], Ks[np.ix_(I3, I3)]
    for a1, b1 in ((u, u), (u, g), (g, g)):
        ix = np.ix_(a1, b1)
        assert np.abs(Km[ix] - Kms[ix]).max() <= 1e-6 * np.abs(Kms[ix]).max()


def test_eixo_da_area_e_nao_do_elemento():
    """O mesmo quadrado com os nós começando noutro canto (eixo 1 do ELEMENTO ao longo de Y): os modificadores
    seguem o eixo 1 da ÁREA (X) — a mesma rigidez, com os nós renumerados."""
    from nucleo.casca_formulacao import k_elemento
    xyz = np.array([[0.0, 0, 0], [1000.0, 0, 0], [1000.0, 1000, 0], [0.0, 1000, 0]])
    c = {"E": E, "nu": NU, "t": T, "tipo": "membrana", "giro": True, "mod": (0.5, 0.7, 0.3, 1.0, 0.0, 0.0)}
    K = k_elemento(xyz, c)
    p = [1, 2, 3, 0]
    K2 = k_elemento(xyz[p], c)
    idx = np.array([6 * k + d for k in p for d in range(6)])
    assert np.abs(K2 - K[np.ix_(idx, idx)]).max() <= 1e-9 * np.abs(K).max()
    K5, K1 = k_elemento(xyz, dict(c, mod=(0.5, 0.5, 0.5, 1, 0, 0))), k_elemento(xyz, dict(c, mod=None))
    ix = np.ix_(I3, I3)                                      # todos iguais: só escala (sem direção)
    assert np.abs(K5[ix] - 0.5 * K1[ix]).max() <= 1e-12 * np.abs(K1).max()


def test_pilha_igual_ao_elemento_com_modificadores():
    """Lote/pilha (areas_lote._giros) = k_elemento um a um, bit a bit, com e sem modificadores misturados."""
    from nucleo.areas_lote import k_cascas_modelo
    from nucleo.casca_formulacao import k_elemento
    from nucleo.modelo import Modelo, No
    rng = np.random.default_rng(35)
    mod = Modelo(titulo="t", unidades="N, mm")
    cs = []
    for k in range(8):
        P = np.array([[0, 0, 0], [500, 0, 0], [500, 400, 0], [0, 400, 0]], float) + rng.normal(0, 30, (4, 3))
        ids = []
        for p in P:
            mod.nos.append(No(len(mod.nos) + 1, *p))
            ids.append(len(mod.nos))
        c = {"nos": ids, "E": E, "nu": NU, "t": T, "tipo": "casca", "area": 1, "giro": True}
        if k % 2:
            c["mod"] = (0.4, 0.9, 0.6, *(rng.normal(size=3) * [1, 1, 0]))
        cs.append(c)
    Ks = k_cascas_modelo(mod, cs)
    for c, K in zip(cs, Ks):
        X = np.array([[mod.nos[n - 1].x, mod.nos[n - 1].y, mod.nos[n - 1].z] for n in c["nos"]])
        assert np.array_equal(K, k_elemento(X, c))
    assert not np.allclose(Ks[1], k_elemento(np.array([[n.x, n.y, n.z] for n in mod.nos[4:8]]),
                                             dict(cs[1], mod=None)))


def test_sem_modificador_de_membrana_nada_muda():
    from nucleo.sap.modificadores_area import do_elemento
    assert do_elemento(None, {"mod": [1, 1, 1, 0.4, 1, 1, 1, 1, 1, 1]}, (1, 0, 0)) is None
    assert do_elemento(None, {"mod": [0.5, 1, 1, 1, 1, 1, 1, 1, 1, 1]}, (1, 0, 0))[:3] == (0.5, 1.0, 1.0)


def test_tabela_gravada_pelo_programa_no_sap2000(tmp_path):
    """bateria_sap_erros35 "mod_s2k": a AREA STIFFNESS MODIFIERS gravada pelo programa, aberta no SAP2000 26 (nós 1 e 4
    presos, 10 kN em x no nó 2 e em y no nó 3): deslocamentos iguais aos do programa (5–6 algarismos do SAP2000)."""
    from testes.bateria_sap_erros35 import modelo_s2k
    from testes.bateria_sap_util import resultados_of
    sap = json.loads(Path(__file__).with_name("erros35_sap.json").read_text(encoding="utf-8"))["mod_s2k"]["desloc"]
    m, ids = modelo_s2k("mod_s2k")
    of = resultados_of(m, tmp_path)["desloc"]
    for k, i in enumerate(ids):
        assert of[m.nome_junta(i)][:2] == pytest.approx(sap[str(k)][:2], abs=2e-6)
        assert of[m.nome_junta(i)][5] == pytest.approx(sap[str(k)][5], abs=1e-6)
