"""Casca-2 (5): verificação de norma em CASCAS com esforços INTEGRADOS (nucleo/casca_esforcos): as forças dos
elementos de casca de cada barra convertida somadas nas seções de corte dão P, V2, V3, T, M2, M3 nos eixos da barra
original, que entram na MESMA verificação das barras (saida_sap.esforcos_colunas → normas.lote), com o comprimento
de flambagem e o Cb da barra.

- biapoiada (6 m, 5 N/mm) e balanço (3 m, 1 kN) de W200X26.6, caixão 150 × 100 × 6,4 e tubo 168,3 × 7,11:
  esforços nas pontas, 1/4, 1/2 e 3/4 ≈ os das barras (≤ 1 % do maior valor; a ponta da biapoiada fica q·h/2 abaixo:
  a carga da meia faixa da ponta vai direto ao corpo rígido) e razões iguais (≤ 0,5 %);
- pórtico simples (2 pilares W200X26.6 de 3 m engastados, viga de 6 m, gravidade na viga + 5 kN horizontal):
  esforços e razões de cada barra perto dos das barras;
- equilíbrio no corte: S_E + S_D = carga nodal da estação (resíduo ~0)."""
import numpy as np
import pytest

from testes import bateria_sap_casca2 as B


def _proj(m, tmp, nome):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    return Projeto.abrir(escrever_s2k(m, tmp / f"{nome}.$2k"), tmp / f"t_{nome}")


def _modos(m, tmp):
    """{modo: (esforços {barra: (x, (n, 6))}, verificação)} em BARRAS e em CASCAS."""
    from nucleo import casca_config as CC
    from nucleo.saida_sap import COLS, esforcos_colunas
    out = {}
    for modo in ("barras", "cascas"):
        CC.definir_modelo(m, modo)
        pj = _proj(m, tmp, modo)
        rod = pj.rodar("DEAD", "1a", "interno")
        est, c = esforcos_colunas(pj.sap, pj.mapa("DEAD"), rod.final)
        fr, x = np.asarray(est["frame"]), np.asarray(est["x"], float)
        cols = np.column_stack([np.asarray(c[k], float) for k in COLS])
        esf = {f: (x[fr == f], cols[fr == f]) for f in m.barras}
        out[modo] = (esf, pj.verificar_aisc("1a", motor="interno", combos=["DEAD"]))
    return out


def _comparar(r, f, tol=0.01, tol_razao=0.005):
    (xb, Fb), (xc, Fc) = r["barras"][0][f], r["cascas"][0][f]
    L = xb[-1]
    assert abs(xc[-1] - L) < 1e-6
    escala = np.abs(Fb).max(axis=0).clip(min=1e-3)
    pior = 0.0
    for q in (0.0, 0.25, 0.5, 0.75, 1.0):
        assert np.min(np.abs(xc - q * L)) < 1e-6                 # estações de corte pedidas
        vb = np.array([np.interp(q * L, xb, Fb[:, k]) for k in range(6)])
        vc = np.array([np.interp(q * L, xc, Fc[:, k]) for k in range(6)])
        pior = max(pior, float(np.max(np.abs(vc - vb) / escala)))
    assert pior <= tol, pior
    vb, vc = r["barras"][1][f], r["cascas"][1][f]
    # erros-34: com P = 0 a H1-1b e a H1.3b dão a MESMA razão; o P integrado das cascas é ruído (~1e-10 kN) e o
    # sinal dele escolhe o nome — empate aceito só com a razão igual
    assert vc["eq"] == vb["eq"] or abs(vc["razao"] - vb["razao"]) <= 1e-6 * vb["razao"], (vc["eq"], vb["eq"])
    assert abs(vc["razao"] - vb["razao"]) <= tol_razao * vb["razao"]
    return pior


@pytest.mark.parametrize("caso", ["w_bi", "w_bal", "box_bi", "box_bal", "tubo_bi", "tubo_bal"])
def test_esforcos_integrados_iguais_aos_da_barra(tmp_path, caso):
    m, f, _, _ = B.viga(caso)
    _comparar(_modos(m, tmp_path), f)


def _portico():
    from nucleo import modelador as MD
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    s = secao_para(m, "W200X26.6", "A36")
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 6000, 0, 0)
    c, d = MD.adicionar_no(m, 0, 0, 3000), MD.adicionar_no(m, 6000, 0, 3000)
    pil = [MD.adicionar_barra(m, a, c, s), MD.adicionar_barra(m, b, d, s)]
    viga = MD.adicionar_barra(m, c, d, s)
    m.padroes["DEAD"].peso_proprio = 0.0
    for j in (a, b):
        MD.definir_apoio(m, j, (True,) * 6)
    MD.carga_distribuida(m, "DEAD", viga, "Gravity", 5.0)
    MD.carga_nodal(m, "DEAD", c, [5000.0, 0, 0, 0, 0, 0])
    return m, pil + [viga]


def test_portico_simples(tmp_path):
    m, fs = _portico()
    r = _modos(m, tmp_path)
    for f in fs:                                     # nós de pórtico: casca com o nó rígido do tamanho da seção
        _comparar(r, f, tol=0.02)


def test_equilibrio_no_corte(tmp_path):
    from nucleo import casca_config as CC
    from nucleo.casca_esforcos import equilibrio_corte
    m, f, _, _ = B.viga("box_bi")
    CC.definir_modelo(m, "cascas")
    pj = _proj(m, tmp_path, "eq")
    rod = pj.rodar("DEAD", "1a", "interno")
    mod, mapa = pj.malha("DEAD")
    cb = mapa["casca_barras"]
    carga = np.array([n.carga for n in mod.nos], float)
    res = equilibrio_corte(cb[f], cb["_geo"], rod.final.desloc, carga)
    assert np.abs(res[1:-1, :3]).max() < 1e-3 * 15000.0            # N (reação 15 kN)
    assert np.abs(res[1:-1, 3:]).max() < 1e-3 * 22.5e6             # N·mm (momento máximo 22,5 kN·m)
