"""Fundo totalmente preto (pedido de 16/dez) e contraste das linhas do esboço: no fundo preto, escuro, no tema escuro
(fundo "do tema") ou numa cor escura escolhida, a linha definida fica branca e a subdefinida azul-clara — razão de
contraste WCAG ≥ 4,5:1 contra o fundo; auxiliares ≥ 3:1. Na tela (fora dela, offscreen), os pixels das duas linhas
aparecem e se distinguem do fundo e entre si."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from interface import fundo_vista as FV  # noqa: E402
from interface.esboco import cores as K  # noqa: E402


class _Cfg(dict):
    """QSettings de mentira (value/setValue)."""

    def value(self, k, padrao=None):
        """Valor salvo (ou o padrão)."""
        return self.get(k, padrao)

    def setValue(self, k, v):
        """Grava o valor."""
        self[k] = v


def _fundos(chave, tema="claro", cor=None):
    cfg = _Cfg({"vista/fundo": chave, **({"vista/fundo_cor": cor} if cor else {})})
    return cfg, tuple(FV.cores_fundo(cfg, tema))


CASOS = [("preto", "claro"), ("escuro", "claro"), ("branco", "claro"), ("solidworks", "claro"), ("cinza", "claro"),
         ("tema", "claro"), ("tema", "escuro"), ("tema", "caesar"), ("preto", "escuro"), ("branco", "escuro")]


def test_preto_no_menu_e_e_escuro():
    assert FV.FUNDOS["preto"] == ("Preto", "#000000", None)
    assert FV.escuro(_fundos("preto")[0], "claro") and FV.escuro(_fundos("escuro")[0], "claro")
    assert FV.escuro(_fundos("tema")[0], "escuro")                 # tema escuro com o fundo do tema
    assert not FV.escuro(_fundos("tema")[0], "claro") and not FV.escuro(_fundos("solidworks")[0], "claro")
    assert FV.escuro(_fundos("cor", cor="#202830")[0], "claro") and not FV.escuro(_fundos("cor", cor="#f0e0c0")[0], "claro")


def test_contraste_wcag_conhecido():
    assert FV.contraste("#000000", "#ffffff") == pytest.approx(21.0)
    assert FV.contraste("#0000ff", "#000000") == pytest.approx(2.44, abs=0.01)   # o azul antigo no preto: invisível


@pytest.mark.parametrize("chave,tema", CASOS)
def test_contraste_das_cores_do_esboco(chave, tema):
    cfg, fs = _fundos(chave, tema)
    pal = K.paleta_para_fundo(fs)
    meio = fs[len(fs) // 2]
    for k in K.ESSENCIAIS:
        assert FV.contraste(pal[k], meio) >= 4.5, (chave, tema, k, pal[k], meio)
        assert all(FV.contraste(pal[k], f) >= 3.0 for f in fs), (chave, tema, k)
    for k in K.AUXILIARES:
        assert FV.contraste(pal[k], meio) >= 3.0, (chave, tema, k, pal[k])
    # o significado continua: subdefinida ≠ definida ≠ conflito (cores bem diferentes entre si)
    assert len({pal["sub"], pal["def"], pal["conf"]}) == 3
    if FV.escuro(cfg, tema):
        assert FV.luminancia(pal["def"]) > 0.8                                  # definida: branca
        r, g, b = (int(pal["sub"][i:i + 2], 16) for i in (1, 3, 5))
        assert b > r + 40                                                       # subdefinida: azul


def test_cor_escura_qualquer_tambem_passa():
    for cor in ("#202830", "#336699", "#5a2020", "#808080", "#f0e0c0"):
        _, fs = _fundos("cor", cor=cor)
        pal = K.paleta_para_fundo(fs)
        # cor média escolhida à mão: 4,5:1 em TODOS os estados os deixaria iguais (tudo branco ou tudo preto); a
        # definida fica ≥ 4,5 e as demais ≥ 3:1 (WCAG 1.4.11, objetos gráficos), distinguíveis entre si
        assert FV.contraste(pal["def"], fs[0]) >= 4.5, cor
        assert all(FV.contraste(pal[k], fs[0]) >= 3.0 for k in K.ESSENCIAIS), cor
        assert min(K.distancia(pal[a], pal[b]) for a in K.DISTINTAS for b in K.DISTINTAS if a < b) >= 25, cor


def test_textos_e_barras_acompanham_o_fundo():
    cfg, _ = _fundos("preto")
    c = FV.cores_vista(cfg, "claro")                           # tema claro + fundo preto: texto claro, não preto
    assert FV.contraste(c["texto"], "#000000") >= 4.5 and FV.contraste(c["traco"], "#000000") >= 4.5
    assert FV.contraste(c["barra"], "#000000") >= 3
    c = FV.cores_vista(_fundos("branco")[0], "escuro")          # tema escuro + fundo branco: texto escuro
    assert FV.contraste(c["texto"], "#ffffff") >= 4.5
    c = FV.cores_vista(_fundos("tema")[0], "escuro")            # tema escuro: barras azul-claras sobre o degradê
    assert FV.contraste(c["barra"], FV.meio(_fundos("tema")[0], "escuro")) >= 3


# ---- na tela: pixels das linhas no fundo preto / tema escuro --------------------------------------------------
@pytest.fixture()
def j(tmp_path, monkeypatch):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setenv("OPENFRIM_CONFIG", str(tmp_path / "cfg.ini"))
    from interface.app import Janela
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path))
    w.vista.ren_win.SetSize(800, 600)
    yield w
    w.modificado = False
    w.close()


def _esboco_meio_definido(m):
    """Retângulo com a altura e a posição cotadas, sem a largura: lado esquerdo definido, direito subdefinido."""
    from nucleo import esboco as S
    from nucleo import esboco_geo as G
    from nucleo import esboco_rel as R
    ls = G.retangulo_canto(m, S.plano_base("XZ"), (500, 500), (2500, 1500))
    ids = [f"L{o['id']}" for o in ls]
    R.adicionar_cota(m, "comprimento", [ids[1]], 1500)
    R.adicionar_cota(m, "distancia_h", ["O", ids[0] + ".a"], 200)
    R.adicionar_cota(m, "distancia_v", ["O", ids[0] + ".a"], 300)
    st = R.estado(m)
    assert "def" in st["linhas"].values() and "sub" in st["linhas"].values()


def _contar(img, cor, tol=40):
    alvo = np.array([int(cor[i:i + 2], 16) for i in (1, 3, 5)])
    return int((np.abs(img[..., :3].astype(int) - alvo).max(axis=-1) <= tol).sum())


def _foto(j, nome=None):
    """Renderiza a vista fora da tela (mesmo fundo e desenho da janela) e devolve os pixels RGB."""
    import pyvista as pv
    off = pv.Plotter(off_screen=True, window_size=(800, 600))
    try:
        FV.pintar(off, j.cfg, j.tema)
        j.desenhar(pl=off)
        off.view_xz()
        off.reset_camera()
        img = np.asarray(off.screenshot(return_img=True))[..., :3]
    finally:
        off.close()
    if nome and os.environ.get("OPENFRIM_FOTO_DIR"):
        from PIL import Image
        Image.fromarray(img).save(os.path.join(os.environ["OPENFRIM_FOTO_DIR"], nome))
    return img


@pytest.mark.parametrize("fundo,tema,foto", [("preto", "claro", "preto.png"), ("tema", "escuro", "escuro.png")])
def test_linhas_aparecem_na_tela(j, fundo, tema, foto):
    j.definir_tema(tema)
    FV.definir(j, fundo)
    _esboco_meio_definido(j.proj.sap)
    pal = K.paleta(j)
    assert pal["def"] != K.PALETA_CLARA["def"]                  # paleta escura em uso
    img = _foto(j, foto)
    meio = FV.meio(j.cfg, j.tema)
    n_def, n_sub = _contar(img, pal["def"]), _contar(img, pal["sub"])
    assert n_def > 150 and n_sub > 150, (n_def, n_sub)          # as duas linhas aparecem
    for cor in (pal["def"], pal["sub"]):                        # e se distinguem do fundo (no meio da tela)
        assert FV.contraste(cor, meio) >= 4.5
    j.definir_tema("claro")


# ---- seleção (16/dez: "ao clicar a linha tem que mudar de cor") ------------------------------------------------
def _lab(cor):
    """CIE L*a*b* (D65) de "#rrggbb"."""
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
           for c in (int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5))]
    X = (0.4124 * lin[0] + 0.3576 * lin[1] + 0.1805 * lin[2]) / 0.95047
    Y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    Z = (0.0193 * lin[0] + 0.1192 * lin[1] + 0.9505 * lin[2]) / 1.08883
    f = [t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116 for t in (X, Y, Z)]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def _delta_e(a, b):
    return float(np.linalg.norm(np.subtract(_lab(a), _lab(b))))


@pytest.mark.parametrize("chave,tema", CASOS)
def test_selecao_se_distingue_dos_estados_e_do_fundo(chave, tema):
    _, fs = _fundos(chave, tema)
    pal = K.paleta_para_fundo(fs)
    meio = fs[len(fs) // 2]
    assert FV.contraste(pal["sel"], meio) >= 3.0, (chave, tema, pal["sel"])
    for k in ("sub", "def", "conf", "membro", "previa", "linha"):
        assert _delta_e(pal["sel"], pal[k]) >= 30, (chave, tema, k, pal["sel"], pal[k])
    r, g, b = (int(pal["sel"][i:i + 2], 16) for i in (1, 3, 5))
    assert r > g > b                                                        # laranja


@pytest.mark.parametrize("tema,fundo", [("claro", "tema"), ("escuro", "tema"), ("claro", "preto")])
def test_clicar_na_linha_muda_a_cor(j, monkeypatch, tema, fundo):
    j.definir_tema(tema)
    FV.definir(j, fundo)
    m = j.proj.sap
    _esboco_meio_definido(m)
    j.esb.entrar(plano="Plano XZ (Y = 0)", ferramenta="selecionar")
    pal = K.paleta(j)
    antes = _foto(j)
    assert _contar(antes, pal["sel"], 30) < 20                              # nada selecionado: sem laranja
    ln = m.esboco["linhas"][1]                                              # lado direito (subdefinido)
    monkeypatch.setattr(j.esb, "ponta_na_tela", lambda x, y, *a: None)      # clique no meio da linha, como o mouse
    monkeypatch.setattr(j.esb, "entidade_na_tela", lambda x, y, *a: f"L{ln['id']}")
    j.esb.clique(400, 300)
    assert j.esb.sel == [1]
    depois = _foto(j, f"selecao_{tema}_{fundo}.png")
    assert _contar(depois, pal["sel"], 30) > 150                            # a linha clicada ficou laranja
    assert _contar(depois, pal["sub"], 30) < _contar(antes, pal["sub"], 30)
    j.esb.clique(400, 300)                                                  # 2º clique tira a seleção
    assert j.esb.sel == []
    j.esb.sair(True)
    j.definir_tema("claro")


def test_pre_realce_sob_o_cursor(j, monkeypatch):
    _esboco_meio_definido(j.proj.sap)
    j.esb.entrar(plano="Plano XZ (Y = 0)", ferramenta="selecionar")
    ln = j.proj.sap.esboco["linhas"][0]
    monkeypatch.setattr(j.esb, "entidade_na_tela", lambda x, y, *a: f"L{ln['id']}")
    j.esb.mover(10, 10)
    assert j.esb.linha_sob == 0 and "esb_sob" in j.vista.actors
    monkeypatch.setattr(j.esb, "entidade_na_tela", lambda x, y, *a: None)
    j.esb.mover(10, 10)
    assert j.esb.linha_sob is None and "esb_sob" not in j.vista.actors
    j.esb.sair(True)
