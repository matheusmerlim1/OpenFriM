"""Erros-21: passo a passo da cantoneira simples na AISC 360-16 mostrava My = Fy·S com S até a ponta EXTERNA da aba,
mas o Mn (igual ao SAP2000 26 desde o erros-20) usa S até a ponta da aba na MEIA espessura — quem refazia a conta
pelo texto não chegava no Mn. Agora aisc_cantoneira.flexao devolve o My/S da equação que governa (360-22: S do eixo
geométrico na F10-2/F10-3) e o Mcr, e o passo a passo os mostra com a nota de onde vem o S."""
import math

import pytest


def _detalhes(norma):
    from testes.test_erro_cantoneira_flexao_sap import _of, modelo
    return _of(modelo(), norma)


@pytest.mark.parametrize("norma", ["AISC 360-16", "AISC 360-22"])
def test_my_e_mcr_exibidos_reproduzem_o_mn(norma):
    n = 0
    for fr, r in _detalhes(norma).items():
        d = r["detalhes"]
        f = d.get("flexao_x") or {}
        if "S_ref" not in f:                            # dupla cantoneira (outro módulo)
            continue
        n += 1
        Mn = d["Mcx"] * 1.67
        if f["eq"] == "F10-1":
            assert 1.5 * f["My"] == pytest.approx(Mn, rel=1e-9), fr
        elif f["eq"] == "F10-2":
            assert (1.92 - 1.17 * math.sqrt(f["My"] / f["Mcr"])) * f["My"] == pytest.approx(Mn, rel=1e-9), fr
        elif f["eq"] == "F10-3":
            assert (0.92 - 0.17 * f["Mcr"] / f["My"]) * f["Mcr"] == pytest.approx(Mn, rel=1e-9), fr
        assert f["My"] == pytest.approx(r["detalhes"]["flexao_x"]["S"] * 248.2113, rel=1e-6), fr
        if norma == "AISC 360-16" and f["eq"] in ("F10-1", "F10-2", "F10-3"):
            assert f["S_ref"] == "meia", fr
    assert n == 18


def test_texto_do_passo_mostra_o_s_da_meia_espessura():
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.passo.cantoneira import flambagem_cantoneira
    from testes.test_erro_perfil_s_flt_sap import _Doc
    r = next(r for r in _detalhes("AISC 360-16").values() if r["detalhes"].get("flexao_x", {}).get("eq") == "F10-2")
    d = r["detalhes"]
    doc = _Doc()
    sec = Secao(nome="L", forma="Angle", d=90.0, bf=90.0, tf=6.0, tw=6.0, A=1044.0)
    flambagem_cantoneira(doc, sec, 200000.0, 248.2113, 1000.0, d)
    txt = "\n".join(doc.linhas)
    assert "meia espessura" in txt and "M.cr =" in txt
    assert "fibra extrema" in txt                       # eixo menor z (F10-1 pelo S até a fibra extrema)
