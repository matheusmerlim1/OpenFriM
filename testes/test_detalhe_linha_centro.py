"""Linha de centro é traço-ponto (pedido do usuário 29/dez; NBR 8403 / ISO 128-2, como o SOLIDWORKS): os eixos das
barras e os eixos da malha saem como a primitiva "le" — fina, traço-ponto na tela e no PDF, camada EIXOS e tipo
CENTER no DXF —, diferente das arestas (contínua média); a seta da solda não corre por cima de um eixo."""
import numpy as np
import pytest

from nucleo.detalhe import detalhe_lugar as DL, eixos as EX, estado as E, folha, primitivas as PR
from testes.detalhe_modelos_tipicos import galpao


def _vista_prims(d):
    for k in range(len(d.folhas)):
        for g in PR.grupos(d, k):
            if g.tipo == "vista":
                return g.prims
    raise AssertionError("sem vista")


def test_eixos_tracejados_finos_e_arestas_continuas():
    d = folha.gerar(galpao(), E.novo(), {})
    pr = _vista_prims(d)
    le = [p for p in pr if p[0] == "le"]
    assert le and all(p[2] == PR.FINA for p in le)
    assert any(p[0] == "ls" and p[2] == PR.MEDIA for p in pr)              # contorno: contínua
    assert EX.tracejado(0, 0, 10, 0)[0] == "le"                            # eixo da malha também


def test_dxf_eixos_na_camada_eixos_com_center(tmp_path):
    ezdxf = pytest.importorskip("ezdxf")
    from nucleo.detalhe import dxf
    d = folha.gerar(galpao(), E.novo(), {})
    arq = dxf.exportar(d, tmp_path / "e.dxf")
    doc = ezdxf.readfile(arq)
    assert doc.layers.get("EIXOS").dxf.linetype == "CENTER"
    eixos = [e for e in doc.modelspace().query("LINE") if e.dxf.layer == "EIXOS"]
    assert len(eixos) > 10 and all(e.dxf.linetype == "CENTER" for e in eixos)


def test_pintura_traco_ponto():
    pytest.importorskip("PySide6.QtGui")
    from PySide6.QtGui import QImage, QPainter
    from interface.detalhe import pintura as PT
    img = QImage(200, 20, QImage.Format_ARGB32)
    img.fill(0xFFFFFFFF)
    pt = QPainter(img)
    pr = [("le", np.array([[[0.0, -10.0], [200.0, -10.0]]]), 2.0)]
    PT.pintar(pt, pr, PT.caminhos(pr), PT.QColor("black"))
    pt.end()
    linha = [img.pixelColor(x, 10).red() < 128 for x in range(200)]
    assert any(linha) and not all(linha)                                    # tem vãos: não é contínua


def test_seta_da_solda_nao_corre_sobre_o_eixo():
    S = np.array([[[-20.0, 0.0], [20.0, 0.0]]])
    assert DL.corre_sobre((0.0, 0.0), (10.0, 0.0), S) == 1
    assert DL.corre_sobre((0.0, 0.0), (7.0, 7.0), S) == 0


def test_chamadas_dos_detalhes_nao_correm_sobre_eixo():
    """Nos detalhes do galpão sintético, nenhuma linha de chamada (solda, rótulo) corre por cima de eixo/aresta."""
    from testes.detalhe_completo import detalhar
    d, _e = detalhar(galpao())
    n = 0
    for fo in d.folhas:
        for v in fo.vistas:
            if not getattr(v, "circulo", None):
                continue
            S = DL.segs_geo(v)
            for c in v.cotas:
                if c["tipo"] == "dsolda" and c.get("pos"):
                    assert DL.corre_sobre(c["ponta"], c["pos"], S) == 0, (v.id, c["id"])
                    n += 1
    assert n
