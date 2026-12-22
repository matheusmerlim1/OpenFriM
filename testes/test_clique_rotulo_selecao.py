"""Clique na vista com painel de fixação/carga aberto: seleciona o nó mesmo com rótulos de valor por perto (22/dez:
os rótulos arrastáveis do resultado anterior ficavam guardados e o clique no nó virava 'arrastar rótulo')."""
import numpy as np

from testes.test_chapas import app, j  # noqa: F401
from testes.test_trelica_perfis_ui import _abrir


class _Ev:
    """Evento do interactor com posição fixa (sem Ctrl, sem repetição)."""

    def __init__(self, x, y):
        self.x, self.y = x, y

    def GetEventPosition(self):
        return self.x, self.y

    def GetControlKey(self):
        return 0

    def GetRepeatCount(self):
        return 0

    def GetCommand(self, _tag):
        return type("C", (), {"SetAbortFlag": lambda *_: None})()


def _modelo(j, monkeypatch):
    esb = _abrir(j, monkeypatch, tubos=2, h0=300.0, painel=800.0, padrao="pratt", p_banzo="Pipe100STD",
                 p_montante="Pipe50STD", p_diagonal="Pipe50STD")
    assert esb.recarregar()
    j.canto._ok()
    return j.proj.sap


def test_desenhar_limpa_rotulos_do_resultado_anterior(j, monkeypatch):
    _modelo(j, monkeypatch)
    j._rotulos_vista = [("x", np.zeros(3), np.zeros(3))]
    j.desenhar()
    assert j._rotulos_vista == []


def test_clique_na_fixacao_seleciona_no_mesmo_com_rotulo_sob_o_cursor(j, monkeypatch):
    m = _modelo(j, monkeypatch)
    no = next(iter(m.juntas))
    for tipo in ("apoio", "no"):
        j.abrir_carga_clique(tipo)
        assert j.cc_ativo()
        j.ck_valores.setChecked(True)
        monkeypatch.setattr(j, "_arrastaveis", lambda: [("k", np.zeros(3), np.zeros(3))])
        monkeypatch.setattr(j, "_rotulo_sob", lambda x, y, raio=14: 0)       # um rótulo bem em cima do nó
        monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: no if alvo == "nos" else None)
        j._clique_tela(_Ev(100, 100), None)
        j._soltou(_Ev(100, 100), None)
        assert getattr(j, "_arrasto_rot", None) is None
        assert no in j.cc_sel, tipo
        j.cc_fechar()
