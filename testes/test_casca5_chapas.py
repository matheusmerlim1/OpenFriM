"""Casca-5 (1): chapas na análise em CASCAS viram casca de verdade (nucleo/casca_chapas).

Duas W200X26.6 biapoiadas de 4 m, 1 m entre eixos, chapa de 8 mm por cima (5 kN/m²). Antes: com a viga embaixo da
chapa (ponto de inserção 8 — o caso real e o da chapa lida do SOLIDWORKS) a chapa ficava presa só nos 4 cantos e
fletia 516 mm; agora fica na superfície média (z = t/2) e presa à mesa de cima em toda a estação da malha da viga."""
import numpy as np
import pytest

from nucleo import casca_chapas as CCH
from nucleo import casca_conversao as CV
from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo import modelador as MD
from nucleo.conversor_sap import montar_mastan
from nucleo.esboco_modelo import esbocos as ES
from nucleo.solver import resolver_1a_ordem

XY = "Plano XY (Z = 0)"
Q = 0.005


def _vigas(card=8):
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    s = secao_para(m, "W200X26.6", "A36")
    a, b = MD.adicionar_no(m, 0, 0, 0), MD.adicionar_no(m, 4000, 0, 0)
    c, d = MD.adicionar_no(m, 0, 1000, 0), MD.adicionar_no(m, 4000, 1000, 0)
    fs = [MD.adicionar_barra(m, a, b, s), MD.adicionar_barra(m, c, d, s)]
    for f in fs:
        m.barras[f]["cardinal"] = card
    m.padroes["DEAD"].peso_proprio = 0.0
    for j in (a, c):
        MD.definir_apoio(m, j, (True, True, True, True, False, False))
    for j in (b, d):
        MD.definir_apoio(m, j, (False, True, True, True, False, False))
    return m, fs


def _esboco(m):
    e = S.esboco_do_modelo(m)
    nome = ES.novo(e, XY)
    P = [(0, 0), (4000, 0), (4000, 1000), (0, 1000)]
    for k in range(4):
        S.adicionar_linha(m, np.array([*P[k], 0.0]), np.array([*P[(k + 1) % 4], 0.0]), XY)
    ES.marcar(e, nome, XY)
    return nome


def modelo(tipo="casca", ligacao="soldada", card=8, por_barras=False):
    m, fs = _vigas(card)
    carga = {"padrao": "DEAD", "dir": "Gravidade (−Z)", "q": Q}
    if por_barras:                                            # as linhas do esboço no plano fecham as pontas
        _esboco(m)
        c = CH.nova(m.esboco, None, 8.0, "A36", tipo=tipo, ligacao=ligacao, barras=fs, carga=carga)
        c["inverter"] = bool(CH.plano_da(m, c).normal[2] < 0)    # o lado da extrusão é o da vista (normal do plano)
    else:
        CH.nova(m.esboco, _esboco(m), 8.0, "A36", tipo=tipo, ligacao=ligacao, carga=carga)
    CH.reconstruir(m)
    return m


def _rodar(m):
    mod, mapa = montar_mastan(m, "DEAD")
    r = resolver_1a_ordem(mod)
    return mod, mapa, np.array(r.desloc)


def _chapa(mc):
    return [k for k, a in mc.areas.items() if a.get("chapa")]


def _flecha(m):
    mc = CV.converter(m)
    mod, mapa, d = _rodar(mc)
    return mc, mod, float(np.abs(d[:, :3]).max())


def test_chapa_vai_para_a_superficie_media_e_liga_na_mesa():
    m = modelo()
    mc, mod, w = _flecha(m)
    ks = _chapa(mc)
    z = {round(float(mc.juntas[j][2]), 6) for k in ks for j in mc.areas[k]["nos"]}
    assert z == {4.0}                                         # t/2 acima do plano do esboço (cego)
    ties = [a for a in mc.areas.values() if a["secao"] == "CORPO_CASCA" and len(a["nos"]) == 2]
    est = len(mc.casca_mapa[1]["x"])
    assert len(ties) >= 2 * 3 * est                           # 2 vigas × 3 pontos da mesa dentro da chapa
    assert all(mc.areas[k].get("linhas_casca") for k in ks)
    assert 1.5 < w < 6.0, w                                   # antes: 516 mm (presa só nos cantos)


def test_ponto_de_insercao_no_eixo_liga_na_alma():
    mc, _, w = _flecha(modelo(card=10))
    ties = [a for a in mc.areas.values() if a["secao"] == "CORPO_CASCA" and len(a["nos"]) == 2]
    assert ties and w < 6.0


def test_chapa_por_barras_igual_a_do_esboco():
    _, _, w1 = _flecha(modelo())
    _, _, w2 = _flecha(modelo(por_barras=True))
    assert w2 == pytest.approx(w1, rel=1e-3)                  # malhas iguais a menos da ordem dos nós


def test_chapa_importada_do_solidworks():
    from nucleo.sw_corpos import aplicar_corpos
    m, _ = _vigas(8)
    m.padroes["DEAD"].peso_proprio = 0.0
    anel = np.array([[0, 0, 8.0], [4000, 0, 8.0], [4000, 1000, 8.0], [0, 1000, 8.0]])
    corpo = {"tipo": "chapa", "nome": "Chapa SW", "material": "", "normal": np.array([0, 0, 1.0]),
             "espessura": 8.0, "origem": anel[0], "anel": anel, "furos": [], "volume": 3.2e7}
    out = aplicar_corpos(m, [corpo])
    assert out["chapas"]
    from nucleo.edicao.areas import carga_area
    for k in _chapa(m):
        carga_area(m, "DEAD", k, "Gravidade (−Z)", Q)
    mc, _, w = _flecha(m)
    z = {round(float(mc.juntas[j][2]), 6) for k in _chapa(mc) for j in mc.areas[k]["nos"]}
    assert z == {4.0}                                         # face de baixo nas vigas (z = 0), meio a 4 mm
    assert 1.5 < w < 6.0, w


def test_rotulada_so_translacoes_e_flete_mais():
    _, mod_s, w_s = _flecha(modelo(ligacao="soldada"))
    _, mod_r, w_r = _flecha(modelo(ligacao="rotulada"))
    assert not mod_s.vinculos and mod_r.vinculos
    assert all(tuple(g) == (True,) * 3 + (False,) * 3 for _, _, g in mod_r.vinculos)
    assert w_r > w_s


def test_chapa_so_carga_vira_casca_por_padrao_e_opcao_manter():
    m = modelo(tipo="carga")
    mc = CV.converter(m)
    assert all(mc.secoes_area[mc.areas[k]["secao"]]["tipo"] == "casca" for k in _chapa(mc))
    CCH.definir_carga(m, "manter")
    mc2 = CV.converter(m)
    assert all(mc2.secoes_area[mc2.areas[k]["secao"]]["tipo"] == "carga" for k in _chapa(mc2))
    CCH.definir_carga(m, "converter")
    assert CCH.K_CARGA not in m.verificacao
    with pytest.raises(ValueError):
        CCH.definir_carga(m, "outra")


def test_chapa_que_nao_encosta_fica_como_antes():
    m = modelo()
    for b in m.barras.values():                               # viga 300 mm abaixo: não encosta
        b["jt_off"] = {"sis": "Global", "i": [0, 0, -300.0], "j": [0, 0, -300.0]}
    mc = CV.converter(m)
    assert any("não encosta" in x for x in mc.avisos_casca)
    assert {round(float(mc.juntas[j][2]), 6) for k in _chapa(mc) for j in mc.areas[k]["nos"]} == {0.0}


def test_barras_nao_muda():
    m = modelo()
    _, _, d0 = _rodar(m)
    CV.converter(m)                                           # a conversão trabalha numa cópia
    _, _, d1 = _rodar(m)
    assert np.array_equal(d0, d1)
