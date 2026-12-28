"""Rodada 26 de tempo: a escala de cores (PNG do matplotlib) de cada análise do Apêndice da memória vem do cache pelo
conteúdo (nucleo.legenda_cache) — antes 140 PNG (~5 s) refeitos a cada memória. Os mesmos bytes do feito na hora;
outra escala (outros dados) ou outra altura = PNG novo; com a pasta ativa, vale entre sessões."""
from nucleo import legenda_cache as LC
from nucleo import pptx_analises as PA

LEG = {"titulo": "M3 (kN·m)", "mapa": "jet", "lo": -12.5, "hi": 30.25, "n_cores": 12, "acima": False,
       "notas": {-12.5: "-12,5", 0.0: "0", 30.25: "30,25"}, "maxmin_txt": "Máx.: 30,25  Mín.: -12,5"}


def _contar(monkeypatch):
    n = []
    import matplotlib.figure as MF
    orig = MF.Figure.savefig
    monkeypatch.setattr(MF.Figure, "savefig", lambda self, *a, **k: (n.append(1), orig(self, *a, **k))[1])
    return n


def test_mesma_escala_do_cache_com_os_mesmos_bytes(tmp_path, monkeypatch):
    LC._memo.clear()
    n = _contar(monkeypatch)
    PA.legenda_png(LEG, tmp_path / "a.png")
    PA.legenda_png(dict(LEG), tmp_path / "b.png")
    assert len(n) == 1 and (tmp_path / "a.png").read_bytes() == (tmp_path / "b.png").read_bytes()
    PA.legenda_png({**LEG, "hi": 31.0}, tmp_path / "c.png")
    PA.legenda_png(LEG, tmp_path / "d.png", altura_px=400)
    assert len(n) == 3
    LC._memo.clear()                                       # sem cache: o feito na hora é o mesmo PNG
    PA.legenda_png(LEG, tmp_path / "e.png")
    assert (tmp_path / "e.png").read_bytes() == (tmp_path / "a.png").read_bytes()


def test_pasta_ativa_vale_entre_sessoes(tmp_path, monkeypatch):
    LC._memo.clear()
    with LC.ativa(tmp_path / "cache"):
        PA.legenda_png(LEG, tmp_path / "a.png")
    assert len(list((tmp_path / "cache" / "legendas").glob("*.ofp"))) == 1   # tempo-59: num pacote
    LC._memo.clear()                                       # outra sessão
    from nucleo import pacote_cache as PK
    PK.esquecer()
    n = _contar(monkeypatch)
    with LC.ativa(tmp_path / "cache"):
        PA.legenda_png(LEG, tmp_path / "b.png")
    assert not n and (tmp_path / "b.png").read_bytes() == (tmp_path / "a.png").read_bytes()
    assert LC._pasta[0] is None
