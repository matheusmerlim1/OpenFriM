"""Membro estrutural num botão só (22/dez): o painel escolhe "Linhas do esboço" ou "Por coordenadas"; por coordenadas
a barra sai com o perfil, o alinhamento e a rotação do painel, liga nas barras que cruzam, e as caixas recolhem pelo
título como no SOLIDWORKS."""
import numpy as np
import pytest

from nucleo.modelador import novo_modelo
from nucleo.esboco_modelo.membro_pontas import membro_por_pontas
from testes.test_chapas import app, j  # noqa: F401


def test_nucleo_pontas_alinhamento_rotacao_e_cruzamento():
    m = novo_modelo()
    r1 = membro_por_pontas(m, (0, 0, 0), (2000, 0, 0), "W150X29.8", cardinal=8, ang=90.0)
    assert len(r1["novas"]) == 1
    b = m.barras[r1["novas"][0]]
    assert b["cardinal"] == 8 and b["ang"] == pytest.approx(90.0)
    r2 = membro_por_pontas(m, (2000, 0, 0), (2000, 0, 1500), "W150X29.8")        # começa na ponta da primeira
    assert m.barras[r2["novas"][0]]["i"] == b["j"] or m.barras[r2["novas"][0]]["j"] == b["j"]   # mesmo nó
    r3 = membro_por_pontas(m, (0, 0, 0), (2000, 0, 0), "W200X46.1")               # mesmo trecho: troca o perfil
    assert not r3["novas"] and r3["trocadas"] == r1["novas"] and len(m.barras) == 2
    with pytest.raises(ValueError):
        membro_por_pontas(m, (0, 0, 0), (0, 0, 0.5), "W150X29.8")


def test_painel_troca_de_modo_e_cria_com_o_alinhamento(j):
    m = j.proj.sap
    j.esb.abrir_membro(modo="coord")
    pm = j.esb.pmb
    assert pm.lb_ajuda.text().startswith("Escolha o perfil, digite")
    assert pm.g_atual.isHidden() and pm.g_linhas.isHidden() and pm.g_andaime.isHidden()
    from interface.recolher import recolher, recolhida, seta
    assert all(seta(g) is not None for g in (pm.g_modo, pm.g_pontas, pm.g_linhas))   # recolhem pelo título
    recolher(pm.g_pontas, True)
    assert recolhida(pm.g_pontas) and pm.bt_adicionar.isHidden()
    recolher(pm.g_pontas, False)
    pm.definir_perfil("W150X29.8")
    pm.seletor.definir(cardinal=2)
    pm.sp_ang.setValue(90)
    for e, v in zip(pm.e_p2, ("0", "0", "3000")):
        e.setText(v)
    n = len(m.barras)
    r = j.esb.aplicar_membro(fechar=False)                                          # Recarregar: fica aberto
    assert r and len(m.barras) == n + 1 and j.esb.membro
    b = m.barras[r["novas"][0]]
    assert b["cardinal"] == 2 and b["ang"] == pytest.approx(90.0)
    assert np.allclose(m.juntas[b["j"]], (0, 0, 3000))
    j.esb.aplicar_membro()                                                          # ✓ com início = fim: só fecha
    assert not j.esb.membro and len(m.barras) == n + 1
    j.esb.abrir_membro(modo="linhas")
    assert not pm.g_linhas.isHidden() and pm.g_pontas.isHidden()


def test_erro_nao_deixa_marco_nem_mexe_no_modelo(j, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: avisos.append(a[2]))
    m = j.proj.sap
    j.esb.abrir_membro(modo="coord")
    pm = j.esb.pmb
    pm.e_p2[0].setText("abc")
    n, h = len(m.barras), len(j.esb.historico)
    assert j.esb.adicionar_coord() is None and avisos and "números" in avisos[-1]
    pm.e_p2[0].setText("0")
    assert j.esb.adicionar_coord() is None and "mesmo ponto" in avisos[-1]
    assert len(m.barras) == n and len(j.esb.historico) == h
