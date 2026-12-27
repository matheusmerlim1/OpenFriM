"""Tempo r44: os realces que são só da tela — item escolhido na árvore (ciano), seleção/prévia do PropertyManager e
seleção/prévia do painel de cargas — passavam por _realces também no plotter das figuras do relatório, do PowerPoint
(limpa) e da "Adicionar figura". Como o magenta do Conferir entradas (r43), agora só a tela os leva: a figura com o
realce ligado sai igual à sem ele, e na vista ele continua."""
import io
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401


def _img(p) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(open(p, "rb").read())).convert("RGB"), int)


def _figuras(j, pasta, nome):
    """Figura do relatório e a limpa do PowerPoint, mesma câmera."""
    a, b = pasta / f"{nome}.png", pasta / f"{nome}_limpa.png"
    j.imagem_analise(a, "C1", "Esforço M3", (480, 320), camera="iso", escala_def=0.0)
    j.imagem_analise(b, "C1", "Esforço M3", (480, 320), camera="iso", limpa=True, escala_def=0.0)
    return _img(a), _img(b)


def _pm(j, m):
    barras = list(m.barras)[:2]
    return SimpleNamespace(modo="barra", alvo="barras", sel=barras, lb_titulo=SimpleNamespace(text=lambda: "Seção"),
                           contornos_area=lambda: ([], []), desenhar_previa_girar=lambda pl: None)


def _ligar(j, m, caso, mp):
    """Liga o realce de tela do caso (sem abrir painéis de verdade: só o estado que _realces lê)."""
    if caso == "arvore":
        j.destaque = ("secao", m.barras[next(iter(m.barras))]["secao"])
    elif caso == "pm":
        mp.setattr(j, "pm", _pm(j, m))
        mp.setattr(j, "pm_ativo", True)
    else:
        nos = list(m.juntas)[:2]
        mp.setattr(j, "cc_ativo", lambda: True)
        mp.setattr(j, "cc_tipo", "no")
        mp.setattr(j, "cc_sel", nos)
        mp.setattr(j, "cc_realce", nos[0])


@pytest.mark.parametrize("caso", ["arvore", "pm", "cargas"])
def test_realce_de_tela_fora_das_figuras(j, tmp_path, caso):  # noqa: F811
    portico(j, "AISC 360-16")
    m = j.proj.sap
    j.destaque = None
    sem, sem_l = _figuras(j, tmp_path, "sem")
    j.desenhar()
    n_sem = len(j.vista.renderer.actors)
    with pytest.MonkeyPatch.context() as mp:
        _ligar(j, m, caso, mp)
        try:
            com, com_l = _figuras(j, tmp_path, "com")
            j.desenhar()
            n_com = len(j.vista.renderer.actors)
        finally:
            j.destaque = None
    assert np.abs(sem - com).max() <= 2 and np.abs(sem_l - com_l).max() <= 2
    assert n_com > n_sem                                  # na tela o realce continua


def test_adicionar_figura_sem_realce(j, tmp_path):  # noqa: F811
    """A "Adicionar figura" (Imagem da vista, plotter próprio com _tema_render) também sai sem o ciano da árvore."""
    portico(j, "AISC 360-16")
    m = j.proj.sap
    j.destaque = None
    a = j.salvar_figura(str(tmp_path / "a.png"), tamanho=(480, 320))
    j.destaque = ("secao", m.barras[next(iter(m.barras))]["secao"])
    try:
        b = j.salvar_figura(str(tmp_path / "b.png"), tamanho=(480, 320))
    finally:
        j.destaque = None
    assert np.abs(_img(a) - _img(b)).max() <= 2
