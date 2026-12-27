"""Imagens geradas com a legenda de perfis numa faixa à parte — regressão de 18/dez: no --print, na Imagem da vista e
nas imagens do relatório/memória a legenda das seções ficava POR CIMA do modelo."""
from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtGui import QImage

from interface.janela import legenda_caixa as LC
from testes.test_simulacoes import app, j  # noqa: F401


def _cruza(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _pintados(png: str, caixa, H: int) -> int:
    """Pixels não brancos (menor de R, G, B < 200) dentro da caixa (x0, y0, x1, y1 em pixels VTK, origem embaixo).
    r47: pela imagem inteira num array (era pixelColor pixel a pixel, ~1 s por figura grande); mesma contagem."""
    im = QImage(png).convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = im.width(), im.height()
    rgba = np.frombuffer(im.constBits(), np.uint8, count=h * im.bytesPerLine()).reshape(h, im.bytesPerLine())
    rgba = rgba[:, :4 * w].reshape(h, w, 4)
    x0, y0, x1, y1 = (int(round(v)) for v in caixa)
    sub = rgba[max(H - y1, 0):max(min(H - y0, h), 0), max(x0, 0):max(min(x1, w), 0), :3]
    return int((sub.min(axis=2) < 200).sum()) if sub.size else 0


def _confere(info, png=None, H=None):
    assert info and info["modelo"] and info["legendas"]
    for leg in info["legendas"]:
        assert leg[0] >= info["faixa"] - 1                       # legenda dentro da faixa da direita
        assert not _cruza(info["modelo"], leg), (info["modelo"], leg)
        if png:
            assert _pintados(png, leg, H) > 20                    # a legenda saiu na imagem
    assert info["modelo"][2] <= info["faixa"] + 1                 # o modelo não entra na faixa
    if png:
        assert _pintados(png, info["modelo"], H) > 20             # e o modelo também


@pytest.fixture
def viga(j):  # noqa: F811
    LC.esquecer(j.cfg)
    LC.guardar(j.cfg, "legenda_secoes", 0.40, 0.45)               # na tela, arrastada para o meio do modelo
    j.novo("viga")
    j.cb_vista.setCurrentText("Modelo (seções)")
    j.desenhar()
    yield j
    LC.esquecer(j.cfg)


def test_imagem_da_vista_legenda_fora_do_modelo(viga, tmp_path):
    png = viga.salvar_figura(str(tmp_path / "vista.png"), tamanho=(800, 500))
    _confere(viga._faixa_fig, png, 500)


def test_print_da_janela_legenda_fora_do_modelo(viga, tmp_path):
    viga.print_janela(str(tmp_path / "janela.png"))
    _confere(viga._faixa_fig)


def test_imagem_do_relatorio_legenda_fora_do_modelo(viga, tmp_path):
    png = viga.imagem_analise(tmp_path / "rel.png", viga.cb_combo.currentText(), "Modelo (seções)",
                              tamanho=(900, 600), camera="iso")
    _confere(viga._faixa_fig, png, 600)


def test_sem_legenda_nao_muda_nada(viga, tmp_path):
    viga.ck_legenda.setChecked(False)
    viga.cb_vista.setCurrentText("Cargas")                        # sem legenda de caixa
    viga.salvar_figura(str(tmp_path / "c.png"), tamanho=(400, 300))
    assert viga._faixa_fig is None


# ---- barra de cores dos resultados (scalar bar) também na faixa (18/dez) -------------------------------------------
@pytest.fixture
def deformada(j):  # noqa: F811
    from vtkmodules.vtkRenderingAnnotation import vtkScalarBarActor
    j.novo("viga")
    combo = j.cb_combo.currentText()
    j._rodou(j.proj.rodar(combo, "1a", "interno"))
    j.ck_legenda.setChecked(True)
    j.cb_vista.setCurrentText("Deformada")
    j.desenhar()
    assert any(isinstance(a, vtkScalarBarActor) for a in j.vista.renderer.GetViewProps())   # na tela: na vista
    yield j


def _confere_barra(info, png=None, H=None):
    _confere(info, png, H)
    assert info["barras"], "a barra de cores não foi para a faixa"
    for bc in info["barras"]:
        assert bc[0] >= info["faixa"] - 1 and not _cruza(info["modelo"], bc), (info["modelo"], bc)


def test_imagem_da_vista_barra_de_cores_fora_do_modelo(deformada, tmp_path):
    png = deformada.salvar_figura(str(tmp_path / "def.png"), tamanho=(800, 500))
    _confere_barra(deformada._faixa_fig, png, 500)


def test_print_da_janela_barra_de_cores_fora_do_modelo(deformada, tmp_path):
    deformada.print_janela(str(tmp_path / "janela_def.png"))
    _confere_barra(deformada._faixa_fig)


def test_imagem_do_relatorio_barra_de_cores_fora_do_modelo(deformada, tmp_path):
    png = deformada.imagem_analise(tmp_path / "rel_def.png", deformada.cb_combo.currentText(), "Deformada",
                                   tamanho=(900, 600), camera="iso")
    _confere_barra(deformada._faixa_fig, png, 600)


def test_barra_de_cores_maxmin_vai_junto(deformada, tmp_path):
    """O texto 'Máx./Mín.' que fica embaixo da barra também sai do modelo (vai para o renderer da faixa)."""
    import pyvista as pv
    off = pv.Plotter(off_screen=True, window_size=(800, 500))
    try:
        deformada.desenhar(pl=off)
        deformada._mesma_camera(off)
        from interface.janela import legenda_faixa as LF
        mm = off.actors.get("legenda_maxmin")
        assert mm is not None and off.renderer.HasViewProp(mm)
        info = LF.separar(off)
        assert info and info["barras"]
        assert off._faixa_legendas.HasViewProp(mm) and not off.renderer.HasViewProp(mm)
    finally:
        off.close()


@pytest.mark.parametrize("modelo", ["predio", "galpao"])
@pytest.mark.parametrize("pos", [(0.40, 0.45), (0.8, 0.9)])
def test_figura_grande_legenda_fora_do_modelo(j, tmp_path, modelo, pos):  # noqa: F811
    """17/dez: em figuras grandes (Imagem da vista no tamanho padrão, 2000 × 1250) a legenda das seções saía no meio
    da imagem — modelos com várias seções e a legenda arrastada na tela para o meio ou para o canto."""
    LC.esquecer(j.cfg)
    LC.guardar(j.cfg, "legenda_secoes", *pos)
    j.novo(modelo)
    j.cb_vista.setCurrentText("Modelo (seções)")
    j.desenhar()
    png = j.salvar_figura(str(tmp_path / "grande.png"))           # tamanho padrão (grande)
    assert QImage(png).width() == 2000
    _confere(j._faixa_fig, png, 1250)
    LC.esquecer(j.cfg)


def test_memoria_deslocamento_na_geometria_indeformada(deformada, tmp_path):
    """Memória (20/dez): resultado com escala de deformação 0 (geometria original), mapa de cores e barra mantidos,
    título "deslocamento (mm) — geometria indeformada" sem "escala N×"; a tela não muda."""
    c = deformada.cb_combo.currentText()
    png = deformada.imagem_analise(tmp_path / "mem_def.png", c, "Deformada", tamanho=(900, 600), camera="iso",
                                   escala_def=0.0)
    _confere_barra(deformada._faixa_fig, png, 600)
    cab = deformada.ultima_imagem["cab"]
    assert "deslocamento (mm) — geometria indeformada" in cab and "escala" not in cab and "×" not in cab
    assert deformada._fator_fig is None
    deformada.desenhar()
    assert deformada._txt_deformacao != "geometria indeformada"          # tela: escala dela


def test_imagens_memoria_pedem_escala_zero(deformada, tmp_path, monkeypatch):
    pedidos = []

    def falso(arq, combo, vista, **kw):
        pedidos.append((vista, kw.get("escala_def", "tela")))
        return str(arq)
    monkeypatch.setattr(deformada, "imagem_analise", falso)
    f = deformada.imagens_memoria(tmp_path, [deformada.cb_combo.currentText()], ["Deformada", "Esforço M3"])
    [f[k] for k in f]                                  # r26: vista × combinação desenhada quando lida
    res = [e for v, e in pedidos if v in ("Deformada", "Esforço M3")]
    assert res and all(e == 0.0 for e in res)
    pedidos.clear()
    f = deformada.imagens_memoria(tmp_path, [deformada.cb_combo.currentText()], ["Deformada"], deformada=True)
    [f[k] for k in f]
    assert [e for v, e in pedidos if v == "Deformada"] == [None]


def test_figura_das_reacoes_numera_os_nos_de_apoio(deformada, tmp_path, monkeypatch):
    """20/dez: a tabela de reações cita nós — a memória ganha a figura "reacoes" com "Nó N" em cada apoio."""
    rot = []
    orig = deformada._rotulos

    def espia(pl, pts, textos, **kw):
        rot.extend(textos)
        return orig(pl, pts, textos, **kw)
    monkeypatch.setattr(deformada, "_rotulos", espia)
    c = deformada.cb_combo.currentText()
    png = deformada.imagem_analise(tmp_path / "reac.png", c, "Modelo (seções)", tamanho=(900, 600), camera="iso",
                                   marcar={"apoios": True}, nos_apoio=True)
    apoios = sorted(j for j, r in deformada.proj.sap.restricoes.items() if any(r))
    assert apoios and all(f"Nó {j}" in rot for j in apoios)
    assert (tmp_path / "reac.png").exists() and png
    pedidos = []
    monkeypatch.setattr(deformada, "imagem_analise", lambda arq, c_, v, **kw: pedidos.append(kw) or str(arq))
    deformada.imagens_memoria(tmp_path, [c], [])
    assert any(kw.get("nos_apoio") for kw in pedidos)


def test_imagem_com_caixa_enquadra_a_regiao(deformada, tmp_path):
    """Vista ampliada da razão (20/dez): caixa = região; a câmera da tela não muda."""
    import numpy as np
    j = sorted(deformada.proj.sap.juntas)[0]
    p = np.asarray(deformada.proj.sap.juntas[j], float)
    cam = deformada._camera
    png = deformada.imagem_analise(tmp_path / "zoom.png", deformada.cb_combo.currentText(), "Modelo (seções)",
                                   tamanho=(600, 400), camera="iso",
                                   caixa=(p[0] - 100, p[0] + 100, p[1] - 100, p[1] + 100, p[2] - 100, p[2] + 100))
    assert (tmp_path / "zoom.png").exists() and png and deformada._camera == cam
