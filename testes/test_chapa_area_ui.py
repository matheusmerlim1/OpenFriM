"""Chapa / Área na interface (16/dez): um botão só; De = "Barras clicadas"; o clique numa barra põe/tira a barra e o
clique dentro de uma região escolhe/tira o contorno (quadro + retângulo → anel ou miolo); prévia amarela; tipo
"Só carga" + carga de área como a antiga Área."""
import numpy as np
import pytest
from PySide6.QtGui import QFontMetrics

from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo.geo_esboco.entidades import retangulo_canto
from interface.esboco.painel_chapa import BARRAS
from testes.test_chapa_area import XY, _area_liquida
from testes.test_chapas import app, j  # noqa: F401


def _preparar(j, monkeypatch):
    from nucleo import modelador as MD
    from nucleo.edicao.secoes import secao_para
    m = j.proj.sap
    sec = secao_para(m, "W200X26.6", "A36")
    n = [MD.adicionar_no(m, *p) for p in ((0, 0, 0), (4000, 0, 0), (4000, 2000, 0), (0, 2000, 0))]
    fs = [MD.adicionar_barra(m, n[k], n[(k + 1) % 4], sec) for k in range(4)]
    pl = next(p for p in S.planos_do_modelo(m) if p.nome == XY)
    retangulo_canto(m, pl, (1000.0, 500.0), (3000.0, 1500.0))
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: fs[x] if y == -1 else None)
    monkeypatch.setattr(j.esb, "_raio", lambda x, y: [np.array([x, y, 900.0]), np.array([x, y, -900.0])])
    assert j.esb.abrir_chapa(barras=[]) and j.esb.chapa_pm and j.esb.pch.esboco() == BARRAS
    for k in range(4):                                           # clica nas 4 barras
        assert j.esb.clique_chapa(k, -1)
    assert sorted(j.esb._chapa_def["barras"]) == sorted(fs) and "4 barra(s)" in j.esb.pch.lb_barras.text()
    assert j.esb.pch.lista.count() == 2
    return m, fs


def _marcadas(j):
    return j.esb.pch.valores()["regioes"]


def test_botao_unico_e_anel_por_clique(j, monkeypatch):
    acoes = {a.text() for a in j.findChildren(type(j.ac_chapa))}
    assert "Chapa / Área" in acoes and "Áreas" not in acoes and "antigos Chapa e Áreas" in j.ac_chapa.toolTip()
    m, fs = _preparar(j, monkeypatch)
    anel = _marcadas(j)                                           # padrão: o anel (o miolo fica de furo)
    assert len(anel) == 1
    assert j.esb.clique_chapa(500, 1000) and _marcadas(j) == []   # clicar no anel tira…
    assert j.esb.clique_chapa(500, 1000) and _marcadas(j) == anel  # …e põe de novo
    assert j.vista.renderer.actors.get("chapa_previa") is not None and "chapa_barras" in j.vista.renderer.actors
    nome = j.esb.aplicar_chapa()
    ks = [k for k, a in m.areas.items() if a.get("chapa") == nome]
    assert _area_liquida(m, ks) == pytest.approx(6.0, rel=1e-6) and len(m.areas[ks[0]]["furos"]) == 1
    assert not j.esb.chapa_pm and "chapa_previa" not in j.vista.renderer.actors
    it = j.arvore.findItems(nome, __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.MatchStartsWith)
    assert it and "4 barra(s)" in it[0].text(0)


def test_miolo_so_carga_e_carga_de_area(j, monkeypatch):
    m, fs = _preparar(j, monkeypatch)
    j.esb.clique_chapa(500, 1000)                                 # tira o anel
    j.esb.clique_chapa(2000, 1000)                                # põe o miolo
    pch = j.esb.pch
    pch.cb_tipo.setCurrentIndex(pch.cb_tipo.findData("carga"))
    pch.g_carga.setChecked(True)
    pch.cb_padrao.setCurrentText("SC")
    pch.sp_q.setValue(2.0)
    assert not j.esb.clique_chapa(9000, 9000)                     # fora de tudo: nada muda
    nome = j.esb.aplicar_chapa()
    ks = [k for k, a in m.areas.items() if a.get("chapa") == nome]
    assert _area_liquida(m, ks) == pytest.approx(2.0, rel=1e-6)
    assert m.secoes_area[m.areas[ks[0]]["secao"]]["tipo"] == "carga"
    assert [x.area for x in m.padroes["SC"].areas] == ks and m.padroes["SC"].areas[0].q == pytest.approx(0.002)
    c = CH.lista(m.esboco)[0]
    assert j.esb.abrir_chapa(editar=c["nome"])                    # editar: volta em "Barras clicadas", com a carga
    assert pch.esboco() == BARRAS and pch.g_carga.isChecked() and pch.sp_q.value() == pytest.approx(2.0)
    j.esb.fechar_chapa()


def test_textos_nao_cortados(j):
    j.esb.abrir_chapa(barras=[])
    pch = j.esb.pch
    fm = QFontMetrics(pch.cb_esboco.font())
    assert pch.cb_esboco.sizeHint().width() >= fm.horizontalAdvance("Barras clicadas")
    assert pch.cb_dir.sizeHint().width() >= fm.horizontalAdvance("Gravidade (−Z)")
    assert pch.cb_tipo.sizeHint().width() >= max(fm.horizontalAdvance(pch.cb_tipo.itemText(k))
                                                 for k in range(pch.cb_tipo.count()))
    j.esb.fechar_chapa()
