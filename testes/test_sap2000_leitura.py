"""Arquivos do SAP2000 (continuação de test_sap2000 — dividido na rodada 55 de organização, 377 linhas): a janela abre
o .$2k e exporta, carga de aceleração, tabelas lidas do .sdb, peso próprio de área e combinações aninhadas. Os testes
são os mesmos, movidos sem mudança; o modelo de texto e os auxiliares vêm de test_sap2000."""
import os

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.conversor_sap import expandir, ler_sap, montar_mastan
from testes.test_sap2000 import SAP_KN_M, _total_vertical


def test_janela_abre_do_sap2000_e_exporta(tmp_path):
    """Interface: abrir o .$2k do SAP2000 mostra cargas pontuais e locais na árvore, só oferece combinações lineares
    e Arquivo › Exportar para o SAP2000 grava o texto com os nomes originais."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from interface.app import Janela
    QApplication.instance() or QApplication([])
    arq = tmp_path / "do_sap.$2k"
    arq.write_text(SAP_KN_M, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    j.abrir(str(arq))
    assert j.proj and len(j.proj.sap.barras) == 5
    textos = [it.text(0) for it in j.arvore._todos()]
    # cargas-grupos (23/dez): as pontuais aparecem no grupo "Concentrada" do padrão (antes: nó "Pontuais nas barras")
    assert any("1 pontual(is)" in t for t in textos) and any("— Concentrada 10 kN" in t for t in textos)
    assert any(t.startswith("Barra B1: 10 kN a 2000 mm do nó I") for t in textos)
    assert any("Barra B3" in t for t in textos)                       # nome original do SAP2000
    combos = [j.cb_combo.itemText(k) for k in range(j.cb_combo.count())]
    assert "C1" in combos and "C2" in combos and "ENV" not in combos
    saida = j.exportar_sap(str(tmp_path / "volta.$2k"))
    assert saida and "Frame=B3" in saida.read_text(encoding="utf-8")
    assert j.proj.sap.arquivo == str(arq)                              # exportar não troca o arquivo do projeto


ACEL_TXT = '''TABLE:  "PROGRAM CONTROL"
   ProgramName=SAP2000   Version=26.3.0   CurrUnits="N, mm, C"
TABLE:  "JOINT COORDINATES"
   Joint=1   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=0   Z=0
   Joint=2   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=0   Z=3000
TABLE:  "JOINT RESTRAINT ASSIGNMENTS"
   Joint=1   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes
TABLE:  "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"
   Material=ST   UnitWeight=7,85E-05   UnitMass=8,0048E-09   E1=200000   G12=76923   U12=0,3   A1=1,17E-05
TABLE:  "MATERIAL PROPERTIES 03A - STEEL DATA"
   Material=ST   Fy=250   Fu=400   EffFy=275   EffFu=440
TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"
   SectionName=R   Material=ST   Shape=Rectangular   t3=100   t2=100   Area=10000   TorsConst=1,4E+07   I33=8,33E+06   I22=8,33E+06   AS2=8333   AS3=8333
TABLE:  "CONNECTIVITY - FRAME"
   Frame=1   JointI=1   JointJ=2   IsCurved=No
TABLE:  "FRAME SECTION ASSIGNMENTS"
   Frame=1   AnalSect=R   MatProp=Default
TABLE:  "LOAD PATTERN DEFINITIONS"
   LoadPat=DEAD   DesignType=Dead   SelfWtMult=0
TABLE:  "LOAD CASE DEFINITIONS"
   Case=DEAD   Type=LinStatic   InitialCond=Zero   RunCase=Yes
   Case=ax   Type=LinStatic   InitialCond=Zero   RunCase=Yes
TABLE:  "CASE - STATIC 1 - LOAD ASSIGNMENTS"
   Case=DEAD   LoadType="Load pattern"   LoadName=DEAD   LoadSF=1
   Case=ax   LoadType=Accel   LoadName="Accel UX"   TransAccSF=9806,65
TABLE:  "JOINT LOADS - FORCE"
   Joint=2   LoadPat=DEAD   CoordSys=GLOBAL   F1=0   F2=0   F3=-10000   M1=0   M2=0   M3=0
TABLE:  "MASS SOURCE"
   MassSource=MS   Elements=%s   Masses=No   Loads=Yes   IsDefault=Yes   LoadPat=DEAD   Multiplier=1
TABLE:  "COMBINATION DEFINITIONS"
   ComboName=C1   ComboType="Linear Add"   CaseType="Linear Static"   CaseName=DEAD   ScaleFactor=1
   ComboName=C1   CaseType="Linear Static"   CaseName=ax   ScaleFactor=0,5
END TABLE DATA
'''


@pytest.mark.parametrize("elementos, esperado", [("No", 10000.0), ("Yes", 12355.01)])
def test_carga_de_aceleracao_como_no_sap2000(tmp_path, elementos, esperado):
    """Casos 'Accel UX' (movimento de navio): 792 das 793 combinações do modelo real usavam. Ensaio no SAP2000 26
    (08/dez), pilar com 10 kN de DEAD no topo e massa = cargas de DEAD: Accel UX 1 g → reação F1 = +10 000 N
    (Elements=No) e +12 355,01 N (Elements=Yes, massa específica × A × L)."""
    arq = tmp_path / "acel.$2k"
    arq.write_text(ACEL_TXT % elementos, encoding="utf-8")
    m = ler_sap(arq)
    assert "C1" in __import__("nucleo.conversor_sap", fromlist=["x"]).combos_analisaveis(m)
    from nucleo.saida_sap import tabela_reacoes
    from nucleo.solver import resolver_1a_ordem
    mod, mapa = montar_mastan(m, "ax")
    r = tabela_reacoes(m, mapa, resolver_1a_ordem(mod), "ax")[0]
    assert r["F1"] * 1e3 == pytest.approx(esperado, rel=1e-4)
    # gravação: o caso continua sendo aceleração (e a massa, a mesma)
    saida = tmp_path / "volta.$2k"
    M.escrever_s2k(m, saida)
    txt = saida.read_text(encoding="utf-8")
    assert 'LoadType=Accel   LoadName="Accel UX"' in txt and 'TABLE:  "MASS SOURCE"' in txt
    m2 = ler_sap(saida)
    assert m2.massa == m.massa and m2.casos["ax"] == m.casos["ax"]


def test_leitura_sdb_pede_todas_as_tabelas_que_o_conversor_usa():
    """Regressão: o .sdb (via API) vinha sem MASS SOURCE e FRAME AUTO MESH → cargas de aceleração e nós no meio
    da barra divergiam do SAP2000 (modelo real)."""
    import re
    from nucleo import conversor_sap, sap_api
    usadas = set(re.findall(r'"([A-Z][A-Z0-9 ()/-]* - [A-Z0-9 ()/-]*[A-Z0-9)]|MASS SOURCE|PROGRAM CONTROL|JOINT COORDINATES)"',
                            open(conversor_sap.__file__, encoding="utf-8").read()))
    usadas = {t for t in usadas if not t.startswith("OPENSEES INTERFACE")}
    assert usadas - set(sap_api.TABELAS) == set()


def test_peso_proprio_de_area_com_secao_e_aviso_de_carga_automatica(tmp_path):
    """Regressão (modelo real .sdb): o DEAD do SAP2000 inclui o peso das chapas (área Shell/Membrane com espessura)
    × SelfWtMult — o programa dava 42,19 kN contra 51,16 kN. Vento automático (API 4F) não é gerado → aviso."""
    txt = SAP_KN_M.replace('TABLE:  "LOAD PATTERN DEFINITIONS"', '''TABLE:  "AREA SECTION PROPERTIES"
   Section=CH10   Material=A36   AreaType=Shell   Type=Membrane   Thickness=0,01   WMod=1

TABLE:  "AREA SECTION ASSIGNMENTS"
   Area=A1   Section=CH10   MatProp=Default

TABLE:  "LOAD PATTERN DEFINITIONS"
   LoadPat=W0   DesignType=Wind   SelfWtMult=0   AutoLoad="API4F 2013"''').replace("SelfWtMult=1", "SelfWtMult=1,3")
    arq = tmp_path / "chapa.$2k"
    arq.write_text(txt, encoding="utf-8")
    m = ler_sap(arq)
    assert _total_vertical(m, "LIVE") == pytest.approx(-17000)   # a chapa não entra nos outros padrões
    assert any("carga automática" in a and "W0" in a for a in m.avisos)
    # erros-33: a chapa é área do programa (membrana, 1 elemento como no SAP2000) e o peso dela entra pela análise:
    # 4 m × 2 m × 0,01 m × 76,9729 kN/m³ × 1,3 = 8,0052 kN + o peso das barras × 1,3
    assert [m.secoes_area[a["secao"]]["tipo"] for a in m.areas.values()] == ["membrana"]
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_reacoes
    pj = Projeto.abrir(str(arq), tmp_path / "p")
    r = pj.rodar("DEAD", "1a", "interno")
    R = sum(float(x["F3"]) for x in tabela_reacoes(pj.sap, pj.mapa("DEAD"), r.final, "DEAD")) * 1000
    barras = sum(m.secoes[b["secao"]]["Area"] * np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]])
                 for b in m.barras.values()) * m.materiais["A36"]["gama"] * 1.3
    # SAP2000 26 (o mesmo modelo gravado limpo pelo programa): 13 693,85 N = barras + chapa. Faltavam 2,9 N: a mola de
    # w/θ da membrana (DRILL·E·t) ia ao chão e levava parte do peso; erros-33: FORA = 1e-8 → 0,0003 N
    assert R == pytest.approx(barras + 8 * 0.01 * 76972.9 * 1.3, rel=1e-7)


def test_combinacoes_aninhadas_expandem_rapido():
    """Regressão (P68, 08/dez): combinações de combinações re-expandidas a cada nível — 7,5 milhões de chamadas e
    ~11 min para abrir o arquivo. Com memória a expansão é linear."""
    import time
    from nucleo.conversor_sap import ModeloSAP, Padrao, combos_analisaveis
    m = ModeloSAP(*[{} for _ in range(9)])
    m.padroes = {f"P{k}": Padrao(f"P{k}") for k in range(16)}
    m.combos = {"N0": {"tipo": "Linear Add", "casos": [(f"P{k}", 1.0) for k in range(16)]}}
    for n in range(1, 25):                       # cada nível soma o anterior 2 vezes → 2^24 caminhos sem memória
        m.combos[f"N{n}"] = {"tipo": "Linear Add", "casos": [(f"N{n - 1}", 1.0), (f"N{n - 1}", 0.5)]}
    t = time.perf_counter()
    assert len(combos_analisaveis(m)) == 25
    assert time.perf_counter() - t < 1.0
    assert dict(expandir(m, "N2"))["P0"] == pytest.approx(1.5 ** 2)
