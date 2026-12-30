"""Casca 4 (6): carga de ÁREA sem rigidez (piso "carga", Uniform to Frame) sobre barras convertidas em CASCAS.

Antes: a conversão tirava as barras do modelo e a repartição da carga de área (nucleo/sap/areas_sap) achava as
bordas "sem barra" — a carga ia aos CANTOS (juntas dos apoios) e as vigas ficavam quase sem flexão (galpão b: razão
0,41 em cascas × 0,82 em barras, contra a segurança). Agora a carga vai às barras das bordas antes da conversão
(casca_conversao._areas_nas_barras) e daí aos nós da malha, como uma carga distribuída na barra.

Piso 4 m × 1 m entre duas vigas W200X26.6 biapoiadas, 5 kN/m² one-way → 2,5 N/mm por viga: M3 no meio = qL²/8 =
5 kN·m nas duas análises; Σ reações = 20 kN; razões iguais (≤ 1 %)."""
import numpy as np

from testes.test_casca_esforcos_norma import _proj


def _piso():
    from nucleo import modelador as MD
    from nucleo.edicao.areas import adicionar_area, carga_area, definir_secao_area
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    s = secao_para(m, "W200X26.6", "A36")
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 4000, 0, 0)
    c, d = MD.adicionar_no(m, 0, 1000, 0), MD.adicionar_no(m, 4000, 1000, 0)
    vigas = [MD.adicionar_barra(m, a, b, s), MD.adicionar_barra(m, c, d, s)]
    m.padroes["DEAD"].peso_proprio = 0.0
    for j in (a, c):
        MD.definir_apoio(m, j, (True, True, True, True, False, False))
    for j in (b, d):
        MD.definir_apoio(m, j, (False, True, True, True, False, False))
    definir_secao_area(m, "PISO", "carga", distribuicao="One way")
    k = adicionar_area(m, [a, c, d, b], "PISO")
    carga_area(m, "DEAD", k, (0, 0, -1), 0.005)
    return m, vigas


def _rodar(m, tmp, modo):
    from nucleo import casca_config as CC
    from nucleo.saida_sap import COLS, esforcos_colunas
    CC.definir_modelo(m, modo)
    pj = _proj(m, tmp, modo)
    rod = pj.rodar("DEAD", "1a", "interno")
    est, c = esforcos_colunas(pj.sap, pj.mapa("DEAD"), rod.final)
    fr, x = np.asarray(est["frame"]), np.asarray(est["x"], float)
    M3 = np.asarray(c[COLS[5]], float)
    meio = {f: float(np.interp(2000.0, x[fr == f], np.abs(M3[fr == f]))) for f in m.barras}
    return meio, pj.verificar_aisc("1a", motor="interno", combos=["DEAD"])


def test_carga_de_area_vai_as_vigas_convertidas(tmp_path):
    m, vigas = _piso()
    mb, vb = _rodar(m, tmp_path, "barras")
    mc, vc = _rodar(m, tmp_path, "cascas")
    for f in vigas:
        assert abs(mb[f] - 5.0e6) < 0.01 * 5.0e6 or abs(mb[f] - 5.0) < 0.05, mb   # N·mm ou kN·m
        assert abs(mc[f] - mb[f]) <= 0.02 * mb[f], (mc, mb)
        assert abs(vc[f]["razao"] - vb[f]["razao"]) <= 0.01 * vb[f]["razao"], (vc[f], vb[f])


def test_conversao_tira_a_carga_da_area_e_poe_nas_barras():
    from nucleo import casca_conversao as CV
    m, vigas = _piso()
    mc = CV.converter(m)
    p = mc.padroes["DEAD"]
    assert not p.areas                                   # a carga de área saiu (virou carga nas barras → nós)
    F = sum((np.asarray(v, float)[:3] for _, v in p.nos), np.zeros(3))
    assert abs(F[2] + 20000.0) < 1e-6, F                 # 0,005 × 4000 × 1000 = 20 kN para baixo
    canto = {j for j in m.juntas}
    assert not any(j in canto for j, _ in p.nos)         # nada nos cantos: tudo nos nós da malha das vigas
