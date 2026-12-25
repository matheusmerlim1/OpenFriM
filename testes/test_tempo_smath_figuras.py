"""Rodada 34 de tempo: figuras do relatório SMath (.sm) reduzidas e comprimidas em threads (nucleo/smath/relatorio).

No relatório do andaime (160 análises × 4 fotos + escala de cores = 800 figuras) a redução LANCZOS e o PNG otimizado
de cada figura, uma depois da outra, levavam ~12 s. O XML tem de sair igual ao da conta em série (e ao da rodada
anterior: a mesma receita de imagem), só que mais rápido com vários núcleos."""
from __future__ import annotations

import base64
import io
import os
import re
import time

import numpy as np
import pytest
from PIL import Image

from nucleo.smath import relatorio as SR


def _pngs(pasta, n: int, tam=(1400, 720)) -> list:
    rng = np.random.default_rng(34)
    arqs = []
    for k in range(n):
        a = np.full((tam[1], tam[0], 3), 255, np.uint8)
        a[100:600, 200 + k:1200] = rng.integers(0, 255, (500, 1000 - k, 3), dtype=np.uint8) // 4 * 4
        p = pasta / f"f{k}.png"
        Image.fromarray(a).save(p)
        arqs.append(str(p))
    return arqs


def _xml(arqs: list) -> str:
    r = SR.Relatorio("Figuras")
    r.texto("antes")
    with r.area("Imagens"):
        r.imagens([(a, f"vista {k}") for k, a in enumerate(arqs)], colunas=2, lateral=(arqs[0], 130))
    r.texto("depois")
    return re.sub(r"<id>[^<]*</id>", "", r.xml())


def _antiga(arq, larg: int) -> str:
    """A receita da rodada anterior (_figura de antes da r34), para conferir os bytes."""
    with Image.open(arq) as im:
        im = im.convert("RGB")
        w = min(larg, im.width)
        h = max(1, round(im.height * w / im.width))
        im = im.resize((w, h), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_figuras_iguais_em_serie_e_em_threads(tmp_path, monkeypatch):
    arqs = _pngs(tmp_path, 9)
    paralelo = _xml(arqs)
    monkeypatch.setattr(SR, "MAX_THREADS_FIGURA", 1)
    assert _xml(arqs) == paralelo
    larg = (SR.LARGURA_PAGINA - (130 + 9) - 9) // 2
    for a in arqs:                                         # cada figura = a da receita de antes
        assert _antiga(a, larg) in paralelo
    assert _antiga(arqs[0], 130) in paralelo               # a lateral


def test_figura_com_erro_aparece(tmp_path):
    p = tmp_path / "ruim.png"
    p.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 40)
    r = SR.Relatorio()
    with pytest.raises(Exception):
        r.imagens([(str(p), None)])
        r.xml()
    assert r._pool is None or not r._pend


@pytest.mark.skipif((os.cpu_count() or 1) < 3, reason="precisa de 3+ núcleos")
def test_figuras_em_threads_mais_rapido(tmp_path, monkeypatch):
    arqs = _pngs(tmp_path, 16)
    _xml(arqs[:2])                                          # aquece (Pillow, pool)
    t = time.perf_counter()
    _xml(arqs)
    par = time.perf_counter() - t
    monkeypatch.setattr(SR, "MAX_THREADS_FIGURA", 1)
    t = time.perf_counter()
    _xml(arqs)
    serie = time.perf_counter() - t
    assert par < 0.75 * serie, (par, serie)
