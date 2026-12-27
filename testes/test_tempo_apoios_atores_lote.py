"""Tempo r48: nas figuras do relatório (lote de plotter_lote) o símbolo dos apoios era posto com um add_mesh novo a
cada desenho (~1,2 ms; 210 desenhos no relatório do andaime) — a malha já era feita 1× (memo). Agora o ator também
é feito 1× por lote (plotter_lote.atores, como as abraçadeiras na r36): imagens iguais byte a byte; na vista da
tela e fora do lote, add_mesh sempre."""
from pyvista.plotting.plotter import BasePlotter as BP

from interface.janela import plotter_lote as PL
from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401


def _contar(monkeypatch):
    n = []
    orig = BP.add_mesh

    def contar(self, *a, **kw):
        if kw.get("name") == "apoios":
            n.append(1)
        return orig(self, *a, **kw)
    monkeypatch.setattr(BP, "add_mesh", contar)          # BasePlotter: também a vista da tela (pyvistaqt)
    return n


def _figuras(j, pasta, combos):
    out = j.imagens_pptx(pasta, combos, ["Deformada", "Esforço M3"])
    return [open(a, "rb").read() for o in out for _, a in o["vistas"]]


def test_mesmas_imagens_com_o_ator_dos_apoios_reaproveitado(j, tmp_path, monkeypatch):  # noqa: F811
    portico(j, "AISC 360-16")
    combos = list(j.combos_rodados())[:2]
    n = _contar(monkeypatch)
    novas = _figuras(j, tmp_path / "novo", combos)
    feitas = len(n)
    orig = PL.atores
    monkeypatch.setattr(PL, "atores", lambda j_, pl, nome, ch, fazer: fazer() if nome == "apoios"
                        else orig(j_, pl, nome, ch, fazer))          # o de antes: o ator a cada desenho
    n.clear()
    antes = _figuras(j, tmp_path / "antes", combos)
    assert len(antes) == len(novas) == 4 * 2 * len(combos) and antes == novas
    assert feitas == 1 and len(n) > feitas, (feitas, len(n))


def test_fora_do_lote_sempre(j, monkeypatch):  # noqa: F811
    portico(j, "AISC 360-16")
    n = _contar(monkeypatch)
    for _ in range(2):
        off = PL.novo(j, (400, 300))
        j.desenhar(pl=off)
        assert "apoios" in off.actors
        PL.devolver(j, off)
    j.desenhar()
    assert len(n) == 3
