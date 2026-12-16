"""Montagem (nucleo.sldprt.montagem): peças referenciadas e transformação de cada componente lidas do XML
COMPINSTANCETREE, sem o SOLIDWORKS."""
import numpy as np
import pytest

from nucleo.sldprt import container as C
from nucleo.sldprt import montagem as MO

XML = (b'<?xml version="1.0" encoding="UTF-8"?><swSolidWorks xmlns="http://www.solidworks.com/sw2003/schema">'
       b'<swHeader><swFile id="3" swDocType="ASSEMBLY" swPath="conj.sldasm"/>'
       b'<swFile id="6" swDocType="PART" swPath="C:\\nao\\existe\\viga.SLDPRT"/></swHeader><swModelList>'
       b'<swModel id="5" swConfigurationName="Default" swFileRef="6" swBoundingBox="0 -0.05 -0.05 1 0.05 0.05"/>'
       b'<swModel id="2" swFileRef="3" swBoundingBox="-1 -1 0 1 1 3">'
       b'<swReference id="4" swName="viga" swReferenceNumber="1" swComponentName="viga-1" swSuppressed="NO" '
       b'swHidden="NO" swConfigurationName="Default" swModelRef="5" '
       b'swTransform="0 0 1 0 0 1 0 0 -1 0 0 0 0.5 0 2 1"/>'
       b'<swReference id="7" swName="viga" swReferenceNumber="2" swComponentName="viga-2" swSuppressed="YES" '
       b'swModelRef="5" swTransform="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/></swModel></swModelList></swSolidWorks>')


def test_arvore_e_transformacao():
    arv = MO.arvore(XML)
    comps = arv["componentes"]
    assert [c["nome"] for c in comps] == ["viga-1", "viga-2"]
    c1, c2 = comps
    assert c1["arquivo"] == "C:\\nao\\existe\\viga.SLDPRT" and c1["tipo"] == "PART" and c1["pai"] == "conj.sldasm"
    assert c1["translacao"] == pytest.approx([500, 0, 2000]) and c1["caixa_mm"][3] == pytest.approx(1000)
    assert c2["suprimido"] and not c1["suprimido"]
    # x local (eixo da viga) → z da montagem; ponta x = 1000 mm cai em z = 3000 mm
    p = MO.transformar([[0, 0, 0], [1000, 0, 0], [0, 0, 50]], c1)
    assert p == pytest.approx(np.array([[500, 0, 2000], [500, 0, 3000], [450, 0, 2000]]))


def test_matriz_invalida_vira_identidade():
    R, t = MO.matriz([1, 2, 3])
    assert np.allclose(R, np.eye(3)) and np.allclose(t, 0)


def test_ler_sldasm(tmp_path):
    p = tmp_path / "conj.SLDASM"
    p.write_bytes(C.montar({"swXmlContents/COMPINSTANCETREE": XML}))
    r = MO.ler_sldasm(p)
    assert len(r["componentes"]) == 2 and len(r["referencias"]) == 2
    assert r["avisos"] == ["referência não encontrada nesta máquina: C:\\nao\\existe\\viga.SLDPRT"]


def test_sem_arvore(tmp_path):
    p = tmp_path / "x.SLDASM"
    p.write_bytes(C.montar({"Header2": b"x"}))
    assert MO.ler_sldasm(p)["avisos"]
