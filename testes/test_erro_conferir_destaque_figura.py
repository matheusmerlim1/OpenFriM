"""Tempo r43: o realce magenta do "Conferir entradas" (conferir_entradas.desenhar_destaque, via cc_desenhar) saía
nas figuras do relatório/memória quando um item estava escolhido na janela do Conferir. O realce é só da tela: a
figura com o item escolhido sai igual à sem ele (e na vista ele continua)."""
import io

import numpy as np
from PIL import Image

from interface.janela.conferir_entradas import COR_DESTAQUE
from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401

MAGENTA = np.array([int(COR_DESTAQUE[k:k + 2], 16) for k in (1, 3, 5)])


def _img(p) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(open(p, "rb").read())).convert("RGB"), int)


def _magenta(img) -> int:
    return int((np.abs(img - MAGENTA).max(axis=2) <= 40).sum())


def test_realce_do_conferir_fora_das_figuras(j, tmp_path):  # noqa: F811
    portico(j, "AISC 360-16")
    m = j.proj.sap
    barras = list(m.barras)[:2]
    nos = [m.barras[barras[0]]["i"]]
    j.destaque = None
    # r53: 1ª figura da janela só para aquecer — a colocação dos rótulos usa os do quadro anterior (VTK
    # LastLabelsPlaced) e o 1º quadro de uma janela nova não tem anterior; assim "sem" e "com" vêm ambas depois de
    # um quadro da mesma figura (o teste falhava às vezes na bateria grande, passando sozinho)
    j.imagem_analise(tmp_path / "aquece.png", "C1", "Esforço M3", (640, 400), camera="iso", escala_def=0.0)
    j.imagem_analise(tmp_path / "sem.png", "C1", "Esforço M3", (640, 400), camera="iso", escala_def=0.0)
    j.destaque = ("conferir", tuple(nos), tuple(barras))
    try:
        j.imagem_analise(tmp_path / "com.png", "C1", "Esforço M3", (640, 400), camera="iso", escala_def=0.0)
        j.imagem_analise(tmp_path / "limpa.png", "C1", "Esforço M3", (640, 400), camera="iso", limpa=True,
                         escala_def=0.0)
        sem, com = _img(tmp_path / "sem.png"), _img(tmp_path / "com.png")
        assert _magenta(com) == 0 and _magenta(_img(tmp_path / "limpa.png")) == 0
        assert np.abs(sem - com).max() <= 2, (np.abs(sem - com).max(), int((np.abs(sem - com) > 2).any(axis=2).sum()))
        antes = len(j.vista.renderer.actors)          # na tela o realce continua: 2 atores a mais (barras e nós)
        j.desenhar()
        com_tela = len(j.vista.renderer.actors)
        j.destaque = None
        j.desenhar()
        assert com_tela == len(j.vista.renderer.actors) + 2 and antes >= 0, (antes, com_tela,
                                                                             len(j.vista.renderer.actors))
    finally:
        j.destaque = None
