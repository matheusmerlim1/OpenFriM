"""Cotas do perfil junto com os pontos de alinhamento do Membro estrutural (pedido de 15/dez) — as mesmas do Editar
perfil (interface/cotas_perfil.py), giradas com o perfil."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from nucleo import modelador as M  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _cotas_desenhadas(monkeypatch, sec, ang):
    from interface import cotas_perfil as CP
    from interface.perfil_ui import SeletorInsercao
    feitas = []
    orig = CP.desenhar_cotas

    def espia(p, fm, v, T, caixa, esc, fonte, largura, girar=lambda d: d):
        feitas.append((fm, dict(v), girar))
        return orig(p, fm, v, T, caixa, esc, fonte, largura, girar)
    monkeypatch.setattr(CP, "desenhar_cotas", espia)
    w = SeletorInsercao()
    w.resize(300, 300)
    w.definir(sec, 10, ang)
    w.grab()
    return feitas


def test_alinhamento_mostra_as_cotas_do_perfil(app, monkeypatch):
    from PySide6.QtCore import QPointF
    I = M.secao_parametrica("W", "I", "A36", 250, bf=150, tf=12, tw=8)
    f = _cotas_desenhadas(monkeypatch, I, 0)
    assert f and f[0][0] == "I" and f[0][1]["d"] == pytest.approx(250) and f[0][1]["bf"] == pytest.approx(150)
    g = _cotas_desenhadas(monkeypatch, I, 90)[0][2](QPointF(24, 0))     # cota à direita gira para cima
    assert g.x() == pytest.approx(0, abs=1e-9) and g.y() == pytest.approx(-24)
    t = _cotas_desenhadas(monkeypatch, M.secao_parametrica("T", "Pipe", "A36", 168.3, tw=10.97), 0)
    assert t[0][0] == "Pipe" and t[0][1]["d"] == pytest.approx(168.3)


def test_perfil_sem_dimensoes_nao_quebra(app, monkeypatch):
    from interface.perfil_ui import SeletorInsercao
    monkeypatch.setattr("nucleo.perfil_editavel.dimensoes_de", lambda s, cat=None: (_ for _ in ()).throw(ValueError()))
    w = SeletorInsercao()
    w.resize(240, 240)
    w.definir(M.secao_parametrica("W", "I", "A36", 250, bf=150, tf=12, tw=8), 5, 30)
    assert not w.grab().isNull()
