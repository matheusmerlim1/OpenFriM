"""Pedido (08/dez): gerar arquivos que o SAP2000 abre com perfis, carregamentos e tudo, e ler arquivos do SAP2000 já
trazendo perfis e cargas. Levantamento dos .$2k reais da equipe: só 5 de 106 abriam (nomes de nó/barra em texto,
unidades kN·mm e kN·m, ângulo de eixos locais, carga de área One way, combinação de casos)."""
import os

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.conversor_sap import expandir, ler_sap, montar_mastan

SAP_KN_M = '''File teste.$2k was saved on m/d/yy at h:mm:ss

TABLE:  "PROGRAM CONTROL"
   ProgramName=SAP2000   Version=26.3.0   CurrUnits="KN, m, C"   SteelCode="AISC 360-16"

TABLE:  "JOINT COORDINATES"
   Joint=N1   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=0   Z=0   SpecialJt=No   GlobalX=0   GlobalY=0   GlobalZ=0
   Joint=N2   CoordSys=GLOBAL   CoordType=Cartesian   XorR=4   Y=0   Z=0   SpecialJt=No   GlobalX=4   GlobalY=0   GlobalZ=0
   Joint=N3   CoordSys=GLOBAL   CoordType=Cartesian   XorR=4   Y=2   Z=0   SpecialJt=No   GlobalX=4   GlobalY=2   GlobalZ=0
   Joint=N4   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=2   Z=0   SpecialJt=No   GlobalX=0   GlobalY=2   GlobalZ=0
   Joint=7   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=0   Z=-3   SpecialJt=No   GlobalX=0   GlobalY=0   GlobalZ=-3

TABLE:  "JOINT RESTRAINT ASSIGNMENTS"
   Joint=7   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes
   Joint=N2   U1=No   U2=No   U3=Yes   R1=No   R2=No   R3=No
   Joint=N3   U1=No   U2=No   U3=Yes   R1=No   R2=No   R3=No
   Joint=N4   U1=No   U2=No   U3=Yes   R1=No   R2=No   R3=No

TABLE:  "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"
   Material=A36   UnitWeight=76,9729   UnitMass=7,849   E1=199947978,8   G12=76903068,77   U12=0,3   A1=1,17E-05

TABLE:  "MATERIAL PROPERTIES 03A - STEEL DATA"
   Material=A36   Fy=248211,28   Fu=399896   EffFy=372316,93   EffFu=439885,6

TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"
   SectionName=W150X29.8   Material=A36   Shape="I/Wide Flange"   t3=0,157   t2=0,153   tf=0,00927   tw=0,0066 _
        t2b=0,153   tfb=0,00927   FilletRadius=0   Area=0,00379   TorsConst=1,23E-07   I33=1,72E-05   I22=5,56E-06 _
        AS2=0,0010362   AS3=0,0023639   Z33=0,000247   Z22=0,000111   Cw=3,07E-08   FromFile=Yes   SectInFile=W150X29.8

TABLE:  "CONNECTIVITY - FRAME"
   Frame=B1   JointI=N1   JointJ=N2   IsCurved=No
   Frame=B2   JointI=N2   JointJ=N3   IsCurved=No
   Frame=B3   JointI=N3   JointJ=N4   IsCurved=No
   Frame=B4   JointI=N4   JointJ=N1   IsCurved=No
   Frame=12   JointI=7   JointJ=N1   IsCurved=No

TABLE:  "FRAME SECTION ASSIGNMENTS"
   Frame=B1   AnalSect=W150X29.8
   Frame=B2   AnalSect=W150X29.8
   Frame=B3   AnalSect=W150X29.8
   Frame=B4   AnalSect=W150X29.8
   Frame=12   AnalSect=W150X29.8

TABLE:  "FRAME LOCAL AXES ASSIGNMENTS 1 - TYPICAL"
   Frame=B3   Angle=90   AdvanceAxes=No

TABLE:  "CONNECTIVITY - AREA"
   Area=A1   NumJoints=4   Joint1=N1   Joint2=N2   Joint3=N3   Joint4=N4

TABLE:  "LOAD PATTERN DEFINITIONS"
   LoadPat=DEAD   DesignType=Dead   SelfWtMult=1
   LoadPat=LIVE   DesignType=Live   SelfWtMult=0
   LoadPat=PT   DesignType=Other   SelfWtMult=0

TABLE:  "LOAD CASE DEFINITIONS"
   Case=DEAD   Type=LinStatic
   Case=LIVE   Type=LinStatic
   Case=PT   Type=LinStatic
   Case=LV+PT   Type=LinStatic
   Case=MODAL   Type=LinModal

TABLE:  "CASE - STATIC 1 - LOAD ASSIGNMENTS"
   Case=DEAD   LoadType="Load pattern"   LoadName=DEAD   LoadSF=1
   Case=LIVE   LoadType="Load pattern"   LoadName=LIVE   LoadSF=1
   Case=PT   LoadType="Load pattern"   LoadName=PT   LoadSF=1
   Case=LV+PT   LoadType="Load pattern"   LoadName=LIVE   LoadSF=1
   Case=LV+PT   LoadType="Load pattern"   LoadName=PT   LoadSF=2

TABLE:  "JOINT LOADS - FORCE"
   Joint=N3   LoadPat=LIVE   CoordSys=GLOBAL   F1=0   F2=0   F3=-5   M1=0   M2=0   M3=0

TABLE:  "FRAME LOADS - DISTRIBUTED"
   Frame=B2   LoadPat=LIVE   CoordSys=GLOBAL   Type=Force   Dir=Z   DistType=RelDist   RelDistA=0   RelDistB=1 _
        AbsDistA=0   AbsDistB=2   FOverLA=-2   FOverLB=-2
   Frame=B3   LoadPat=LIVE   CoordSys=Local   Type=Force   Dir=2   DistType=RelDist   RelDistA=0   RelDistB=1 _
        AbsDistA=0   AbsDistB=4   FOverLA=-1   FOverLB=-1

TABLE:  "FRAME LOADS - POINT"
   Frame=B1   LoadPat=PT   CoordSys=GLOBAL   Type=Force   Dir=Gravity   DistType=RelDist   RelDist=0,5   AbsDist=2 _
        Force=10

TABLE:  "AREA LOADS - UNIFORM TO FRAME"
   Area=A1   LoadPat=LIVE   CoordSys=GLOBAL   Dir=Gravity   UnifLoad=1   DistType="One way"

TABLE:  "COMBINATION DEFINITIONS"
   ComboName=C1   ComboType="Linear Add"   AutoDesign=No   CaseType="Linear Static"   CaseName=DEAD   ScaleFactor=1,4
   ComboName=C1   CaseType="Linear Static"   CaseName=LV+PT   ScaleFactor=1,5
   ComboName=C2   ComboType="Linear Add"   AutoDesign=No   CaseType="Response Combo"   CaseName=C1   ScaleFactor=2
   ComboName=ENV   ComboType=Envelope   AutoDesign=No   CaseType="Response Combo"   CaseName=C1   ScaleFactor=1

END TABLE DATA
'''


@pytest.fixture
def modelo(tmp_path):
    arq = tmp_path / "teste.$2k"
    arq.write_text(SAP_KN_M, encoding="utf-8")
    return ler_sap(arq)


def _total_vertical(m, padrao):
    """Resultante vertical (N) do padrão: nodais + distribuídas + pontuais."""
    p = m.padroes[padrao]
    tot = sum(F[2] for _, F in p.nos)
    tot += sum(c.direcao[2] * sum((qa + qb) / 2 * (b - a) for a, b, qa, qb in c.trechos) for c in p.barras)
    tot += sum(c.direcao[2] * c.P for c in p.pontos)
    return tot


def test_unidades_kn_m_e_nomes_de_texto(modelo):
    m = modelo
    nome = {m.nome_junta(j): j for j in m.juntas}
    assert set(nome) == {"N1", "N2", "N3", "N4", "7"}
    assert np.allclose(m.juntas[nome["N3"]], [4000, 2000, 0])
    assert m.restricoes[nome["7"]] == (True,) * 6
    barra = {m.nome_barra(f): f for f in m.barras}
    assert set(barra) == {"B1", "B2", "B3", "B4", "12"}
    assert m.materiais["A36"]["E"] == pytest.approx(199948, rel=1e-5)          # N/mm²
    assert m.materiais["A36"]["Fy"] == pytest.approx(248.2, rel=1e-3)
    assert m.materiais["A36"]["gama"] == pytest.approx(7.697e-5, rel=1e-3)    # N/mm³
    s = m.secoes["W150X29.8"]
    assert s["Area"] == pytest.approx(3790) and s["I33"] == pytest.approx(1.72e7) and s["t3"] == pytest.approx(157)
    assert m.barras[barra["B3"]]["ang"] == 90


def test_cargas_pontual_local_e_area_one_way(modelo):
    m = modelo
    barra = {m.nome_barra(f): f for f in m.barras}
    pt = m.padroes["PT"].pontos
    assert len(pt) == 1 and pt[0].barra == barra["B1"] and pt[0].dist == pytest.approx(2000) and pt[0].P == 10000
    assert np.allclose(pt[0].direcao, [0, 0, -1])
    # carga local direção 2 na B3 com ângulo 90°: eixo 2 deixa de ser +Z e passa a ser horizontal
    loc = [c for c in m.padroes["LIVE"].barras if c.barra == barra["B3"] and abs(c.direcao[2]) < 1e-9]
    assert len(loc) == 1 and abs(np.linalg.norm(loc[0].direcao) - 1) < 1e-9
    # One way (ensaio no SAP2000 26): 1 kN/m² × 8 m² → tudo nas bordas perpendiculares ao eixo 1 (B2 e B4), 2 kN/m
    area = [c for c in m.padroes["LIVE"].barras if c.direcao[2] < 0 and c.barra in (barra["B2"], barra["B4"])
            and np.allclose(c.direcao, [0, 0, -1])]
    assert sorted(c.barra for c in area) == sorted([barra["B2"], barra["B4"]])
    for c in area:
        assert all(q == pytest.approx(2.0) for t in c.trechos for q in t[2:])        # N/mm = kN/m
    assert not [c for c in m.padroes["LIVE"].barras if c.barra in (barra["B1"],)]
    # resultante vertical do LIVE: nó −5 kN, B2 −2 kN/m × 2 m, área −8 kN
    assert _total_vertical(m, "LIVE") == pytest.approx(-17000)


def test_casos_e_combinacoes_de_combinacoes(modelo):
    m = modelo
    assert dict(expandir(m, "C1")) == pytest.approx({"DEAD": 1.4, "LIVE": 1.5, "PT": 3.0})
    assert dict(expandir(m, "C2")) == pytest.approx({"DEAD": 2.8, "LIVE": 3.0, "PT": 6.0})
    with pytest.raises(ValueError):
        expandir(m, "ENV")
    from nucleo.projeto import Projeto
    assert "ENV" not in Projeto(m.arquivo, m.arquivo, m).combos
    assert any("ENV" in a for a in m.avisos)


def test_carga_pontual_entra_na_malha(modelo):
    m = modelo
    mod, mapa = montar_mastan(m, "PT")
    tot = sum(n.carga[1] for n in mod.nos)                     # Y do MASTAN2 = Z do SAP2000
    assert tot == pytest.approx(-10000)
    f = next(f for f in m.barras if m.nome_barra(f) == "B1")
    assert 2000.0 in [round(x, 6) for x in mapa["barras"][f]["estacoes"]]


def test_volta_ao_arquivo_sem_perder_nada(modelo, tmp_path):
    m = modelo
    saida = tmp_path / "volta.$2k"
    M.escrever_s2k(m, saida)
    txt = saida.read_text(encoding="utf-8")
    assert "Frame=B3" in txt and "Joint=N1" in txt and 'TABLE:  "FRAME LOADS - POINT"' in txt
    assert 'TABLE:  "FRAME LOCAL AXES ASSIGNMENTS 1 - TYPICAL"' in txt
    m2 = ler_sap(saida)
    assert {m2.nome_barra(f) for f in m2.barras} == {m.nome_barra(f) for f in m.barras}
    for p in m.padroes:
        assert _total_vertical(m2, p) == pytest.approx(_total_vertical(m, p))
        assert len(m2.padroes[p].pontos) == len(m.padroes[p].pontos)
    assert dict(expandir(m2, "C2")) == pytest.approx(dict(expandir(m, "C2")))
    b3 = next(f for f in m2.barras if m2.nome_barra(f) == "B3")
    assert m2.barras[b3]["ang"] == 90
    assert m2.secoes["W150X29.8"]["Area"] == pytest.approx(3790)


def test_secao_para_o_sap2000_mantem_propriedades_do_catalogo():
    """O SAP2000 recalcula I/U/tubo pelas dimensões sem raio de concordância (W150X29.8: A = 3750 em vez de 3790):
    perfil AISC vai como FromFile da biblioteca; os demais levam modificadores que devolvem as propriedades."""
    s = M.secao_catalogo("W150X29.8", "A36")
    r = M.secao_para_sap("W150X29.8", s)
    assert M._sim_txt(r["FromFile"]) and r["SectInFile"] == "W150X29.8"
    outro = next(n for n, p in M.catalogo().items() if p["forma"] == "I" and "Gerdau" in p.get("familia", ""))
    s = M.secao_catalogo(outro, "A36")
    r = M.secao_para_sap(outro, s)
    assert "FromFile" not in r
    assert r["Area"] * r.get("AMod", 1.0) == pytest.approx(s["Area"])
    assert r["I33"] * r.get("I3Mod", 1.0) == pytest.approx(s["I33"])
    assert r["TorsConst"] * r.get("JMod", 1.0) == pytest.approx(s["TorsConst"])


def test_secao_com_modificadores_entra_na_analise():
    m = M.novo_modelo()
    nome = next(n for n, p in M.catalogo().items() if p["forma"] == "I" and "Gerdau" in p.get("familia", ""))
    m.secoes["X"] = M.secao_para_sap(nome, M.secao_catalogo(nome, "A36"))
    m.secoes["X"]["SectionName"] = "X"
    M.importar_linhas(m, [((0, 0, 0), (0, 0, 3000))], "X")
    M.definir_apoio(m, 1, (True,) * 6)
    mod, _ = montar_mastan(m, "DEAD")
    s = next(s for s in mod.secoes if s.nome.startswith("X"))
    assert s.A == pytest.approx(M.catalogo()[nome]["A"])


@pytest.mark.skipif(os.environ.get("TESTE_SAP2000") != "1", reason="abre o SAP2000 (lento): TESTE_SAP2000=1")
def test_sap2000_abre_o_arquivo_gravado(modelo, tmp_path):
    from nucleo import sap_api
    saida = tmp_path / "para_sap.$2k"
    M.escrever_s2k(modelo, saida)
    with sap_api.SAP() as s:
        s.abrir(saida)
        n = s.contagens()
        T = s.tabelas()
    assert n["nos"] == 5 and n["barras"] == 5 and n["cargas_pontuais"] == 1
    from nucleo.conversor_sap import modelo_de_tabelas
    m3 = modelo_de_tabelas(T, saida)
    for p in modelo.padroes:
        assert _total_vertical(m3, p) == pytest.approx(_total_vertical(modelo, p), rel=1e-6)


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
    assert any(t.startswith("Pontuais nas barras") for t in textos)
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
    """Casos 'Accel UX' (movimento de navio): 792 das 793 combinações de MC-3010.92 usavam. Ensaio no SAP2000 26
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
    da barra divergiam do SAP2000 (MC-3010.92 V01)."""
    import re
    from nucleo import conversor_sap, sap_api
    usadas = set(re.findall(r'"([A-Z][A-Z0-9 ()/-]* - [A-Z0-9 ()/-]*[A-Z0-9)]|MASS SOURCE|PROGRAM CONTROL|JOINT COORDINATES)"',
                            open(conversor_sap.__file__, encoding="utf-8").read()))
    usadas = {t for t in usadas if not t.startswith("OPENSEES INTERFACE")}
    assert usadas - set(sap_api.TABELAS) == set()


def test_peso_proprio_de_area_com_secao_e_aviso_de_carga_automatica(tmp_path):
    """Regressão (MC-3010.92 V01 .sdb): o DEAD do SAP2000 inclui o peso das chapas (área Shell/Membrane com espessura)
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
    # 4 m × 2 m × 0,01 m × 76,9729 kN/m³ × 1,3 = 8,0052 kN, para baixo
    assert _total_vertical(m, "DEAD") == pytest.approx(-8 * 0.01 * 76972.9 * 1.3)
    assert _total_vertical(m, "LIVE") == pytest.approx(-17000)   # a chapa não entra nos outros padrões
    assert any("carga automática" in a and "W0" in a for a in m.avisos)
    assert any("rigidez da chapa não entra" in a for a in m.avisos)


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


CANTONEIRA = '''TABLE:  "PROGRAM CONTROL"
   ProgramName=SAP2000   Version=26.3.0   CurrUnits="N, mm, C"
TABLE:  "JOINT COORDINATES"
   Joint=1   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=0   Z=0
   Joint=2   CoordSys=GLOBAL   CoordType=Cartesian   XorR=1000   Y=0   Z=0
TABLE:  "JOINT RESTRAINT ASSIGNMENTS"
   Joint=1   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes
TABLE:  "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"
   Material=A36   UnitWeight=0   UnitMass=0   E1=200000   G12=76923,08   U12=0,3   A1=1,17E-05
TABLE:  "MATERIAL PROPERTIES 03A - STEEL DATA"
   Material=A36   Fy=250   Fu=400   EffFy=275   EffFu=440
TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"
   SectionName=L76   Material=A36   Shape=Angle   t3=76,2   t2=76,2   tf=6,35   tw=6,35   Area=929   TorsConst=13000 _
        I33=512000   I22=512000   I23=304389,385   Z33=16700   Z22=16700   CGOffset3=16,9   CGOffset2=-16,9
TABLE:  "CONNECTIVITY - FRAME"
   Frame=1   JointI=1   JointJ=2   IsCurved=No
TABLE:  "FRAME SECTION ASSIGNMENTS"
   Frame=1   AnalSect=L76   MatProp=Default
TABLE:  "FRAME INSERTION POINT ASSIGNMENTS"
   Frame=1   CardinalPt=%s   CoordSys=Local   JtOffsetXI=0   JtOffsetYI=%s   JtOffsetZI=0   JtOffsetXJ=0   JtOffsetYJ=%s _
        JtOffsetZJ=0   Mirror2=No   Mirror3=No   Transform=Yes
TABLE:  "LOAD PATTERN DEFINITIONS"
   LoadPat=P   DesignType=Other   SelfWtMult=0
TABLE:  "JOINT LOADS - FORCE"
   Joint=2   LoadPat=P   CoordSys=GLOBAL   F1=0   F2=0   F3=-1000   M1=0   M2=0   M3=0
END TABLE DATA
'''


def test_cantoneira_flexiona_nos_eixos_principais_como_o_sap2000(tmp_path):
    """Regressão (MC-3010.92, 09/dez): o SAP2000 usa o produto de inércia I23 da cantoneira — balanço de L76X76X6.4
    com carga vertical dá flecha lateral (SAP2000 26: U2 = −2,83 mm para U3 = −4,87 mm); o programa ignorava I23
    (U2 = 0). Resultado conferido com a flexão oblíqua: δ = PL³/3E · (I22, −I23)/(I22·I33 − I23²)."""
    from nucleo.projeto import Projeto
    arq = tmp_path / "l.$2k"
    arq.write_text(CANTONEIRA % (10, 0, 0), encoding="utf-8")
    pj = Projeto.abrir(arq, tmp_path / "t")
    rod = pj.rodar("P", "1a", motor="interno")
    u = {r["Joint"]: r for r in pj.deslocamentos_juntas(rod)}[2]
    I, I23, c = 512000.0, 304389.385, 1000.0 * 1000.0 ** 3 / (3 * 200000.0)
    D = I * I - I23 ** 2
    assert u["U3"] == pytest.approx(-c * I / D, rel=1e-3)
    assert u["U2"] == pytest.approx(-c * I23 / D, rel=1e-3)        # local 3 = −Y global
    # esforços de volta nos eixos 2-3 do SAP2000: só M3 (carga em −2), M2 = 0
    e = [r for r in pj.esforcos(rod) if r["Frame"] == 1 and r["Station"] == 0][0]
    assert e["M2"] == pytest.approx(0, abs=1e-6) and abs(e["M3"]) == pytest.approx(1.0, rel=1e-6)


def test_joint_offset_e_centroide_da_cantoneira(tmp_path):
    """Regressão: o SAP2000 grava JtOffsetXI/YI/ZI (o programa procurava JtOffset1I e ignorava os −133,5 mm das
    cantoneiras do MC-3010.92); ponto cardinal de cantoneira usa CGOffset2/3 (centroide fora do centro da caixa)."""
    from nucleo.conversor_sap import _offset_cardinal, deslocamentos_no
    arq = tmp_path / "l.$2k"
    arq.write_text(CANTONEIRA % (2, -133.5, -133.5), encoding="utf-8")
    m = ler_sap(arq)
    oi, oj = deslocamentos_no(m, 1)
    e1, e2, e3 = m.eixos(1)
    assert np.allclose(oi, -133.5 * e2) and np.allclose(oj, -133.5 * e2)
    card = _offset_cardinal(2, m.secoes["L76"], e2, e3)
    assert np.allclose(card, (76.2 / 2 - 16.9) * e2 + 16.9 * e3)      # nó no meio da base → centroide
    assert not any("joint offsets" in a for a in m.avisos)


BIENGASTADA = '''TABLE:  "PROGRAM CONTROL"
   ProgramName=SAP2000   Version=26.3.0   CurrUnits="N, mm, C"
TABLE:  "JOINT COORDINATES"
   Joint=1   CoordSys=GLOBAL   CoordType=Cartesian   XorR=0   Y=0   Z=0
   Joint=2   CoordSys=GLOBAL   CoordType=Cartesian   XorR=4000   Y=0   Z=0
   Joint=3   CoordSys=GLOBAL   CoordType=Cartesian   XorR=4000   Y=0   Z=0
TABLE:  "JOINT RESTRAINT ASSIGNMENTS"
   Joint=1   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes
   Joint=2   U1=Yes   U2=Yes   U3=Yes   R1=Yes   R2=Yes   R3=Yes
TABLE:  "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES"
   Material=AC   UnitWeight=0   UnitMass=0   E1=200000   G12=76923,08   U12=0,3   A1=1,17E-05
TABLE:  "MATERIAL PROPERTIES 03A - STEEL DATA"
   Material=AC   Fy=250   Fu=400   EffFy=275   EffFu=440
TABLE:  "FRAME SECTION PROPERTIES 01 - GENERAL"
   SectionName=T   Material=AC   Shape=Tee   t3=100   t2=100   tf=10   tw=10   Area=1900   TorsConst=60000 _
        I33=1800000   I22=850000   Z33=30000   Z22=20000
TABLE:  "CONNECTIVITY - FRAME"
   Frame=1   JointI=1   JointJ=2   IsCurved=No
TABLE:  "FRAME SECTION ASSIGNMENTS"
   Frame=1   AnalSect=T   MatProp=Default
TABLE:  "LOAD PATTERN DEFINITIONS"
   LoadPat=REC   DesignType=Other   SelfWtMult=0
   LoadPat=TEMP   DesignType=Temperature   SelfWtMult=0
TABLE:  "JOINT LOADS - GROUND DISPLACEMENT"
   Joint=2   LoadPat=REC   CoordSys=GLOBAL   U1=0   U2=0   U3=-10   R1=0   R2=0   R3=0
   Joint=3   LoadPat=REC   CoordSys=GLOBAL   U1=0   U2=0   U3=-5   R1=0   R2=0   R3=0
TABLE:  "FRAME LOADS - STRAIN"
   Frame=1   LoadPat=TEMP   Component=Strain11   Strain=0,0005   JtPattern=None
TABLE:  "FRAME TENSION AND COMPRESSION LIMITS"
   Frame=1   TensLimit=No   CompLimit=Yes   Compression=0
END TABLE DATA
'''


def test_recalque_e_deformacao_imposta(tmp_path):
    """Verificação da leitura (09/dez): 8 arquivos reais têm recalque de apoio (JOINT LOADS - GROUND DISPLACEMENT) e 2
    têm deformação imposta (FRAME LOADS - STRAIN) — eram ignorados sem aviso. Biengastada: recalque δ no apoio J →
    V = 12EIδ/L³, M = 6EIδ/L²; ε imposta → N = −EAε."""
    from nucleo.projeto import Projeto
    arq = tmp_path / "b.$2k"
    arq.write_text(BIENGASTADA, encoding="utf-8")
    pj = Projeto.abrir(arq, tmp_path / "t")
    m = pj.sap
    assert any("coincidentes" in a and "2=3" in a for a in m.avisos)          # nó 3 em cima do 2, solto
    assert any("sem apoio ignorado" in a for a in m.avisos)                   # recalque no nó 3 (sem apoio)
    assert any("SEM verificação" in a and "Tee" in a for a in m.avisos)
    assert any("tração/compressão" in a for a in m.avisos)
    E, I, A, L, d = 200000.0, 1800000.0, 1900.0, 4000.0, 10.0
    for motor in ("interno",):
        rod = pj.rodar("REC", "1a", motor=motor)
        R = {r["Joint"]: r for r in pj.reacoes(rod)}
        assert R[2]["F3"] * 1e3 == pytest.approx(-12 * E * I * d / L ** 3, rel=1e-6)    # apoio puxa a viga para baixo
        assert abs(R[1]["M2"]) * 1e6 == pytest.approx(6 * E * I * d / L ** 2, rel=1e-6)
        rod = pj.rodar("REC", "2a", motor=motor)                                       # 2ª ordem também
        assert {r["Joint"]: r for r in pj.reacoes(rod)}[2]["F3"] * 1e3 == pytest.approx(-12 * E * I * d / L ** 3, rel=1e-3)
        rod = pj.rodar("TEMP", "1a", motor=motor)
        P = [r["P"] for r in pj.esforcos(rod) if r["Frame"] == 1]
        assert P[0] * 1e3 == pytest.approx(-E * A * 0.0005, rel=1e-6) and P[-1] == pytest.approx(P[0])
    # volta ao arquivo sem perder
    m2 = ler_sap(M.escrever_s2k(m, tmp_path / "ida_volta.$2k"))
    assert [(j, U.tolist()) for j, U in m2.padroes["REC"].recalques] == [(2, [0, 0, -10, 0, 0, 0])]
    assert m2.padroes["TEMP"].deformacoes == [(1, 0.0005)]


def test_referencia_quebrada_da_erro_claro(tmp_path):
    arq = tmp_path / "x.$2k"
    arq.write_text(BIENGASTADA.replace("AnalSect=T ", "AnalSect=W999 "), encoding="utf-8")
    with pytest.raises(ValueError, match="W999"):
        ler_sap(arq)
    arq.write_text(BIENGASTADA.replace("JointJ=2", "JointJ=99"), encoding="utf-8")
    with pytest.raises(ValueError, match="99"):
        ler_sap(arq)


def test_recalque_no_opensees(tmp_path):
    """OpenSees: recalque por 'sp' no padrão (constraints Transformation — Plain só aceita restrição homogênea)."""
    from nucleo.projeto import Projeto, opensees_disponivel
    if not opensees_disponivel():
        pytest.skip("OpenSees.exe não instalado")
    arq = tmp_path / "b.$2k"
    arq.write_text(BIENGASTADA, encoding="utf-8")
    pj = Projeto.abrir(arq, tmp_path / "t")
    rod = pj.rodar("REC", "1a", motor="opensees")
    R = {r["Joint"]: r for r in pj.reacoes(rod)}
    assert R[2]["F3"] * 1e3 == pytest.approx(-12 * 200000.0 * 1800000.0 * 10 / 4000.0 ** 3, rel=1e-6)


def test_barra_com_secao_none_sai_da_analise(tmp_path):
    """Ida e volta dos 106 arquivos reais (09/dez): 9 têm barras com AnalSect=None (objeto sem propriedade, que o SAP2000
    não analisa) e a checagem nova de seção inexistente recusava o arquivo. Agora a barra sai do modelo com aviso,
    junto com as cargas, deformações e grupos dela."""
    txt = BIENGASTADA.replace(
        '   Frame=1   JointI=1   JointJ=2   IsCurved=No\n',
        '   Frame=1   JointI=1   JointJ=2   IsCurved=No\n   Frame=2   JointI=2   JointJ=3   IsCurved=No\n').replace(
        '   Frame=1   AnalSect=T   MatProp=Default\n',
        '   Frame=1   AnalSect=T   MatProp=Default\n   Frame=2   AnalSect=None   MatProp=Default\n').replace(
        '   Frame=1   LoadPat=TEMP   Component=Strain11   Strain=0,0005   JtPattern=None\n',
        '   Frame=1   LoadPat=TEMP   Component=Strain11   Strain=0,0005   JtPattern=None\n'
        '   Frame=2   LoadPat=TEMP   Component=Strain11   Strain=0,001   JtPattern=None\n')
    arq = tmp_path / "n.$2k"
    arq.write_text(txt, encoding="utf-8")
    m = ler_sap(arq)
    assert list(m.barras) == [1]
    assert any("seção None" in a and "2" in a for a in m.avisos)
    assert [f for f, _ in m.padroes["TEMP"].deformacoes] == [1]
    # e continua analisável
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(arq, tmp_path / "t")
    assert pj.reacoes(pj.rodar("TEMP", "1a", motor="interno"))
