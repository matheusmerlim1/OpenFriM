"""Marca "combinação já majorada (ELU)" (decisão de 23/dez): o concreto e a sapata só aplicam γf = 1,4 nas
combinações de serviço — combinação que o usuário já majorou (NBR ×1,4) não é majorada duas vezes num modelo ASD.
Heurística padrão, geradores, .$2k ida e volta, diálogo Combinação e textos da memória."""
import os
from pathlib import Path

import pytest

from nucleo import combos_majoradas as CMJ
from nucleo import modelador as M
from nucleo import sapatas as SP
from nucleo.concreto import armadura as AR, materiais as MA, secoes as SC
from nucleo.conversor_sap import Padrao

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _m():
    m = M.novo_modelo()                                  # aço ASD: combinações do modelo esperadas de serviço
    m.padroes["DEAD"].tipo = "Dead"
    for p, t in (("LIVE", "Live"), ("VENTO", "Wind")):
        m.padroes[p] = Padrao(p, tipo=t)
    return m


def test_heuristica_pelos_fatores():
    m = _m()
    M.definir_combinacao(m, "ELU", [("DEAD", 1.4), ("LIVE", 1.4)])         # NBR, já majorada
    M.definir_combinacao(m, "LRFD", [("DEAD", 1.2), ("LIVE", 1.6)])
    M.definir_combinacao(m, "SERV", [("DEAD", 1.0), ("LIVE", 1.0)])
    M.definir_combinacao(m, "V14", [("VENTO", 1.4)])                         # ≥ 1,4 em qualquer carga
    M.definir_combinacao(m, "SO_L", [("LIVE", 1.0)])                         # sem permanente: vale a norma (ASD)
    M.definir_combinacao(m, "DE_ELU", [("ELU", 1.0)])                        # combinação de combinação
    assert [CMJ.majorada(m, c) for c in ("ELU", "LRFD", "SERV", "V14", "SO_L", "DE_ELU")] == \
        [True, True, False, True, False, True]
    m.preferencias_aco["Provision"] = "LRFD"                                 # norma de estados-limites
    assert CMJ.majorada(m, "SO_L") and not CMJ.majorada(m, "SERV")           # os fatores mandam quando dizem algo
    assert CMJ.gama_f(m, "SERV", 1.4) == 1.4 and CMJ.gama_f(m, "ELU", 1.4) == 1.0


def test_marca_informada_manda_e_editar_mantem():
    m = _m()
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)], majorada=True)
    assert m.combos["C1"]["majorada"] is True and CMJ.gama_f(m, "C1", 1.4) == 1.0
    M.definir_combinacao(m, "C1B", [("DEAD", 1.0), ("LIVE", 1.0)], antigo="C1")   # editar sem dizer: mantém
    assert m.combos["C1B"]["majorada"] is True
    M.definir_combinacao(m, "C2", [("DEAD", 1.4)], majorada=False)
    assert CMJ.gama_f(m, "C2", 1.4) == 1.4
    M.definir_combinacao(m, "C3", [("DEAD", 1.4)])
    assert "majorada" not in m.combos["C3"] and CMJ.informada(m, "C3") is None


def test_geradores_gravam_a_origem():
    from nucleo.comparacao import aplicar_combinacoes
    from nucleo.normas import gerar_combinacoes
    m = _m()
    nbr = aplicar_combinacoes(m, gerar_combinacoes("NBR 8800:2008", m.padroes))
    api = aplicar_combinacoes(m, gerar_combinacoes("API RP 2A-WSD", m.padroes))
    assert nbr and all(m.combos[c]["majorada"] is True for c in nbr)
    assert api and all(m.combos[c]["majorada"] is False for c in api)
    dnv = aplicar_combinacoes(m, gerar_combinacoes("DNV-OS-C101 (LRFD)", m.padroes))
    b = [c for c in dnv if dict(m.combos[c]["casos"]).get("DEAD") == 1.0]   # ULS b): 1,0·G — só a origem diz
    assert b and all(CMJ.majorada(m, c) for c in b)


def test_s2k_ida_e_volta_da_marca(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    m = _m()
    M.definir_combinacao(m, "SIM", [("DEAD", 1.0)], majorada=True)
    M.definir_combinacao(m, "NAO", [("DEAD", 1.4)], majorada=False)
    M.definir_combinacao(m, "LIVRE", [("DEAD", 1.0)])
    m.combos["LIVRE"]["descricao"] = "sem marca"
    escrever_s2k(m, tmp_path / "c.$2k")
    txt = (tmp_path / "c.$2k").read_text(encoding="utf-8")
    assert "Combo=SIM   Majorada=Yes" in txt and "Combo=NAO   Majorada=No" in txt
    m2 = ler_sap(tmp_path / "c.$2k")
    assert m2.combos["SIM"]["majorada"] is True and m2.combos["NAO"]["majorada"] is False
    assert "majorada" not in m2.combos["LIVRE"] and m2.combos["LIVRE"]["descricao"] == "sem marca"
    escrever_s2k(m, tmp_path / "l.$2k", limpo=True)                        # SAP2000 puro: sem a tabela própria
    assert "Majorada" not in (tmp_path / "l.$2k").read_text(encoding="utf-8")


def _pilar(tmp_path, combos):
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    mat = MA.garantir_concreto(m, 30)
    cp = AR.padrao("pilar")
    cp["pilar"].update(n_b=3, n_h=3, d_canto=16, d_face=12.5)
    SC.criar(m, "P30X50", "Rectangular", 300, 500, mat, cp)
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    f = M.adicionar_barra(m, a, b, "P30X50")
    M.definir_apoio(m, a, M.APOIOS["Engaste"])
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    M.carga_nodal(m, "DEAD", b, (5e3, 0, -400e3, 0, 0, 0))
    for nome, fat, mj in combos:
        M.definir_combinacao(m, nome, [("DEAD", fat)], majorada=mj)
    return Projeto(tmp_path / "c.$2k", tmp_path / "t", m), f


def _conc(p, f, combo):
    return p.verificar_aisc("1a", motor="interno", combos=[combo])[f]


def test_concreto_nao_majora_duas_vezes_a_combinacao_nbr(tmp_path):
    p, f = _pilar(tmp_path, [("ELU", 1.4, None), ("SERV", 1.0, None), ("DUAS", 1.4, False)])
    elu, serv, duas = (_conc(p, f, c) for c in ("ELU", "SERV", "DUAS"))
    assert elu["detalhes"]["gama_f"] == 1.0                                 # 1,4·DEAD num modelo ASD: já majorada
    assert serv["detalhes"]["gama_f"] == 1.4                                # serviço: × 1,4
    assert elu["detalhes"]["N"] == pytest.approx(560e3, rel=1e-3)           # 1,4 × 400 kN — uma vez só
    assert serv["detalhes"]["N"] == pytest.approx(elu["detalhes"]["N"], rel=1e-6)
    assert elu["razao"] == pytest.approx(serv["razao"], rel=1e-6)
    assert duas["detalhes"]["N"] == pytest.approx(1.96 * 400e3, rel=1e-3)   # marcada como serviço: × 1,4 de novo


def test_sapata_usa_a_mesma_marca(tmp_path):
    p, f = _pilar(tmp_path, [("ELU", 1.4, None), ("SERV", 1.0, None)])
    a = p.sap.barras[f]["i"]
    SP.definir(p.sap, a, {"A": 2000, "B": 2000, "h": 600})
    assert SP._majorada(p.sap, "ELU") and not SP._majorada(p.sap, "SERV")
    cs = {}
    for c in ("ELU", "SERV"):
        cs[c] = SP.resultados(p, [p.rodar(c, "1a", "interno")])[0]["caso"]
    assert cs["ELU"]["N"] == pytest.approx(400.0, rel=1e-3)                 # solo: 560 ÷ 1,4 = carga de serviço
    assert cs["SERV"]["N"] == pytest.approx(400.0, rel=1e-3)
    assert cs["ELU"]["fator"] == 1.0 and cs["SERV"]["fator"] == 1.4         # flexão/punção: × 1,4 só no serviço


def test_textos_da_memoria():
    t = CMJ.texto_memoria({"S1": 1.4, "E1": 1.0})
    assert t == ["Combinações de serviço (S1): esforços majorados por γf = 1,40.",
                 "Combinação já majorada (ELU) (E1): esforços usados como saem da análise."]
    from nucleo.memoria_calculo.secao_sapata import _br, texto_majorada
    assert "já majorada" in texto_majorada(1.0, _br) and "γf = 1,40" in texto_majorada(1.4, _br)
    from nucleo import idioma as I
    for cod in ("en", "es"):
        tr = I._ler(cod)
        for s in t + [texto_majorada(1.0, _br), texto_majorada(1.4, _br), "Combinação já majorada (ELU)"]:
            assert tr.t(s) != s, (cod, s)


def test_dialogo_sugere_pelos_fatores_e_grava_a_marca():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from interface.combinacao_ui import DialogoCombinacao
    from interface.dica_campos import conteudo
    m = _m()
    d = DialogoCombinacao(None, m)
    d.ed_nome.setText("K1")
    d.marcar({"DEAD": 1.0, "LIVE": 1.0})
    assert not d.ck_majorada.isChecked()                                    # serviço
    d.marcar({"DEAD": 1.4, "LIVE": 1.4})
    assert d.ck_majorada.isChecked()                                        # acompanha os fatores
    assert conteudo(d.ck_majorada) is not None                              # balão animado ligado
    d.ck_majorada.click()                                                   # o usuário decide: desmarca
    d.marcar({"DEAD": 1.4})
    assert not d.ck_majorada.isChecked()
    d._ok()
    assert d.nome == "K1" and m.combos["K1"]["majorada"] is False
    d2 = DialogoCombinacao(None, m, editando="K1")
    assert not d2.ck_majorada.isChecked()                                   # a marca gravada, não a sugerida
    d2.deleteLater()
    d.deleteLater()


def test_modulo_documenta_a_heuristica():
    doc = CMJ.__doc__
    assert "1,2" in doc and "1,4" in doc and "origem" in doc
    assert Path(CMJ.__file__).read_text(encoding="utf-8").count("\n") <= 400


def test_modelo_parcial_sem_combos_nem_padroes():
    """Regressão: verificação em lote com modelo parcial (SimpleNamespace sem combos/padroes) não quebra."""
    from types import SimpleNamespace
    from nucleo import combos_majoradas as CM
    m = SimpleNamespace(barras={}, secoes={})
    assert CM.informada(m, "C1") is None
    assert CM.gama_f(m, "C1", 1.4) == 1.4
