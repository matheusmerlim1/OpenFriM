"""Regressões de QA do concreto (22/dez): o que se perdia ao salvar/reabrir o .$2k e contas conferidas à mão."""
import math

import pytest

from nucleo import modelador as M
from nucleo.concreto import materiais as MA


def test_agregado_e_eci_voltam_do_s2k(tmp_path):
    """Bug: o .$2k só tem E1 (Ecs); ao reabrir o concreto perdia αE e Eci — o diálogo Material mostrava granito
    (αE = 1) para um concreto de basalto e a memória trocava Eci por Ecs."""
    from nucleo.conversor_sap import ler_sap
    m = M.novo_modelo()
    MA.garantir_concreto(m, 30, 1.2, nome="CB")
    MA.garantir_concreto(m, 60, 0.9, nome="CC")
    M.escrever_s2k(m, tmp_path / "m.$2k")
    m2 = ler_sap(tmp_path / "m.$2k")
    for k in ("CB", "CC"):
        assert m2.materiais[k]["alfaE"] == m.materiais[k]["alfaE"]
        assert m2.materiais[k]["Eci"] == pytest.approx(m.materiais[k]["Eci"])


def _laje_sem_negativa(tmp_path):
    from nucleo.concreto import armadura as AR, lajes as LJ, secoes as SC
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    mat = MA.garantir_concreto(m, 30)
    nos = [M.adicionar_no(m, x, y, 0) for x, y in ((0, 0), (4000, 0), (4000, 4000), (0, 4000))]
    SC.criar(m, "V", "Rectangular", 200, 400, mat, AR.padrao("viga"))
    fs = [M.adicionar_barra(m, nos[k], nos[(k + 1) % 4], "V") for k in range(4)]
    for n in nos:
        M.definir_apoio(m, n, M.APOIOS["Engaste"])
    c = LJ.criar(m, 120, mat, barras=fs, malha=500)
    M.definir_combinacao(m, "C1", [("DEAD", 1.4)])
    p = Projeto(tmp_path / "l.$2k", tmp_path / "t", m)
    p.rodar("C1", "1a", motor="interno")
    return p, c


def test_laje_sem_armadura_na_face_tracionada_explica_e_nao_gera_nan(tmp_path):
    """Bug: momento numa face sem barras dava razão inf; a janela mostrava 'inf', sem aviso, e a barra animada
    calculava inf·0 = NaN no 1º quadro."""
    import math
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface import animacao_cfg
    from interface.concreto_avisos import BarraRazao
    from interface.concreto_laje_ui import DialogoResultadoLajes
    from nucleo.concreto import lajes as LJ
    p, c = _laje_sem_negativa(tmp_path)
    r = LJ.verificar(p, ["C1"])[c["nome"]]
    assert math.isinf(r["razao"])
    assert any("sem armadura" in a["texto"] and a["nivel"] == "erro" for a in r["avisos"])
    b = BarraRazao()
    b.definir(math.inf, "x")
    assert math.isfinite(b.valor) and b.valor > 1
    animacao_cfg.instantaneo(True)
    try:
        d = DialogoResultadoLajes(None, {c["nome"]: r})
        assert d.barras[c["nome"]].rotulo.startswith("∞")
    finally:
        animacao_cfg.instantaneo(False)


def test_excluir_aco_da_armadura_mostra_dependentes_e_verificar_modelo_avisa():
    """Bug: excluir o material CA-50 (Rebar) não listava dependentes e saía calado; as seções de concreto ficavam
    apontando para um RebarMatL que não existe (o .$2k vai assim para o SAP2000)."""
    from nucleo.dependencias.excluir import excluir
    from nucleo.dependencias.grafo import dependentes
    from nucleo.verificar_modelo import verificar
    from testes.test_concreto import _portico
    m, _ = _portico()
    deps = {d["item"] for d in dependentes(m, ("material", "CA-50")) if d["nivel"] == 1}
    assert deps == {("secao", "P30X50"), ("secao", "V20X50")}
    excluir(m, ("material", "CA-50"))
    txt = [x["texto"] for x in verificar(m, rigidez=False)]
    assert any("aço da armadura CA-50 não definido" in t for t in txt)


def test_tabelas_de_resultados_tem_a_das_lajes_e_excel_com_infinito(tmp_path):
    """Bug: a tabela 'Concrete Design 3 - Slab Summary' existia mas nunca entrava nas Tabelas de resultados (todas()
    chamava sem os resultados das lajes); e razão inf ia vazia para o Excel (openpyxl grava <v></v>)."""
    import openpyxl
    from nucleo import tabelas_sap as TS
    p, c = _laje_sem_negativa(tmp_path)
    tabs = TS.todas(p)
    t = next(t for t in tabs if t[0].startswith("Concrete Design 3 - Slab"))
    assert t[2][0][0] == c["nome"]
    TS.exportar_excel(tabs, tmp_path / "t.xlsx")
    ws = openpyxl.load_workbook(tmp_path / "t.xlsx")["Concrete Design 3 - Slab Summar"]
    assert ws.cell(3, t[1].index("Ratio") + 1).value == "∞"
    pytest.importorskip("PySide6.QtWidgets")
    from interface.tabelas_ui import texto
    assert texto(math.inf) == "∞" and texto(float("nan")) == "—"


def test_smath_com_barras_de_concreto_tem_o_capitulo_e_nao_a_ficha_do_aco(tmp_path):
    """Bug: no relatório SMath cada barra de concreto caía no passo a passo do aço e saía
    "(passo a passo indisponível: 'Fy')"; o capítulo de concreto (N–M, cortante, lajes) não ia para o SMath."""
    from nucleo import relatorio_analise as R
    from nucleo.projeto import Projeto
    from testes.test_concreto import _portico
    m, _ = _portico()
    p = Projeto(tmp_path / "c.$2k", tmp_path / "t", m)
    p.rodar("C1", "1a", motor="interno")
    aisc = p.verificar_aisc("1a", motor="interno")
    arq = R.gerar_smath(p, tmp_path / "r.sm", R.resumos(p, ["C1"], "1a"), aisc=aisc)
    x = arq.read_text(encoding="utf-8")
    assert "ESTRUTURAS DE CONCRETO" in x and "Verificação das barras de concreto" in x
    assert "indisponível" not in x


def test_secao_de_concreto_com_nome_de_perfil_de_aco_avisa_sem_excecao(tmp_path, monkeypatch):
    """Bug: dar a uma seção de concreto o nome de um perfil de aço do modelo levantava ValueError não tratado no
    botão Pilar/Viga (a Laje já avisava). Agora: aviso, nada muda."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from interface.janela import concreto_acoes as A
    from nucleo.projeto import Projeto
    avisos = []
    monkeypatch.setattr(A.QMessageBox, "warning", lambda *a: avisos.append(a[-1]))
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(Projeto.novo(tmp_path))
        m = j.proj.sap
        m.secoes["W310X38.7"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W310X38.7")

        def preencher(d):
            d.ed_nome.setText("W310X38.7")
            return True
        assert A.secao(j, "viga", preencher) is None
        assert avisos and "de aço" in avisos[0] and "Concreto" not in m.secoes["W310X38.7"]
    finally:
        j.modificado = False
        j.close()


def test_material_concreto_nao_sobrescreve_o_aco(monkeypatch, tmp_path):
    """Bug: 'Nome do material' = A36 no Material concreto trocava o aço A36 do modelo por concreto, calado (todos os
    perfis de aço viravam concreto). Agora o núcleo recusa e o botão avisa."""
    m = M.novo_modelo()
    m.materiais["A36"] = {"E": 200000.0, "nu": 0.3, "gama": 7.849e-5, "Fy": 250.0, "Fu": 400.0}
    with pytest.raises(ValueError):
        MA.garantir_concreto(m, 30, nome="A36")
    assert m.materiais["A36"]["Fy"] == 250.0
    assert MA.garantir_concreto(m, 30) == "C30" and MA.garantir_concreto(m, 30, 1.2) == "C30"   # concreto: atualiza


def test_cancelar_pilar_ou_laje_nao_deixa_c30_nem_marco_vazio(tmp_path, monkeypatch):
    """Bug: Pilar/Viga/Laje de concreto num modelo sem concreto criava o C30 (e o marco do Ctrl+Z) ANTES do
    diálogo; Cancelar (ou erro ao aplicar) deixava o C30 no modelo e um Ctrl+Z que não desfazia nada visível."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from interface.janela import concreto_acoes as A
    from nucleo.concreto import materiais as MA
    from nucleo.projeto import Projeto
    monkeypatch.setattr(A.QMessageBox, "warning", lambda *a: None)
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(Projeto.novo(tmp_path))
        m = j.proj.sap
        mats, hist = set(m.materiais), len(j.esb.historico)
        assert A.secao(j, "pilar", lambda d: False) is None
        assert A.laje(j, lambda d: False) is None
        assert set(m.materiais) == mats and not MA.concretos(j.proj.sap) and len(j.esb.historico) == hist
        m.secoes["W310X38.7"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W310X38.7")
        j.marco()
        hist = len(j.esb.historico)

        def nome_de_aco(d):
            d.ed_nome.setText("W310X38.7")
            return True
        assert A.secao(j, "viga", nome_de_aco) is None                 # erro ao aplicar: volta igual
        assert not MA.concretos(j.proj.sap) and len(j.esb.historico) == hist
        logs = []
        j.log = logs.append
        assert A.secao(j, "pilar", lambda d: True)                       # confirmado: C30 fica e é avisado
        assert MA.concretos(j.proj.sap) and any("C30 criado" in t for t in logs)
        j.desfazer()
        assert not MA.concretos(j.proj.sap)
    finally:
        j.modificado = False
        j.close()


def test_log_do_verificar_lajes_nao_escreve_inf(tmp_path, monkeypatch):
    """Bug: laje sem barras na face tracionada → o log do Verificar lajes dizia 'razão inf'."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from interface.janela import concreto_acoes as A
    p, c = _laje_sem_negativa(tmp_path)
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(p)
        logs = []
        j.log = logs.append
        A.verificar_lajes(j, mostrar=False)
        linha = next(t for t in logs if t.startswith(f"Laje {c['nome']}"))
        assert "inf" not in linha and "∞" in linha
    finally:
        j.modificado = False
        j.close()


def test_ler_s2k_nao_diz_que_barra_de_concreto_fica_sem_verificacao():
    """Bug: ao abrir um .$2k com pilares/vigas de concreto, o aviso dizia 'barras analisadas mas SEM verificação de
    norma (só I, U e tubo): Rectangular (n)' — mas elas são verificadas pelo concreto (aba 4). Retângulo de aço
    (sem dados de concreto) continua avisando."""
    from nucleo.concreto import armadura as AR, secoes as SC
    from nucleo.sap.conferencia import _conferir_modelo
    m = M.novo_modelo()
    mat = MA.garantir_concreto(m, 30)
    SC.criar(m, "P", "Rectangular", 300, 300, mat, AR.padrao("pilar"))
    a, b, c = (M.adicionar_no(m, 0, 0, z) for z in (0, 3000, 6000))
    M.adicionar_barra(m, a, b, "P")
    avisos = []
    _conferir_modelo(m, avisos.append)
    assert not any("SEM verificação" in t for t in avisos)
    m.secoes["R"] = dict(m.secoes["P"], SectionName="R", Material="A36")
    m.secoes["R"].pop("Concreto")
    M.adicionar_barra(m, b, c, "R")
    _conferir_modelo(m, avisos.append)
    assert not any("SEM verificação" in t for t in avisos)      # erros-33: barra retangular de aço = AISC 360
    m.secoes["R"]["Shape"] = "General"
    _conferir_modelo(m, avisos.append)
    assert any("SEM verificação" in t and "General (1)" in t for t in avisos)
