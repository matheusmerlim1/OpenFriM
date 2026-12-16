"""Propriedades e lista de corte lidas dos XML de docProps (nucleo.sldprt.propriedades), sem o SOLIDWORKS."""
from pathlib import Path

import pytest

from nucleo.sldprt import propriedades as PR
from nucleo.sldprt import sintetico as S

REAL = Path(r"C:\SolidworksDB\Weldment Profiles\Fiber\F0257-01.SLDPRT")


def test_lista_corte_com_acento_em_cp1252():
    xml = S.xml_lista_corte([{"nome": "Item da lista de corte1", "comprimento": 2690,
                              "descricao": 'PERFIL T LAM. 4" x 3/16"', "quantidade": 3, "material": "ASTM A36"}],
                            "cp1252")
    itens = PR.lista_corte({"docProps/Config-0-Cutlist-Properties.xml": xml})
    assert len(itens) == 1
    it = itens[0]
    assert it["comprimento"] == 2690 and it["quantidade"] == 3 and it["material"] == "ASTM A36"
    assert it["descricao"] == 'PERFIL T LAM. 4" x 3/16"' and it["config"] == 0
    assert it["config_nome"] == "Default<As Machined>" and not it["excluido"]
    assert "Denominação" in it["propriedades"]


def test_propriedades_do_arquivo_e_da_configuracao():
    xml = (b'<?xml version="1.0"?><Properties xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/'
           b'docPropsVTypes"><propertySection><property name="" pid="1"><vt:i2>65001</vt:i2></property>'
           b'<property name="Material" pid="8"><vt:lpstr>ASTM A36</vt:lpstr><FPVals><vt:lpstr>x</vt:lpstr>'
           b'</FPVals></property></propertySection></Properties>')
    secs = {"docProps/custom.xml": xml, "docProps/Config-2-Properties.xml": xml}
    assert PR.propriedades_arquivo(secs) == {"Material": "ASTM A36"}
    assert PR.propriedades_configuracoes(secs) == {2: {"Material": "ASTM A36"}}
    assert PR.propriedades_arquivo({}) == {}


@pytest.mark.parametrize("txt,val", [("2690", 2690.0), ("2.690,5 mm", 2690.5), ("57.665 kg", 57.665),
                                     ("1,234.5", 1234.5), ("-", None), (None, None), ("0°", 0.0)])
def test_numero(txt, val):
    assert PR.numero(txt) == val


def test_textos_utf16():
    s = "Membro estrutural1"
    dados = b"lixo" + b"\xff\xfe\xff" + bytes([len(s)]) + s.encode("utf-16-le") + b"\xff\xfe\xff\x01a\x00"
    assert PR.textos_utf16(dados) == [s]


def test_documento():
    app = b'<Properties><Application>SOLIDWORKS</Application><AppVersion>23.0000</AppVersion></Properties>'
    assert PR.documento({"docProps/app.xml": app}) == {"Application": "SOLIDWORKS", "AppVersion": "23.0000"}


def test_arquivo_real():
    if not REAL.exists():
        pytest.skip("arquivo do SOLIDWORKS de exemplo ausente nesta máquina")
    from nucleo.sldprt import container as C
    s = C.ler_secoes(REAL)
    assert PR.propriedades_arquivo(s)["Material"] == "ASTM A36"
    itens = PR.lista_corte(s)
    assert len(itens) == 4 and sum(i["quantidade"] for i in itens) == 38
    assert sorted(i["comprimento"] for i in itens) == [760, 1000, 1000, 1500]
