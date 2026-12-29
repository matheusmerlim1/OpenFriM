"""Detalhamento: exportação DXF — camadas, entidades por camada, textos do carimbo e da lista, folhas lado a lado,
unidades em mm; o arquivo reabre no ezdxf."""
import pytest

ezdxf = pytest.importorskip("ezdxf")

from nucleo.detalhe import dxf, estado as E, folha, formatos as F, primitivas as PR  # noqa: E402
from testes.detalhe_modelos import portico  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")    # folha única: test_detalhe_unica


def test_dxf_camadas_entidades_e_reabre(tmp_path):
    m = portico()
    est = E.novo()
    est["carimbo"]["projeto"] = "PROJETO TESTE"
    est["notas"].append({"id": 1, "folha": 1, "pos": [60.0, 60.0], "texto": "NOTA GERAL"})
    d = folha.gerar(m, est, {})
    arq = dxf.exportar(d, tmp_path / "f.dxf")
    doc = ezdxf.readfile(arq)
    assert doc.units == ezdxf.units.MM
    assert set(PR.CAMADAS) <= {ly.dxf.name for ly in doc.layers}
    msp = doc.modelspace()
    por = {}
    for e in msp:
        por.setdefault(e.dxf.layer, []).append(e)
    for cam in PR.CAMADAS:
        assert por.get(cam), cam
    textos = [e.dxf.text for e in msp.query("TEXT")]
    assert "PROJETO TESTE" in textos and "NOTA GERAL" in textos
    assert "1 de 3" in textos and "2 de 3" in textos
    assert {"4000", "3000", "7000", "EL +3000"} <= set(textos)
    assert {str(it.numero) for it in d.lista.itens} <= {e.dxf.text for e in por["BALOES"] if e.dxftype() == "TEXT"}
    assert len([e for e in por["BALOES"] if e.dxftype() == "CIRCLE"]) == len(d.lista.itens)
    # folha 2 começa à direita da 1
    W = F.tamanho("A3")[0]
    xs = [e.dxf.insert.x for e in msp.query("TEXT") if e.dxf.text == "2 de 3"]
    assert xs and min(xs) > W
    # vistas: linhas de eixo + contorno na camada VISTAS
    assert len(msp.query('LINE[layer=="VISTAS"]')) >= 3 * len(m.barras)
