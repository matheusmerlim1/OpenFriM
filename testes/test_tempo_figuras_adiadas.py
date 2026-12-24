"""Rodada 26 de tempo: as figuras "vista:combinação" da memória (2 vistas × 70 combinações = 140 desenhos no galpão)
eram todas desenhadas, e o Word usa poucas (pior combinação, flechas; o Apêndice já leva as 4 vistas de cada
análise). Agora são desenhadas quando a memória as lê (imagens_figura.FigurasAdiadas). O .docx sai igual ao de
desenhar todas antes: mesmo texto e mesmas imagens (até o ruído de 1–2 níveis de cor que duas rodadas do VTK já
dão — o mesmo dos testes do plotter em lote)."""
import zipfile

from interface.janela import imagens_figura as IF
from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, combinacao, j  # noqa: F401


def _docx(arq) -> dict:
    with zipfile.ZipFile(arq) as z:
        return {n: z.read(n) for n in z.namelist() if n.startswith("word/media/") or n == "word/document.xml"}


def test_figuras_adiadas_mesmo_docx_e_menos_desenhos(j, tmp_path, monkeypatch):  # noqa: F811
    portico(j, "AISC 360-16")
    combinacao(j, "C2")
    from testes.test_simulacoes import analisar
    analisar(j, ["C1", "C2"])
    combos, vistas = ["C1", "C2"], ["Deformada", "Esforço M3"]
    pedidos = []
    orig = type(j).imagem_analise
    monkeypatch.setattr(type(j), "imagem_analise",
                        lambda self, arq, c, v, *a, **k: (pedidos.append((c, v)), orig(self, arq, c, v, *a, **k))[1])
    dados = {"titulo": "T", "verificar": True, "data": "24/12/2026"}
    j.gerar_relatorio({"word": tmp_path / "a" / "mc.docx"}, combos, vistas, dict(dados))
    adiado = [p for p in pedidos if p[1] in vistas]
    pedidos.clear()
    monkeypatch.setattr(IF.FigurasAdiadas, "adiar", lambda self, k, fazer: (self._ordem.append(k), fazer()))   # todas
    j.gerar_relatorio({"word": tmp_path / "b" / "mc.docx"}, combos, vistas, dict(dados))
    todas = [p for p in pedidos if p[1] in vistas]
    a, b = _docx(tmp_path / "a" / "mc.docx"), _docx(tmp_path / "b" / "mc.docx")
    assert a.keys() == b.keys() and a["word/document.xml"] == b["word/document.xml"]
    import io
    import numpy as np
    from PIL import Image
    for k in a:
        if a[k] != b[k]:
            x, y = (np.asarray(Image.open(io.BytesIO(v)).convert("RGB"), int) for v in (a[k], b[k]))
            assert x.shape == y.shape and np.abs(x - y).max() <= 2, k   # ruído de 1–2 níveis entre 2 rodadas
    assert len(adiado) < len(todas)


def test_mapa_adiado_le_uma_vez_e_mantem_a_ordem():
    feitos = []
    prontas = {"iso": "iso.png"}
    f = IF.FigurasAdiadas(prontas)
    f.adiar("D:C1", lambda: (feitos.append(1), prontas.__setitem__("D:C1", "d.png")))
    assert list(f) == ["iso", "D:C1"] and len(f) == 2 and "D:C1" in f and not feitos
    assert f.get("D:C1") == "d.png" and f["D:C1"] == "d.png" and feitos == [1]
    assert f.get("nada") is None and "nada" not in f
