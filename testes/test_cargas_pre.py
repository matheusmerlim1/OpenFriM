"""Cargas pré-estabelecidas — núcleo (pedido de 22/dez): integridade da biblioteca (valor, unidade e fonte ou a
marca de valor típico), valores tirados das normas, conversões (γ × espessura, × largura, × área), vento simplificado
da NBR 6123 contra contas à mão, aplicação em barras/nós/áreas no padrão certo (com o tipo) e ida e volta no .$2k."""
import math

import numpy as np
import pytest

from nucleo import cargas_norma as CN
from nucleo import cargas_pre as CP
from nucleo import cargas_pre_calc as C
from nucleo import modelador as M
from nucleo.projeto import Projeto

G = 9.80665


def test_todo_item_tem_valor_unidade_e_fonte_ou_marca_de_tipico():
    ids = [i.id for i in CP.CATALOGO]
    assert len(ids) == len(set(ids)) and len(ids) >= 60
    for i in CP.CATALOGO:
        assert i.categoria in CP.CATEGORIAS and i.sub and i.titulo, i.id
        assert i.unidade in CP.UNIDADES, i.id
        assert i.padrao in C.TIPO_PADRAO, i.id
        assert i.valor > 0 or i.id == CP.VENTO_ITEM.id, i.id
        if i.tipico:
            assert not i.norma and i.fonte() == CP.TIPICO, i.id
        else:
            assert i.norma and i.item and i.fonte() == f"{i.norma}, {i.item}", i.id
    cats = CP.arvore()
    assert list(cats)[:5] == list(CP.CATEGORIAS[:5])
    assert sum(len(v) for s in cats.values() for v in s.values()) == len(ids)


def test_valores_das_normas():
    P = CP.POR_ID
    assert P["pe-aco"].valor == pytest.approx(7850 * G / 1e3, abs=1e-3)            # NBR 8800 4.5.2.9 e)
    assert P["pe-concreto-armado"].valor == 25.0                            # NBR 6118 8.2.2 (decisão de 23/dez)
    assert P["pe-concreto-simples"].valor == 24.0
    assert [P[f"pe-madeira-d{k}"].valor for k in (20, 30, 40, 50, 60)] == pytest.approx(
        [r * G / 1e3 for r in (500, 625, 750, 850, 1000)], abs=1e-3)                  # NBR 7190-1 Tabela 2
    assert P["pe-fluido-teste"].valor == 10.0 and P["pe-paralelepipedo"].valor == 23.5
    assert P["pe-bloco-intertravado"].valor == 15.7
    assert [P[k].valor for k in ("gc-14718-privativo", "gc-14718-coletivo-medio", "gc-14718-coletivo-alto")] == \
        [0.4, 1.0, 1.8]                                                               # NBR 14718 Tabela 1 (N/m)
    # as de nucleo/cargas_norma entram com o número da própria CargaNorma (sem repetir)
    assert P["cn-nbr8800-cobertura"].valor == 0.25 and P["cn-n0279-plataforma"].valor == 2.5
    assert P["cn-n0279-piso"].valor == 5.0 and P["cn-n0279-peso-piso"].padrao == "DEAD"
    assert P["cn-dnv-c101-d"].valor == pytest.approx(0.35 * G, abs=1e-3) and P["cn-dnv-c101-a-pu"].unidade == "kN"
    assert P["cn-dnv-c101-a-pu"].valor == pytest.approx(1.8 * G, abs=1e-3)
    assert P["cn-nr18-travessao-superior"].unidade == "kN/m" and P["cn-nr18-travessao-superior"].direcao == "X"
    assert P["cn-iso14122-2-pontual"].valor == 1.5 and P["cn-iso14122-2-pontual"].unidade == "kN"
    norma = {i.id[3:] for i in CP.CATALOGO if i.id.startswith("cn-")}
    assert "n2891-viga-principal" not in norma and "iso14122-3-guarda-corpo" not in norma    # dependem do vão
    assert {c.id for c in CN.CARGAS if c.id in CP._DE_NORMA} == set(CP._DE_NORMA)


def test_busca_sem_acento_e_todas_as_palavras():
    assert {i.id for i in CP.buscar("agua")} >= {"pe-agua"}
    r = CP.buscar("escada n-0279")
    assert r[0].id != "" and "cn-n0279-escada" in [i.id for i in r] and all("N-0279" in i.norma for i in r)
    assert [i.id for i in CP.buscar("escada patamar petrobras")] == ["cn-n0279-escada"]
    assert CP.buscar("") == CP.CATALOGO and CP.buscar("xyz qualquer") == []


def test_conversoes():
    i = CP.POR_ID["pe-argamassa"]
    v, un, memo = C.valor_base(i, 21.0, 0.04)
    assert (v, un) == (pytest.approx(0.84), "kN/m²") and "0,04 m" in memo
    with pytest.raises(ValueError, match="espessura"):
        C.valor_base(i, 21.0, 0.0)
    assert C.valor_base(CP.POR_ID["cn-n0279-plataforma"], 3.0)[:2] == (3.0, "kN/m²")      # valor editado
    assert C.converter(2.5, "kN/m²", "barras", largura=1.2)[:2] == (pytest.approx(3.0), "kN/m")
    assert C.converter(2.5, "kN/m²", "nos", area=4.0)[:2] == (pytest.approx(10.0), "kN")
    assert C.converter(1.8, "kN/m", "nos", comprimento=2.5)[:2] == (pytest.approx(4.5), "kN")
    assert C.converter(1.5, "kN", "barras")[:2] == (1.5, "kN")
    assert C.converter(2.0, "kN/m²", "areas")[:2] == (2.0, "kN/m²")
    for un, alvo in (("kN/m", "areas"), ("kN", "areas"), ("kN/m³", "barras")):
        with pytest.raises(ValueError):
            C.converter(1.0, un, alvo)
    with pytest.raises(ValueError, match="largura"):
        C.converter(1.0, "kN/m²", "barras", largura=0.0)


def test_vento_contra_conta_a_mao():
    # cat. II, classe B (b = 1,00; Fr = 0,98; p = 0,09), z = 10 m → S2 = 0,98; Vk = 35 × 0,98 = 34,3 m/s
    p, memo = C.vento(35.0, 1.0, 1.0, "II", "B", 10.0, 1.0)
    assert p == pytest.approx(0.613 * 34.3 ** 2 / 1e3, rel=1e-6) and "S2 = 0,98" in memo
    # cat. IV, classe C (b = 0,84; Fr = 0,95; p = 0,135), z = 30 m, V0 = 40, S1 = 1,1, S3 = 0,95, Cp = −0,8
    S2 = 0.84 * 0.95 * (30 / 10) ** 0.135
    Vk = 40 * 1.1 * S2 * 0.95
    p, _ = C.vento(40.0, 1.1, 0.95, "IV", "C", 30.0, -0.8)
    assert p == pytest.approx(-0.8 * 0.613 * Vk ** 2 / 1e3, rel=1e-6)
    assert math.isclose(Vk, 40 * 1.1 * 0.95 * 0.84 * 0.95 * 3 ** 0.135)
    with pytest.raises(ValueError, match="V0"):
        C.vento(0.0, 1.0, 1.0, "II", "B", 10.0)


def _quadro():
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, y, 3000) for x, y in ((0, 0), (4000, 0), (4000, 2000), (0, 2000))]
    fs = [M.adicionar_barra(m, n[k], n[(k + 1) % 4], "T48") for k in range(4)]
    M.definir_secao_area(m, "PISO", "carga")
    a = M.adicionar_area(m, n, "PISO")
    return m, n, fs, a


def test_aplicar_em_barras_nos_e_areas_no_padrao_certo():
    m, n, fs, a = _quadro()
    dead_antes = m.padroes["DEAD"].peso_proprio
    msg = C.aplicar(m, "barras", fs[:2], 3.0, "kN/m", "LIVE", "Gravity", "LIVE", "pré-estabelecida: teste")
    p = m.padroes["LIVE"]
    assert p.tipo == "Live" and [c.barra for c in p.barras] == fs[:2] and "padrão novo" in msg
    assert p.barras[0].trechos == [(0.0, 4000.0, 3.0, 3.0)] and list(p.barras[0].direcao) == [0, 0, -1]
    C.aplicar(m, "barras", [fs[0]], 1.5, "kN", "LIVE")
    pt = m.padroes["LIVE"].pontos[0]
    assert (pt.barra, pt.dist, pt.P) == (fs[0], pytest.approx(2000.0), pytest.approx(1500.0))
    C.aplicar(m, "nos", n[:3], 10.0, "kN", "DEAD", "Gravity", "DEAD")
    assert m.padroes["DEAD"].peso_proprio == dead_antes and len(m.padroes["DEAD"].nos) == 3
    assert np.allclose(m.padroes["DEAD"].nos[0][1], [0, 0, -10000.0, 0, 0, 0])
    C.aplicar(m, "areas", [a], 0.5, "kN/m²", "WIND", "X", "WIND")
    ca = m.padroes["WIND"].areas[0]
    assert m.padroes["WIND"].tipo == "Wind" and ca.area == a and ca.q == pytest.approx(0.5e-3)
    assert list(ca.direcao) == [1, 0, 0]
    C.aplicar(m, "barras", [fs[2]], 0.4, "kN/m", "GC", "-Y", "LIVE")                  # guarda-corpo horizontal
    assert list(m.padroes["GC"].barras[0].direcao) == [0, 1, 0] and m.padroes["GC"].barras[0].trechos[0][2] == -0.4


def test_aplicar_com_erro_nao_muda_o_modelo():
    m, n, fs, a = _quadro()
    for args in (("barras", [], 1.0, "kN/m"), ("barras", [999], 1.0, "kN/m"), ("nos", [n[0]], 1.0, "kN/m"),
                 ("areas", [a + 5], 1.0, "kN/m²"), ("barras", fs, 0.0, "kN/m"), ("barras", fs, 2.0, "kN/m²")):
        with pytest.raises(ValueError):
            C.aplicar(m, *args, padrao="NOVO")
        assert "NOVO" not in m.padroes


def test_ida_e_volta_no_s2k(tmp_path):
    m, n, fs, a = _quadro()
    C.aplicar(m, "barras", fs, 2.5, "kN/m", "LIVE", tipo="LIVE")
    C.aplicar(m, "nos", [n[1]], 4.0, "kN", "LIVE", tipo="LIVE")
    C.aplicar(m, "areas", [a], 1.2, "kN/m²", "SDEAD", tipo="DEAD")
    M.escrever_s2k(m, tmp_path / "pre.$2k")
    m2 = Projeto.abrir(tmp_path / "pre.$2k").sap
    p = m2.padroes["LIVE"]
    assert p.tipo == "Live" and m2.padroes["SDEAD"].tipo == "Dead"
    assert sorted(c.barra for c in p.barras) == sorted(fs)
    assert all(c.trechos[0][2] == pytest.approx(2.5) for c in p.barras)
    assert len(p.nos) == 1 and p.nos[0][1][2] == pytest.approx(-4000.0)
    ca = m2.padroes["SDEAD"].areas
    assert len(ca) == 1 and ca[0].q == pytest.approx(1.2e-3)


def test_meus_itens_e_padrao_sugerido():
    i = CP.meu_item("Equipamento X", 12.0, "kN", "LIVE", "placa do fabricante")
    assert i.categoria == CP.MEUS and CP.de_dict(CP.para_dict(i)) == i
    assert CP.de_dict({"titulo": "x"}) is None and CP.de_dict({"titulo": "x", "valor": 1, "unidade": "kg"}) is None
    with pytest.raises(ValueError):
        CP.meu_item(" ", 1.0, "kN")
    m, *_ = _quadro()
    assert C.padrao_sugerido(m, CP.POR_ID["pe-aco"]) == "DEAD"
    assert C.padrao_sugerido(m, CP.POR_ID["cn-n0279-plataforma"]) == "LIVE"
    m.padroes["SC"] = M.Padrao("SC", tipo="Live")
    assert C.padrao_sugerido(m, CP.POR_ID["cn-n0279-plataforma"]) == "SC"           # o Live que já existe


def test_concreto_armado_igual_ao_material_concreto():
    """Decisão de 23/dez ("segue a norma"): o item da biblioteca = γ do material concreto (NBR 6118 8.2.2)."""
    from nucleo import idioma as I
    from nucleo.concreto.materiais import GAMA_CONCRETO
    arm, simp = CP.POR_ID["pe-concreto-armado"], CP.POR_ID["pe-concreto-simples"]
    assert arm.valor == pytest.approx(GAMA_CONCRETO * 1e6)                         # N/mm³ → kN/m³
    assert arm.fonte() == "ABNT NBR 6118:2023, 8.2.2" == simp.fonte() and not arm.tipico
    assert "2 500 kg/m³" in arm.nota and "2 400 kg/m³" in simp.nota
    for cod in ("en", "es"):
        assert I._ler(cod).t(arm.nota) != arm.nota, cod
