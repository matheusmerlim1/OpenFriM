"""Rodada 26 de tempo: as imagens do PowerPoint/Apêndice da memória (cada resultado de cada combinação em 4 ângulos)
desenhavam o modelo inteiro 4 vezes; agora desenham uma vez e só a câmera volta à do plotter novo entre os
ângulos (imagem_analise(angulos=…), plotter_lote.recomecar_camera). PNG igual byte a byte ao de antes (um desenho
por ângulo), dentro e fora do lote, também com figura vinda do cache."""
import pytest

from interface.janela import plotter_lote as PL
from nucleo import cache_disco as CD
from nucleo.pptx_analises import ANGULOS, TAMANHO_IMAGEM
from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401

VISTAS = ("Deformada", "Esforço M3", "Razão (norma)", "Tensão de von Mises")


def _antes(j, pasta, c, v):
    for cam, nome in ANGULOS:
        j.imagem_analise(pasta / f"{nome}.png", c, v, TAMANHO_IMAGEM, cam, limpa=True, escala_def=0.0, aparar=True)
    return dict(j.ultima_imagem)


def _depois(j, pasta, c, v):
    ang = [(pasta / f"{nome}.png", cam) for cam, nome in ANGULOS]
    j.imagem_analise(None, c, v, TAMANHO_IMAGEM, limpa=True, escala_def=0.0, aparar=True, angulos=ang)
    return dict(j.ultima_imagem)


@pytest.mark.parametrize("no_lote", [True, False])
def test_quatro_angulos_um_desenho_iguais(j, tmp_path, no_lote, monkeypatch):  # noqa: F811
    portico(j, "AISC 360-16")
    j.aisc = j.proj.verificar_aisc("1a", True, "interno")
    desenhos = []
    orig = type(j).desenhar
    for v in VISTAS:
        a, b = tmp_path / f"a{v}", tmp_path / f"b{v}"
        a.mkdir()
        b.mkdir()
        ia = _antes(j, a, "C1", v)
        monkeypatch.setattr(type(j), "desenhar", lambda self, *x, **k: (desenhos.append(1), orig(self, *x, **k))[1])
        if no_lote:
            with PL.lote(j):
                ib = _depois(j, b, "C1", v)
        else:
            ib = _depois(j, b, "C1", v)
        monkeypatch.setattr(type(j), "desenhar", orig)
        for _, nome in ANGULOS:
            assert (a / f"{nome}.png").read_bytes() == (b / f"{nome}.png").read_bytes(), (v, nome)
        assert ia["cab"] == ib["cab"] and ia["legenda"] == ib["legenda"]
        assert ib["arquivo"].endswith("Isométrica.png")
    # fora do lote: um plotter por ângulo; no lote, 1 desenho por vista — menos a razão, cuja legenda de caixa vai
    # para a faixa (mexe no plotter): essa desenha de novo em cada ângulo
    assert len(desenhos) == ((len(VISTAS) - 1) + 4 if no_lote else 4 * len(VISTAS))


def test_angulos_com_parte_no_cache(j, tmp_path, monkeypatch):  # noqa: F811
    portico(j, "AISC 360-16")
    CD.ativar(j.proj, tmp_path / "cache")
    try:
        a = tmp_path / "a"
        a.mkdir()
        with PL.lote(j):
            _antes(j, a, "C1", "Esforço M3")                     # as 4 no cache
        for _, nome in ANGULOS[1:3]:
            next((tmp_path / "cache" / "figuras").glob("*.png")).unlink()   # tira duas do cache
        b = tmp_path / "b"
        b.mkdir()
        with PL.lote(j):
            _depois(j, b, "C1", "Esforço M3")
        for _, nome in ANGULOS:
            assert (a / f"{nome}.png").read_bytes() == (b / f"{nome}.png").read_bytes(), nome
    finally:
        CD.desativar(j.proj)
