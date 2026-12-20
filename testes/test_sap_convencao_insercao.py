"""Ponto de inserção e ângulo: o .$2k vai e vem na convenção do SAP2000 (19/dez). Medido no SAP2000 26 (balanço
com força axial, U 3" × 1/8", ângulo 270°): CardinalPt 6 → centroide − nó = −10,7 mm·e3; 4 → +27,4; 8 e 2 → +8,35.
Antes, o OpenFriM lia o mesmo número do lado oposto e o cálculo do U não batia com o desenho — a treliça do galpão
saía 43 % mais flexível que no SAP2000."""
import numpy as np
import pytest

from nucleo import perfil_3d as P3
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.sap import convencao_insercao as CI
from nucleo.sap.geometria import _offset_cardinal
from nucleo.sap.leitura import ler_sap

U = {"SectionName": "U3", "Material": "A36", "Shape": "Channel", "t3": 76.2, "t2": 38.1, "tf": 3.175, "tw": 3.175,
     "Area": 463.70875, "I33": 412911.87, "I22": 64736.46, "TorsConst": 1494.1, "AS2": 241.9, "AS3": 201.6,
     "S33": 10837.6, "S22": 2362.5, "Z33": 12706.4, "Z22": 4255.5}
E2, E3 = np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0])     # barra ao longo de X com ângulo 270°


def _modelo(cp, ang=270.0, forma="U"):
    m = NB.novo_modelo()
    m.materiais["A36"] = dict(E=200000.0, nu=0.3, gama=7.849e-5, Fy=250.0, Fu=400.0)
    m.secoes["U3"] = dict(U)
    m.secoes["T"] = {"SectionName": "T", "Material": "A36", "Shape": "Pipe", "t3": 50.0, "tw": 4.0, "Area": 578.1,
                     "I33": 155800.0, "I22": 155800.0, "TorsConst": 311600.0, "AS2": 289.0, "AS3": 289.0}
    i, j = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 1000, 0, 0)
    f = NB.adicionar_barra(m, i, j, "U3" if forma == "U" else "T")
    m.barras[f].update(cardinal=cp, ang=ang)
    return m, f


def _offset_sap(cp):
    """O que o SAP2000 26 mediu (centroide − nó), U 3" × 1/8" com e2 = +Y, e3 = +Z."""
    return {6: -10.7, 4: 27.4, 8: 8.35, 2: 8.35}[cp]


def test_troca_e_involucao():
    for forma in ("Channel", "Pipe", "Angle"):
        for cp in range(1, 12):
            b = {"cardinal": cp, "ang": 30.0, "jt_off": {"sis": "Local", "i": [0, 1, 2], "j": [0, 3, 4]}}
            c = dict(b)
            CI.trocar(c, forma)
            CI.trocar(c, forma)
            assert c["cardinal"] == cp and c["ang"] == pytest.approx(30.0) and c["jt_off"]["i"] == [0, 1, 2]
    b = {"cardinal": 8, "ang": 270.0}
    CI.trocar(b, "Channel")
    assert (b["cardinal"], b["ang"]) == (2, 90.0)
    b = {"cardinal": 6, "ang": 0.0}
    CI.trocar(b, "Pipe")
    assert b["cardinal"] == 4


def test_calculo_do_u_igual_ao_desenho():
    """Centroide − nó no cálculo (conversor) = no desenho 3D / SOLIDWORKS (perfil_3d), em todos os pontos."""
    for cp in range(1, 11):
        calc = _offset_cardinal(cp, U, E2, E3)
        a3, a2 = P3.deslocamento_caixa(cp, U) + P3.centroide_secao(P3.aneis(U))
        assert calc == pytest.approx(a2 * E2 + a3 * E3, abs=0.05), cp


@pytest.mark.parametrize("cp", [6, 4, 8, 2])
def test_arquivo_do_sap2000_lido_como_o_sap2000_mede(tmp_path, cp):
    """.$2k na convenção do SAP2000 (sem tabelas do OpenFriM): o centroide cai onde o SAP2000 26 mediu."""
    m, f = _modelo(cp)
    arq = tmp_path / "sap.$2k"
    texto = escrever_s2k(m, arq, limpo=True).read_text(encoding="utf-8")
    # o arquivo limpo foi gravado já traduzido; regrava com o número do SAP2000 "puro" (como viria do SAP2000)
    import re
    texto = re.sub(r"CardinalPt=\d+", f"CardinalPt={cp}", texto)
    texto = re.sub(r"(Frame=\S+\s+Angle=)\S+", r"\g<1>270", texto)
    arq.write_text(texto, encoding="utf-8")
    m2 = ler_sap(arq)
    b = m2.barras[next(iter(m2.barras))]
    x1, e2, e3 = m2.eixos(next(iter(m2.barras)))
    off = _offset_cardinal(b["cardinal"], m2.secoes["U3"], e2, e3)
    assert off == pytest.approx(_offset_sap(cp) * E3 + (-38.1 if cp == 8 else 38.1 if cp == 2 else 0.0) * E2, abs=0.05)


def test_ida_e_volta_pelo_arquivo(tmp_path):
    for forma in ("U", "T"):
        for cp in (1, 3, 4, 6, 7, 8, 9, 10):
            m, f = _modelo(cp, 30.0, forma)
            m.barras[f]["jt_off"] = {"sis": "Local", "i": [0.0, 5.0, -7.0], "j": [0.0, 5.0, -7.0]}
            arq = escrever_s2k(m, f"{__import__('tempfile').mkdtemp()}/m.$2k")
            assert CI.MARCA in arq.read_text(encoding="utf-8")
            b = ler_sap(arq).barras[f]
            assert (b["cardinal"], round(b.get("ang", 0.0), 6)) == (cp, 30.0)
            assert b["jt_off"]["i"] == pytest.approx([0.0, 5.0, -7.0])


def test_arquivo_antigo_do_openfrim_nao_traduz():
    assert not CI.precisa_traduzir({"OPENSEES INTERFACE - SECOES": [{}], "JOINT COORDINATES": []})
    assert CI.precisa_traduzir({"JOINT COORDINATES": []})                       # veio do SAP2000
    assert CI.precisa_traduzir({CI.MARCA: [{}], "OPENSEES INTERFACE - SECOES": [{}]})


def test_u_no_sap2000_fica_com_as_abas_do_mesmo_lado(tmp_path):
    """U gravado: ângulo + 180° e topo ↔ base; para o SAP2000 o centroide fica no mesmo ponto do espaço."""
    m, f = _modelo(6, 270.0)
    bs = CI.para_sap(m.barras, m.secoes)
    assert (bs[f]["cardinal"], bs[f]["ang"]) == (6, 90.0)
    x1, e2, e3 = m.eixos(f)
    interno = _offset_cardinal(6, U, e2, e3)
    m.barras[f]["ang"] = 90.0
    x1, e2s, e3s = m.eixos(f)
    assert interno == pytest.approx(_offset_sap(6) * e3s, abs=0.05)              # o que o SAP2000 faz com (6, 90°)
