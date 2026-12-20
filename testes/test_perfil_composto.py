"""Perfil composto (18/dez: "permitir adicionar perfis que são combinações" — 2 cantoneiras soldadas pelas pontas
formando um U): propriedades pelo contorno conferidas à mão, sobreposição = erro, sem contato = aviso, rotação e
espelho, modelos prontos, Meus perfis (arquivo temporário), vista 3D/centroide e exportação para o SAP2000."""
import numpy as np
import pytest

from nucleo import modelador as M
from nucleo import perfil_3d as P3
from nucleo import perfil_composto as PC
from nucleo import perfil_composto_modelos as PM

L = {"forma": "L", "dims": {"d": 38.1, "bf": 38.1, "tf": 3.175, "tw": 3.175, "r": 0.0}}


def _u_de_2l():
    return [dict(L, x=-19.05, espelho=True), dict(L, x=19.05)]


def test_2_cantoneiras_pelas_pontas_viram_u_conferido_a_mao():
    s = PC.secao("U2L", "A36", _u_de_2l())
    t, b, d = 3.175, 76.2, 38.1
    alma, aba = b * t, t * (d - t)                                   # alma = as 2 abas horizontais; abas verticais
    A = alma + 2 * aba
    yc = (alma * t / 2 + 2 * aba * (t + (d - t) / 2)) / A              # a partir da base
    I33 = b * t ** 3 / 12 + alma * (yc - t / 2) ** 2 + 2 * (t * (d - t) ** 3 / 12 + aba * (t + (d - t) / 2 - yc) ** 2)
    I22 = t * b ** 3 / 12 + 2 * ((d - t) * t ** 3 / 12 + aba * (b / 2 - t / 2) ** 2)
    assert s["Area"] == pytest.approx(A) and s["Area"] == pytest.approx(2 * PC.secao("x", "A36", [L])["Area"])
    assert s["I33"] == pytest.approx(I33, rel=1e-6) and s["I22"] == pytest.approx(I22, rel=1e-6)
    assert s["CGOffset2"] == pytest.approx(yc - d / 2) and s["CGOffset3"] == pytest.approx(0, abs=1e-9)
    assert s["t2"] == pytest.approx(b) and s["t3"] == pytest.approx(d) and s["Shape"] == "General"
    assert s["TorsConst"] == pytest.approx(2 * PC.secao_parte(PC.normalizar(L))["TorsConst"])   # aberto: soma
    yp = (A / 2) / b                                                   # linha neutra plástica na alma (embaixo)
    Z33 = b * yp ** 2 / 2 + b * (t - yp) ** 2 / 2 + 2 * aba * (t + (d - t) / 2 - yp)
    assert s["Z33"] == pytest.approx(Z33, rel=1e-6) and s["S33Bot"] > s["S33Top"] and s["Cw"] == 0
    assert len(s["Contorno"]) == 2 and len(s["Composto"]) == 2


def test_sobreposicao_da_erro_e_toque_nao():
    with pytest.raises(ValueError, match="sobrepõem"):
        PC.montar([dict(L), dict(L, x=10)])
    with pytest.raises(ValueError, match="sobrepõem"):                 # caixas encostadas mas material em comum
        PC.montar([dict(L), dict(L, x=-30, espelho=True)])
    assert PC.area_sobreposta(*[PC.aneis_parte(PC.normalizar(p)) for p in _u_de_2l()]) == pytest.approx(0, abs=1e-6)


def test_partes_sem_contato_dao_aviso():
    av = PC.montar([dict(L, x=-30), dict(L, x=30, espelho=True)])["avisos"]
    assert any("sem contato" in a for a in av)
    av = PC.montar(_u_de_2l())["avisos"]
    assert not any("sem contato" in a for a in av) and not any("fechada" in a for a in av)


def test_rotacao_e_espelho():
    base = PC.aneis_parte(PC.normalizar(L))[0]
    esp = PC.aneis_parte(PC.normalizar(dict(L, espelho=True)))[0]
    assert np.allclose(sorted(map(tuple, np.round(esp, 6))), sorted(map(tuple, np.round(base * [-1, 1], 6))))
    r90 = PC.aneis_parte(PC.normalizar(dict(L, rot=90, x=5, y=-2)))[0]
    assert np.allclose(sorted(map(tuple, np.round(r90, 6))),
                       sorted(map(tuple, np.round(np.c_[-base[:, 1] + 5, base[:, 0] - 2], 6))))
    for r in (base, esp, r90):                                         # externo sempre anti-horário
        assert PC.PS.area_assinada(r) > 0
    s0, s90 = PC.secao("a", "A36", [L]), PC.secao("b", "A36", [dict(L, rot=90)])
    assert s90["I33"] == pytest.approx(s0["I22"]) and s90["I22"] == pytest.approx(s0["I33"])
    assert s90["AS2"] == pytest.approx(s0["AS3"])
    assert PC.normalizar(dict(L, rot=45))["rot"] == 45 and PC.normalizar(dict(L, rot=-90))["rot"] == 270
    with pytest.raises(ValueError, match="rotação"):
        PC.normalizar(dict(L, rot="abc"))


def test_modelos_prontos():
    u = PM.aplicar("2 cantoneiras pelas pontas (U)", 'L 1.1/2"x1/8"')
    s = PC.secao("U", "A36", u)
    assert s["t2"] == pytest.approx(76.2) and s["Area"] == pytest.approx(463.7, abs=0.1)
    s2l = PC.secao("2L", "A36", PM.aplicar("2 cantoneiras costas com costas (2L)", 'L 1.1/2"x1/8"', g=8))
    assert s2l["t2"] == pytest.approx(84.2) and s2l["I33"] == pytest.approx(s["I33"])
    for m, base in (("2 cantoneiras formando caixão", 'L 2"x3/16"'), ("2 U formando caixão (pelas abas)",
                                                                       'U 4"x2"x1/4"')):
        mt = PC.montar(PM.aplicar(m, base))
        assert any("fechada" in a for a in mt["avisos"]), m
    i = M.catalogo()["W200X26.6"]
    sc = PC.secao("IC", "A36", PM.aplicar("I + chapa na mesa", "W200X26.6"))
    assert sc["t3"] == pytest.approx(i["d"] + 10) and sc["CGOffset2"] > 0          # chapa em cima sobe o CG


def test_centroide_e_fibras_com_varios_externos():
    s = PC.secao("U2L", "A36", _u_de_2l())
    rs = P3.aneis(s)
    assert len(rs) == 2
    assert np.allclose(P3.centroide_secao(rs), [s["CGOffset3"], s["CGOffset2"]], atol=1e-6)
    from nucleo.opensees_fibras import _fibras_contorno
    fib = _fibras_contorno(1, s, 32)
    zs = [float(f.split()[2]) for f in fib]
    assert min(zs) < -20 and max(zs) > 20                              # fibras nas DUAS cantoneiras


def test_meus_perfis_grava_le_e_seletor(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_CONFIG", str(tmp_path / "cfg.ini"))
    from nucleo import perfis_usuario as PU
    M.catalogo.cache_clear()
    try:
        e = PU.salvar_composto("U-2L-TESTE", _u_de_2l())
        assert PU.arquivo().parent == tmp_path and "U-2L-TESTE" in PU.carregar()
        assert e["familia"] == "Composto (Meus perfis)" and e["Composto"]
        s = M.secao_catalogo("U-2L-TESTE", "A36")
        assert s["Composto"] == e["Composto"] and s["Area"] == pytest.approx(e["A"]) and s["Contorno"]
        from interface.seletor_grupos import COMPOSTO, grupos_por_tipo
        assert "U-2L-TESTE" in grupos_por_tipo()[COMPOSTO]["Composto (Meus perfis)"]
        assert PU.remover("U-2L-TESTE")
    finally:
        M.catalogo.cache_clear()


def test_exportacao_sap_e_releitura(tmp_path):
    m = M.novo_modelo()
    s = PC.secao("U-2L-1.5", "A36", [dict(p, perfil='L 1.1/2"x1/8"') for p in (
        {"x": -19.05, "espelho": True}, {"x": 19.05})])
    m.secoes[s["SectionName"]] = s
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 2000, 0, 0)
    M.adicionar_barra(m, a, b, s["SectionName"])
    out = M.secao_para_sap(s["SectionName"], s)
    assert out["Shape"] == "General" and "Composto" not in out and "Contorno" not in out
    assert out["Area"] == pytest.approx(s["Area"]) and out["I33"] == pytest.approx(s["I33"])
    arq = tmp_path / "comp.$2k"
    M.escrever_s2k(m, arq)
    from nucleo.projeto import Projeto
    s2 = Projeto.abrir(arq).sap.secoes[s["SectionName"]]
    assert s2["Composto"] == s["Composto"] and s2["Composto"][0]["perfil"] == 'L 1.1/2"x1/8"'
    assert s2["Area"] == pytest.approx(s["Area"]) and len(s2["Contorno"]) == 2
