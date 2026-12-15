"""Barra de vista heads-up (como a do SOLIDWORKS no alto da área gráfica)."""
from interface import barra_vista as B


def test_botoes_centrados_no_alto():
    c = B.centros()
    xs = [x for x, _ in c.values()]
    assert abs(min(xs) + max(xs)) < 1e-6            # simétricos em torno do meio
    assert all(y < 0 for _, y in c.values())        # abaixo da borda de cima
    assert list(c) == [b[0] for b in B.BOTOES]


def test_botao_em_acha_cada_botao_e_nada_fora():
    w, h = 1200, 800
    for ch, (cx, cy) in B.centros().items():
        assert B.botao_em(w / 2 + cx, h + cy, (w, h)) == ch
    assert B.botao_em(10, 10, (w, h)) is None
    assert B.botao_em(w / 2, h / 2, (w, h)) is None


def test_tracos_de_todos_os_icones_ficam_no_botao():
    for ch, (cx, cy) in B.centros().items():
        for tr in B.tracos(ch):
            assert len(tr) >= 2
            for x, y in tr:
                assert abs(x - cx) <= B.TAM / 2 + 1e-6 and abs(y - cy) <= B.TAM / 2 + 1e-6


def test_clicar_chama_camera_e_enquadrar():
    class V:
        class renderer:
            @staticmethod
            def GetSize():
                return (1000, 600)
    chamadas = []

    class J:
        vista = V

        def camera(self, c):
            chamadas.append(("camera", c))

        def enquadrar(self):
            chamadas.append(("enquadrar",))

        def desenhar(self):
            pass
    b = B.BarraVista(J())
    cx, cy = B.centros(b._com_esboco())["xz"]                 # sem esboço: "Normal a" fora, os outros se ajustam
    assert b.clicar(500 + cx, 600 + cy)
    cx, cy = B.centros(False)["ajustar"]
    assert b.clicar(500 + cx, 600 + cy)
    assert not b.clicar(5, 5)
    assert chamadas == [("camera", "xz"), ("enquadrar",)]


def test_normal_a_so_no_esboco():
    """10/dez: "em uma análise esse ícone não tem função" — Normal a só aparece no esboço."""
    from interface import barra_vista as B
    assert "esboco" in B.centros(True) and "esboco" not in B.centros(False)
    assert len(B.centros(False)) == len(B.BOTOES) - 1
    cx, cy = B.centros(True)["esboco"]
    w, h = 800, 600
    assert B.botao_em(w / 2 + cx, h + cy, (w, h), True) == "esboco"
    assert B.botao_em(w / 2 + cx, h + cy, (w, h), False) != "esboco"


def test_ajustar_a_selecao_centraliza_ou_enquadra_tudo():
    """Pedido de 16/dez: botão Ajustar à seleção — com barras selecionadas, a câmera enquadra só elas; sem nada, o
    modelo todo (Ajustar à tela)."""
    import numpy as np
    from types import SimpleNamespace
    sap = SimpleNamespace(juntas={1: np.zeros(3), 2: np.array([1000.0, 0, 0]), 3: np.array([50000.0, 0, 0])},
                          barras={1: {"i": 1, "j": 2}, 2: {"i": 2, "j": 3}})
    chamadas = []

    class V:
        def reset_camera(self, bounds):
            chamadas.append(bounds)

        def render(self):
            pass
    sel = {1}
    j = SimpleNamespace(proj=SimpleNamespace(sap=sap), vista=V(), barras_realcadas=lambda: set(sel),
                        enquadrar=lambda: chamadas.append("tudo"), esb=None)
    B.enquadrar_selecao(j)
    b = chamadas[-1]
    assert b[0] < 0 < 1000 < b[1] < 5000                                  # só a barra 1 (0–1000), não o modelo
    sel.clear()
    B.enquadrar_selecao(j)
    assert chamadas[-1] == "tudo"
    assert "selecao" in B.centros(False)
