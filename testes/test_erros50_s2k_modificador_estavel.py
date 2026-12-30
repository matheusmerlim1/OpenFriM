"""Erros r50 (6): abrir e salvar de novo um .$2k mudava o arquivo toda vez — os modificadores da seção da
abraçadeira (AMod/MMod/WMod do círculo que leva ao tubo) caíam no último algarismo a cada gravação
(0,2474527303 → …302 → …301), porque a área gravada com 10 algarismos ÷ a área exata do SAP2000 não dá 1 e
multiplicava o modificador. Agora a diferença só de arredondamento não muda o modificador: salvar, abrir e salvar
dá o mesmo arquivo."""
import os

from nucleo.conversor_sap import ler_sap
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.sap.props_sap import modificadores

MODELO = os.path.join(os.path.dirname(__file__), "usuarios", "modelos", "andaime.$2k")


def test_salvar_varias_vezes_da_o_mesmo_arquivo(tmp_path):
    m = ler_sap(MODELO)
    textos = []
    for k in range(4):
        p = escrever_s2k(m, tmp_path / f"{k}.$2k")
        textos.append(p.read_text(encoding="utf-8").splitlines()[1:])
        m = ler_sap(p)
    assert textos[0] == textos[1] == textos[2] == textos[3]


def test_arredondamento_nao_muda_o_modificador():
    s = {"Area": 1832.247521, "AMod": 0.2474527303}
    sap = {"Area": 1832.2475214203}                       # π·48,3²/4 exato: o arquivo guarda 10 algarismos
    assert modificadores(s, sap)["AMod"] == 0.2474527303
    s2 = {"Area": 1900.0}                                 # diferença de verdade continua virando modificador
    assert abs(modificadores(s2, sap)["AMod"] - 1900.0 / 1832.2475214203) < 1e-12
