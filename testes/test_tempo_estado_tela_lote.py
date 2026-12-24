"""Rodada 26 de tempo: a chave de cada figura da memória (cache_figuras.estado_tela) procurava todos os widgets da
janela (findChildren de 4 tipos) a cada figura — 760 figuras = ~1,8 s. Dentro do lote de figuras a lista de widgets
é feita 1× (os valores continuam lidos a cada figura): o mesmo estado, e mudar uma caixa muda a chave."""
from interface.janela import cache_figuras as CF
from interface.janela import plotter_lote as PL
from testes.test_simulacoes import app, j  # noqa: F401


def test_estado_igual_e_widgets_procurados_uma_vez(j, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QCheckBox
    bt = QCheckBox(j)
    bt.setObjectName("ck_teste_r26")
    fora = CF.estado_tela(j)
    n = []
    orig = type(j).findChildren
    monkeypatch.setattr(type(j), "findChildren", lambda self, *a: (n.append(1), orig(self, *a))[1])
    with PL.lote(j):
        dentro = [CF.estado_tela(j) for _ in range(5)]
        assert len(n) == 4                                    # 4 tipos, 1× no lote
        bt.setChecked(not bt.isChecked())
        mudou = CF.estado_tela(j)
        bt.setChecked(not bt.isChecked())
    assert all(d == fora for d in dentro)
    assert mudou != fora and mudou["o:" + bt.objectName()] != fora["o:" + bt.objectName()]
