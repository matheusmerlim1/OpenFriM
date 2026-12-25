"""Modificadores de propriedade da BARRA (FRAME PROPERTY MODIFIERS) com os nomes da tabela de seção (25/dez): o
.$2k gravado levava A2Mod/A3Mod/I2Mod/I3Mod/MMod/WMod, mas a tabela da barra no SAP2000 usa AS2Mod, AS3Mod, I22Mod,
I33Mod, MassMod e WeightMod — o SAP2000 só lia AMod e JMod (I33 da viga × 0,5 ignorado: pórtico com 34 % de
diferença no momento e 15 % na razão), e um .$2k do SAP2000 lido aqui perdia os outros seis. Agora grava com os
nomes do SAP2000 e lê os dois (o antigo, de arquivos já gravados pelo programa)."""
import json
from pathlib import Path

from testes import bateria_sap_erros7 as B
from testes import bateria_sap_util as BU

SAP = json.loads((Path(__file__).with_name("bateria_sap_erros7.json")).read_text(encoding="utf-8"))


def test_grava_com_os_nomes_do_sap2000(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    txt = Path(escrever_s2k(B.modificadores_offset(), tmp_path / "m.$2k")).read_text(encoding="utf-8")
    bloco = txt.split('TABLE:  "FRAME PROPERTY MODIFIERS"')[1].split("TABLE:")[0]
    assert "I33Mod=0.5" in bloco and "AS2Mod=1" in bloco and "WeightMod=1" in bloco
    assert "I3Mod" not in bloco and "A2Mod" not in bloco


def test_le_os_dois_nomes(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    p = Path(escrever_s2k(B.modificadores_offset(), tmp_path / "m.$2k"))
    m = ler_sap(p)
    assert m.barras[3]["mod"] == {"I3Mod": 0.5} and m.barras[2]["mod"] == {"AMod": 2.0}
    velho = p.read_text(encoding="utf-8")
    for a, b in (("AS2Mod", "A2Mod"), ("AS3Mod", "A3Mod"), ("I22Mod", "I2Mod"), ("I33Mod", "I3Mod"),
                 ("MassMod", "MMod"), ("WeightMod", "WMod")):
        velho = velho.replace(a + "=", b + "=")
    (tmp_path / "v.$2k").write_text(velho, encoding="utf-8")        # arquivo gravado antes da correção
    assert ler_sap(tmp_path / "v.$2k").barras[3]["mod"] == {"I3Mod": 0.5}
    txt = p.read_text(encoding="utf-8").replace("I33Mod=0.5", "I33Mod=0.5   I22Mod=1")
    (tmp_path / "s.$2k").write_text(txt.replace("Frame=3   AMod=1", "Frame=3   AMod=1.5"), encoding="utf-8")
    assert ler_sap(tmp_path / "s.$2k").barras[3]["mod"] == {"AMod": 1.5, "I3Mod": 0.5}


def test_portico_com_modificadores_igual_ao_sap2000(tmp_path):
    of = BU.resultados_of(B.modificadores_offset(), tmp_path, True)
    chave, dif, onde = BU.pior(of, SAP["modificadores_offset"])
    assert dif < 0.005, f"{chave} {dif:.3%} em {onde}"
