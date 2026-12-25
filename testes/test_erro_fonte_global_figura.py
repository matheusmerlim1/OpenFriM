"""Figura da razão (nucleo/figura_razao) punha rcParams["font.family"] = "Arial" no processo inteiro (25/dez): toda
figura do matplotlib feita depois — a escala de cores das memórias (pptx_analises.legenda_png), gráficos — mudava
de fonte, e o PNG da escala guardado pelo conteúdo (nucleo/legenda_cache, sessão e disco) era o de antes ou o de
depois conforme a ordem: a memória seguinte saía com imagem diferente da feita na hora (test_tempo_figuras_adiadas
"image11.png" diferindo até 168 níveis só depois de muitos testes na mesma sessão). Agora a Arial vale só dentro da
figura da razão (rc_context na montagem e no draw)."""
import matplotlib
from matplotlib import font_manager
from matplotlib.backends.backend_agg import FigureCanvasAgg

from nucleo import legenda_cache as LC
from nucleo import pptx_analises as P
from nucleo.figura_razao import figura_utilizacao, montar_figura
from testes import bateria_sap_modelos as A

LEG = {"titulo": "U2 (mm)", "mapa": "jet", "lo": 0.0, "hi": 10.0, "notas": {0.0: "0", 5.0: "5", 10.0: "10"},
       "maxmin_txt": "máx 10"}


def _escala(arq) -> bytes:
    LC._memo.clear()                                   # feita na hora, não da sessão
    return open(P.legenda_png(LEG, arq), "rb").read()


def test_figura_da_razao_nao_muda_a_fonte_das_outras(tmp_path):
    antes_rc = list(matplotlib.rcParams["font.family"])
    antes = _escala(tmp_path / "a.png")
    m = A.CASOS["trelica_l_1"]()
    razoes = {f: 0.3 + 0.1 * (k % 8) for k, f in enumerate(m.barras)}
    fig = montar_figura(m, razoes)
    FigureCanvasAgg(fig).draw()
    figura_utilizacao(m, razoes, tmp_path / "u.png", dpi=50)
    assert list(matplotlib.rcParams["font.family"]) == antes_rc
    assert _escala(tmp_path / "b.png") == antes        # a mesma escala, com ou sem a figura da razão antes
    if any(f.name == "Arial" for f in font_manager.fontManager.ttflist):
        assert {t.get_fontname() for t in fig.texts} == {"Arial"}
        marcas = {t.get_fontname() for ax in fig.axes for t in ax.get_yticklabels() if t.get_text()}
        assert marcas <= {"Arial"}                     # marcas da barra de cores nascem no draw: também Arial
