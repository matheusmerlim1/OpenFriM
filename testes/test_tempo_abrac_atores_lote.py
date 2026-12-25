"""Tempo r36: nas figuras do relatório (lote de plotter_lote) as marcas e os rótulos das abraçadeiras eram refeitos a
cada figura (~10 ms por desenho; 160 figuras × até 4 desenhos no andaime, ~2,5 s). Agora plotter_lote.atores faz os
atores 1× por chave e os reaproveita: as imagens são as mesmas, byte a byte; outra chave (modo) faz de novo; na vista
da tela, sempre de novo."""
import pyvista as pv

from interface.janela import plotter_lote as PL
from testes.test_abracadeiras_vista import _verificado
from testes.test_simulacoes import app, j  # noqa: F401


def _contar(monkeypatch):
    n = []
    orig = pv.Plotter.add_point_labels

    def contar(self, *a, **kw):
        n.append(1)
        return orig(self, *a, **kw)
    monkeypatch.setattr(pv.Plotter, "add_point_labels", contar)
    return n


def _figuras(j, pasta):
    out = j.imagens_pptx(pasta, ["W", "W", "W"], [j.cb_vista.currentText()])
    return [open(a, "rb").read() for o in out for _, a in o["vistas"]]


def test_mesmas_imagens_com_atores_reaproveitados(j, tmp_path, monkeypatch):  # noqa: F811
    _verificado(j, tmp_path, "todas")
    n = _contar(monkeypatch)
    novas = _figuras(j, tmp_path / "novo")
    feitas = len(n)
    monkeypatch.setattr(PL, "atores", lambda j_, pl, nome, chave, fazer: fazer())   # o de antes: a cada figura
    n.clear()
    antes = _figuras(j, tmp_path / "antes")
    assert len(antes) == len(novas) == 12 and antes == novas
    assert feitas == 3 and len(n) == 12 * feitas, (feitas, len(n))   # tubo, todas e maior: só no 1º desenho


def test_outra_chave_refaz_e_fora_do_lote_sempre(j, tmp_path, monkeypatch):  # noqa: F811
    _verificado(j, tmp_path, "todas")
    n = _contar(monkeypatch)
    with PL.lote(j):
        for modo in ("todas", "todas", "maior", "maior"):
            j.abrac_modo = modo
            off = PL.novo(j, (400, 300))
            j.desenhar(pl=off)
            assert "abrac_maior" in off.actors
            PL.devolver(j, off)
        assert len(n) == 5                                       # todas: 3 rótulos; maior: 2 (tubo e nó)
    n.clear()
    for _ in range(2):                                           # fora do lote: sempre de novo
        off = PL.novo(j, (400, 300))
        j.desenhar(pl=off)
        PL.devolver(j, off)
    assert len(n) == 4
