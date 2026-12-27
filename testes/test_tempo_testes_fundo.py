"""Rodada 45 de tempo (bateria): test_fundo_troca_linhas desenhava a vista da janela fora da tela (sem pixels) 3
vezes por foto além da própria foto; agora só a 1ª troca de cada passada desenha a vista — _so_foto deixa passar
só o desenho no plotter da foto (pl=…), que tem o mesmo estado. ~5,5 → ~2 s por caso (6 casos)."""
from testes.test_fundo_troca_linhas import _so_foto


def test_so_foto_desenha_so_no_plotter_da_foto():
    feitos = []

    def desenhar(*a, **k):
        feitos.append(k.get("pl"))
        return "ok"
    f = _so_foto(desenhar)
    assert f() is None and f(True) is None and feitos == []
    assert f(pl="foto") == "ok" and f(False, pl="foto") == "ok" and feitos == ["foto", "foto"]
