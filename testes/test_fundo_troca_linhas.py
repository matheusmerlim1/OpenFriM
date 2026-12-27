"""Troca do fundo da vista com o programa aberto (pedido de 16/dez, depois do erro da 0.4.6 em que a linha definida,
preta, sumia no tema escuro): para cada tema e cada fundo — inclusive cores escolhidas à mão — as linhas do esboço
definidas, subdefinidas, selecionada e a barra com perfil continuam visíveis na VISTA DA JANELA, dentro do esboço
e depois de sair dele. Mede nos pixels da tela (não só na tabela de cores)."""
import numpy as np
import pytest

from interface import fundo_vista as FV
from interface.esboco import cores as K
from testes.test_fundo_preto_contraste import j  # noqa: F401

TEMAS = ("claro", "escuro", "caesar")
FUNDOS = [("tema", None), ("branco", None), ("solidworks", None), ("cinza", None), ("escuro", None),
          ("preto", None), ("cor", "#808080"), ("cor", "#0b2545"), ("cor", "#ffff66"), ("cor", "#1565c0")]
GRADE = ["#%02x%02x%02x" % tuple(int(255 * c) for c in __import__("colorsys").hls_to_rgb(h / 6, lum, sat))
         for h in range(6) for lum in (0.2, 0.45, 0.7) for sat in (0.0, 1.0) if not (sat == 0.0 and h)]   # 21 cores
MIN = 2.0          # contraste (WCAG) entre o pixel mais forte da linha e o fundo ao lado — linha antisserrilhada


def _rgb(px):
    return "#%02x%02x%02x" % tuple(int(v) for v in px[:3])


def _tela(pl, p):
    ren = pl.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    x, y = ren.GetDisplayPoint()[:2]
    return int(round(x)), int(round(y))


def _foto(j, nome):
    """Renderiza a vista num plotter fora da tela com o MESMO fundo e o MESMO desenho da janela (a janela fora da tela
    dos testes não guarda pixels). Devolve (pixels, plotter — o mesmo do teste todo, fechado no fim dele)."""
    import os

    off = _plotter()
    FV.pintar(off, j.cfg, j.tema)
    j.desenhar(pl=off)
    off.view_xz()
    off.reset_camera(bounds=(-300, 3300, -10, 10, -1100, 1800))
    off.render()
    img = np.asarray(off.screenshot(return_img=True))[..., :3]
    if os.environ.get("OPENFRIM_FOTO_DIR"):
        from PIL import Image
        Image.fromarray(img).save(os.path.join(os.environ["OPENFRIM_FOTO_DIR"], nome))
    return img, off


_PL: dict = {}                     # plotter fora da tela do teste em curso (tempo r44: 1 por teste, não 1 por foto)


def _plotter():
    """O plotter das fotos, como recém-criado: o 1º é criado, os seguintes voltam ao estado de novo pelo mesmo
    plotter_lote.zerar das figuras do relatório (criar um a cada foto: ~50 ms × 62 fotos por teste)."""
    import pyvista as pv
    from vtkmodules.vtkRenderingCore import vtkCamera

    from interface.janela import plotter_lote as PL
    if "pl" not in _PL:
        off = pv.Plotter(off_screen=True, window_size=(900, 650))
        cam = vtkCamera()
        cam.DeepCopy(off.renderer.GetActiveCamera())
        _PL.update(pl=off, cam=cam, cs=off.renderer.camera_set, camadas=off.ren_win.GetNumberOfLayers())
        return off
    PL.zerar(_PL["pl"], _PL["cam"], _PL["cs"], _PL["camadas"])
    return _PL["pl"]


@pytest.fixture(autouse=True)
def _fechar_plotter():
    yield
    if "pl" in _PL:
        _PL.pop("pl").close()
    _PL.clear()


def _so_foto(desenhar):
    """j.desenhar que só desenha no plotter da foto (pl=…): a vista da janela fora da tela não guarda pixels e a
    foto desenha o mesmo estado (tempo r45: 3 de cada 4 desenhos eram da vista — ~3,5 s por teste)."""
    def f(*a, **k):
        return desenhar(*a, **k) if k.get("pl") is not None else None
    return f


def _contraste_em(img, pl, p, normal):
    """Pixel da linha (o mais diferente do fundo numa janela 7×7 em volta de p) contra o fundo a 28 px na normal."""
    h = img.shape[0]
    x, y = _tela(pl, p)
    fx, fy = x + 28 * normal[0], y + 28 * normal[1]
    fundo = img[h - 1 - fy, fx, :3].astype(int)
    win = img[h - 1 - y - 3:h - 1 - y + 4, x - 3:x + 4, :3].astype(int)
    d = np.abs(win - fundo).sum(axis=-1)
    i = np.unravel_index(int(d.argmax()), d.shape)
    return FV.contraste(_rgb(win[i]), _rgb(fundo)), _rgb(win[i]), _rgb(fundo)


def _modelo(j):
    from nucleo import esboco as S
    from nucleo import esboco_geo as G
    from nucleo import esboco_rel as R
    from nucleo import modelador as MD
    from nucleo.edicao.secoes import secao_para
    m = j.proj.sap
    ls = G.retangulo_canto(m, S.plano_base("XZ"), (500, 500), (2500, 1500))
    ids = [f"L{o['id']}" for o in ls]
    R.adicionar_cota(m, "comprimento", [ids[1]], 1500)
    R.adicionar_cota(m, "distancia_h", ["O", ids[0] + ".a"], 200)
    R.adicionar_cota(m, "distancia_v", ["O", ids[0] + ".a"], 300)
    sec = secao_para(m, "W200X26.6", "A36")
    n1, n2 = MD.adicionar_no(m, 0, 0, -800), MD.adicionar_no(m, 3000, 0, -800)
    MD.adicionar_barra(m, n1, n2, sec)
    j.editor.recarregar()
    j._modelo_mudou()
    st = R.estado(m)
    e = S.esboco_do_modelo(m)
    return {k: st["linhas"].get(k, "sub") for k in range(len(e["linhas"])) if not e["linhas"][k].get("perfil")}, e


def _medir(j, e, estados, sel=None, nome="x.png"):
    img, pl = _foto(j, nome)
    out = []
    for k, ln in enumerate(e["linhas"]):
        a, b = np.asarray(ln["a"], float), np.asarray(ln["b"], float)
        p = a + 0.3 * (b - a)
        horiz = abs(b[2] - a[2]) < 1
        sinal = -1 if (horiz and p[2] < 1000) or (not horiz and p[0] < 1500) else 1   # fundo pelo lado de fora
        normal = (0, sinal) if horiz else (sinal, 0)
        c, cl, cf = _contraste_em(img, pl, p, normal)
        tipo = "selecionada" if k == sel else ("linha da barra" if ln.get("perfil") else estados.get(k, "sub"))
        out.append((tipo, c, cl, cf))
    c, cl, cf = _contraste_em(img, pl, (1500, 0, -800), (0, -1))                # barra com perfil
    out.append(("barra", c, cl, cf))
    return out


def test_paleta_em_216_fundos_contraste_e_estados_distintos():
    """Todas as cores de fundo possíveis (12 matizes × 6 luminosidades × 3 saturações): cada estado da linha com
    ≥ 3:1 contra o fundo e definida/subdefinida/conflito/selecionada distinguíveis entre si (ΔE ≥ 25)."""
    import colorsys
    import itertools

    from interface.esboco import cores as K
    ruins = []
    for h in range(12):
        for lum in (0.1, 0.25, 0.4, 0.55, 0.7, 0.9):
            for sat in (0.0, 0.6, 1.0):
                f = "#%02x%02x%02x" % tuple(int(255 * c) for c in colorsys.hls_to_rgb(h / 12, lum, sat))
                p = K.paleta_para_fundo((f,))
                for k in K.DISTINTAS:
                    if FV.contraste(p[k], f) < 3.0:
                        ruins.append(f"{f}: {k} {p[k]} contraste {FV.contraste(p[k], f):.2f}")
                for a, b in itertools.combinations(K.DISTINTAS, 2):
                    if K.distancia(p[a], p[b]) < 25:
                        ruins.append(f"{f}: {a} {p[a]} × {b} {p[b]} ΔE {K.distancia(p[a], p[b]):.0f}")
    assert not ruins, "\n".join(ruins[:30])


@pytest.mark.parametrize("perfis", [False, True], ids=["linhas", "perfis3d"])
@pytest.mark.parametrize("tema", TEMAS)
def test_linhas_visiveis_em_todo_fundo_ao_trocar(j, tema, perfis):
    estados, e = _modelo(j)
    assert {"def", "sub"} <= set(estados.values())
    j.definir_tema(tema)
    j.ck_perfis.setChecked(perfis)
    falhas = []
    for estado_esb in ("editando", "fora"):
        if estado_esb == "editando":
            j._arvore_editar(("plano", "Plano XZ (Y = 0)"))
        for chave, cor in FUNDOS + [("cor", c) for c in GRADE]:                                         # troca com o programa aberto
            vista = j.desenhar
            if (chave, cor) != FUNDOS[0]:          # tempo r45: só a 1ª troca de cada passada desenha a vista da
                j.desenhar = _so_foto(vista)       # janela (sem pixels fora da tela); a foto desenha o mesmo
            FV.definir(j, chave, cor)
            sel = None
            if estado_esb == "editando":
                sel = next(k for k, s in estados.items() if s == "sub")
                j.esb.selecionar([sel])
            chamadas = []
            orig = j.desenhar
            j.desenhar = lambda *a, **k: (chamadas.append(1), orig(*a, **k))[1]
            FV.definir(j, chave, cor)                                     # trocar de novo: a vista redesenha
            j.desenhar = orig
            if not chamadas:
                falhas.append(f"{tema}/{chave}: trocar o fundo não redesenhou a vista")
            medidas = _medir(j, e, estados, sel, f"{tema}_{chave}{(cor or '')[1:]}_{estado_esb}_{int(perfis)}.png")
            for tipo, c, cl, cf in medidas:
                if c < MIN:
                    falhas.append(f"{tema}/{chave}{cor or ''}/{estado_esb}: {tipo} {cl} sobre {cf} = {c:.2f}")
            por_tipo = {t: cl for t, _, cl, _ in medidas}                  # na tela: estados diferentes entre si
            for a, b in (("def", "sub"), ("selecionada", "def"), ("selecionada", "sub")):
                if a in por_tipo and b in por_tipo and K.distancia(por_tipo[a], por_tipo[b]) < 15:
                    falhas.append(f"{tema}/{chave}{cor or ''}/{estado_esb}: {a} {por_tipo[a]} igual a {b} "
                                  f"{por_tipo[b]}")
            if estado_esb == "editando":
                j.esb.selecionar([])
            j.desenhar = vista
        if estado_esb == "editando":
            j.esb.sair(True)
    assert not falhas, "\n".join(falhas)
