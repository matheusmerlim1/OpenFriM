"""Rodada 26 de tempo: o PNG das figuras da memória é comprimido UMA vez numa thread (nucleo.png_fundo) e gravado no
arquivo da figura e no cache em disco — antes a compressão (~7 s em 760 figuras) e a cópia para o cache (~3 s) eram
na thread do desenho. Os bytes são os do Image.save(caminho) de antes; num lote a figura sai em 2º plano e o fim
do lote espera todas; fora de um lote grava na hora."""
import threading

import numpy as np
import pytest
from PIL import Image

from nucleo import png_fundo as PF


def _img(k=0):
    r = np.random.default_rng(k)
    a = np.zeros((120, 200, 3), np.uint8)
    a[20:90, 30:150] = r.integers(0, 255, (70, 120, 3), dtype=np.uint8)
    return a


def test_mesmos_bytes_do_save_de_antes(tmp_path):
    a = _img()
    Image.fromarray(a).save(tmp_path / "antes.png")
    PF.gravar(a, tmp_path / "depois.png", [tmp_path / "cache" / "x.png"])
    antes = (tmp_path / "antes.png").read_bytes()
    assert (tmp_path / "depois.png").read_bytes() == antes == (tmp_path / "cache" / "x.png").read_bytes()
    im = Image.fromarray(a).crop((10, 10, 150, 100))
    im.save(tmp_path / "c_antes.png")
    PF.gravar(im, tmp_path / "c_depois.png")
    assert (tmp_path / "c_antes.png").read_bytes() == (tmp_path / "c_depois.png").read_bytes()


def test_no_lote_em_segundo_plano_e_fim_espera_todas(tmp_path, monkeypatch):
    threads = set()
    orig = PF.codificar
    monkeypatch.setattr(PF, "codificar", lambda im: (threads.add(threading.current_thread().name), orig(im))[1])
    arrs = [_img(k) for k in range(15)]
    with PF.lote():
        with PF.lote():                                   # aninhado (imagens_pptx dentro do relatório)
            for k, a in enumerate(arrs):
                PF.gravar(a, tmp_path / f"{k}.png")
                a[:] = 0                                  # o VTK reaproveita o array: a cópia já foi feita
        assert all((tmp_path / f"{k}.png").exists() for k in range(15))
    assert all(t.startswith("png") for t in threads)
    for k in range(15):
        assert (tmp_path / f"{k}.png").read_bytes() == PF.codificar(_img(k))
    assert not PF.em_lote() and PF._estado["pool"] is None


def test_erro_de_gravacao_sobe_no_fim_do_lote(tmp_path):
    (tmp_path / "pasta.png").mkdir()                     # destino é uma pasta: não grava
    with pytest.raises(OSError):
        with PF.lote():
            PF.gravar(_img(), tmp_path / "pasta.png")
    assert not PF.em_lote()
