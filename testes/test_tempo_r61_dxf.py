"""Tempo r61 (1): DXF do detalhamento com os lotes de linhas das vistas escritos como texto (nucleo/detalhe/dxf._Lotes)
— o arquivo tem de ser igual byte a byte ao de criar cada LINE pelo ezdxf (documento(des) sem lotes), com e sem as
cores por família (lote "lc" com true_color) e com notas/carimbo; formato inesperado volta ao caminho do ezdxf."""
import pytest

ezdxf = pytest.importorskip("ezdxf")

from nucleo.detalhe import dxf, estado as E, folha  # noqa: E402
from testes.detalhe_modelos import portico  # noqa: E402


@pytest.fixture
def fixo():
    antes = ezdxf.options.write_fixed_meta_data_for_testing
    ezdxf.options.write_fixed_meta_data_for_testing = True          # datas e GUIDs fixos: compara os bytes
    yield
    ezdxf.options.write_fixed_meta_data_for_testing = antes


@pytest.mark.parametrize("cores", [False, True])
def test_dxf_igual_byte_a_byte_ao_do_ezdxf(tmp_path, fixo, cores):
    m = portico(vaos_x=(4000.0, 3000.0, 3500.0))
    est = E.novo()
    est["opcoes"]["cores"] = cores
    est["carimbo"]["projeto"] = "PROJETO ÇÃO"
    est["notas"].append({"id": 1, "folha": 1, "pos": [60.0, 60.0], "texto": "NOTA Ø 12"})
    d = folha.gerar(m, est, {})
    novo = dxf.exportar(d, tmp_path / "novo.dxf")
    dxf.documento(d).saveas(tmp_path / "antigo.dxf")
    a, b = novo.read_bytes(), (tmp_path / "antigo.dxf").read_bytes()
    assert a == b
    lotes = dxf._Lotes()
    dxf.documento(d, lotes)
    assert lotes and sum(len(r) for _, _, r in lotes) > 0                  # o caminho rápido foi usado


def test_formato_inesperado_volta_ao_ezdxf(tmp_path, fixo, monkeypatch):
    m = portico()
    d = folha.gerar(m, E.novo(), {})
    monkeypatch.setattr(dxf._Lotes, "inserir", lambda self, s: None)
    novo = dxf.exportar(d, tmp_path / "novo.dxf")
    dxf.documento(d).saveas(tmp_path / "antigo.dxf")
    assert novo.read_bytes() == (tmp_path / "antigo.dxf").read_bytes()
    assert len(ezdxf.readfile(novo).modelspace().query("LINE")) > 0
