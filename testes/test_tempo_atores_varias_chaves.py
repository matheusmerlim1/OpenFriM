"""Tempo r37: no PowerPoint as vistas de cada combinação se alternam (Deformada, Esforço, Razão…) e
plotter_lote.atores guardava só a última chave — as abraçadeiras eram refeitas em 189 de 233 desenhos do relatório do
andaime. Agora guarda até ATORES_CHAVES chaves por nome: as mesmas imagens, byte a byte, e um desenho por chave."""
from interface.janela import plotter_lote as PL
from testes.test_abracadeiras_vista import _verificado
from testes.test_simulacoes import app, j  # noqa: F401


def _figuras(j, pasta, vistas):
    out = j.imagens_pptx(pasta, ["W", "W", "W"], vistas)
    return [open(a, "rb").read() for o in out for _, a in o["vistas"]]


def test_vistas_alternadas_mesmas_imagens_um_desenho_por_chave(j, tmp_path, monkeypatch):  # noqa: F811
    _verificado(j, tmp_path, "todas")
    vistas = [j.cb_vista.itemText(k) for k in range(j.cb_vista.count())][:3]
    assert len(vistas) == 3
    n = []
    orig = type(j)._desenhar_abracadeiras

    def contar(self, *a, **kw):
        n.append(1)
        return orig(self, *a, **kw)
    monkeypatch.setattr(type(j), "_desenhar_abracadeiras", contar)
    novas = _figuras(j, tmp_path / "novo", vistas)
    feitas = len(n)
    monkeypatch.setattr(PL, "atores", lambda j_, pl, nome, chave, fazer: fazer())   # o de antes: a cada figura
    n.clear()
    antes = _figuras(j, tmp_path / "antes", vistas)
    assert len(antes) == len(novas) == 36 and antes == novas
    assert feitas <= 3 < 9 <= len(n), (feitas, len(n))   # 3 combinações × 3 vistas: antes ≥ 9, agora ≤ 1 por vista


def test_chaves_limitadas(j, tmp_path):  # noqa: F811
    with PL.lote(j):
        off = PL.novo(j, (200, 150))
        for k in range(PL.ATORES_CHAVES + 5):
            PL.atores(j, off, "x", (k,), lambda: None)
        assert [c for c, _ in j._memo_lote["atores:x"][1]] == [(k,) for k in range(5, PL.ATORES_CHAVES + 5)]
        PL.devolver(j, off)
