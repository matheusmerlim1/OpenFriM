"""Cache das figuras da memória (interface/janela/cache_figuras, 25/dez): a chave lia do estado da tela só caixas,
botões, números e deslizadores QWidget e os atributos simples da janela. Ficavam de fora:
- o Filtro do resultado (QGroupBox marcável, campos sem nome, conjunto de barras) — vale também nas figuras: a
  figura guardada sem filtro voltava com o filtro ligado (e a filtrada voltava sem ele);
- os botões marcáveis da faixa e dos menus (QAction não é QWidget).
Também conferido: a mesma figura em dois tamanhos e dois modelos diferentes na mesma pasta/saída têm chaves
diferentes, e a figura com filtro é desenhada de novo (não vem do cache) e sai igual à feita sem cache."""
import io

import numpy as np
from PIL import Image

from interface.janela import cache_figuras as CF
from nucleo import cache_disco as CD
from testes.test_memoria_mc import portico
from testes.test_simulacoes import app, j  # noqa: F401


def _img(p) -> np.ndarray:
    return np.asarray(Image.open(io.BytesIO(open(p, "rb").read())).convert("RGB"), int)


def _figura(j, arq):  # noqa: F811
    return j.imagem_analise(arq, "C1", "Esforço M3", (640, 400), camera="iso", escala_def=0.0)


def test_filtro_e_botoes_marcaveis_na_chave(j, tmp_path):  # noqa: F811
    portico(j, "AISC 360-16")
    CD.ativar(j.proj, tmp_path / "cache")
    try:
        prm = {"tamanho": (640, 400), "camera": "iso"}
        ch0 = CF.chave(j, "C1", "Esforço M3", prm)
        assert ch0 is not None and ch0 == CF.chave(j, "C1", "Esforço M3", prm)
        assert CF.chave(j, "C1", "Esforço M3", {**prm, "tamanho": (1600, 1000)}) != ch0   # dois tamanhos
        _figura(j, tmp_path / "a.png")                       # guardada sem filtro
        f = j.filtro
        f.setChecked(True)
        f.ck_lim.setChecked(True)
        f.sp_lim.setValue(f.sp_lim.maximum() / 2 or 1.0)
        assert f.parametros() is not None
        assert CF.chave(j, "C1", "Esforço M3", prm) != ch0
        usadas = getattr(j, "_cache_fig_usadas", 0)
        _figura(j, tmp_path / "b.png")
        assert getattr(j, "_cache_fig_usadas", 0) == usadas   # com filtro: desenhada de novo
        f.setChecked(False)
        assert CF.chave(j, "C1", "Esforço M3", prm) == ch0
        ac = next(a for a in vars(j).values() if type(a).__name__ == "QAction" and a.isCheckable())
        ac.blockSignals(True)
        ac.setChecked(not ac.isChecked())
        assert CF.chave(j, "C1", "Esforço M3", prm) != ch0
        ac.setChecked(not ac.isChecked())
        ac.blockSignals(False)
        assert CF.chave(j, "C1", "Esforço M3", prm) == ch0
    finally:
        CD.desativar(j.proj)
    f.setChecked(True)
    _figura(j, tmp_path / "c.png")                           # sem cache, com filtro
    assert np.abs(_img(tmp_path / "b.png") - _img(tmp_path / "c.png")).max() <= 2
    f.setChecked(False)


def test_dois_modelos_na_mesma_pasta(j, tmp_path):  # noqa: F811
    portico(j, "AISC 360-16")
    CD.ativar(j.proj, tmp_path / "cache")
    try:
        prm = {"tamanho": (640, 400), "camera": "iso"}
        _figura(j, tmp_path / "x.png")
        ch1 = CF.chave(j, "C1", "Esforço M3", prm)
        um = _img(tmp_path / "x.png")
        m = j.proj.sap
        for p in m.padroes.values():                         # outro modelo: cargas nodais triplicadas
            p.nos = [(n, 3 * np.asarray(v, float)) for n, v in p.nos]
        assert any(p.nos for p in m.padroes.values())
        j.proj.rodadas.clear()
        from testes.test_simulacoes import analisar
        analisar(j, ["C1"])
        ch2 = CF.chave(j, "C1", "Esforço M3", prm)
        assert ch2 is not None and ch2 != ch1
        usadas = getattr(j, "_cache_fig_usadas", 0)
        _figura(j, tmp_path / "x.png")                       # mesmo arquivo de saída, mesma pasta do cache
        assert getattr(j, "_cache_fig_usadas", 0) == usadas
    finally:
        CD.desativar(j.proj)
    _figura(j, tmp_path / "y.png")
    assert np.abs(_img(tmp_path / "x.png") - _img(tmp_path / "y.png")).max() <= 2
    assert um.shape == _img(tmp_path / "y.png").shape
