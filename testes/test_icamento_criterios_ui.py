"""Interface do pacote de içamento "DNV-ST-N001 + AISC 360-16 LRFD (completo)" (21/dez): caixas por verificação +
"Todas" (uma, várias ou todas), corrosão, distância do γc, geometria dos olhais por olhal, tabela dos critérios,
botão da Referência; o painel só mostra o grupo com o pacote; as opções vão com o modelo de içamento; o diálogo de
verificação roda só as marcadas e mostra uma tabela por verificação; textos sem corte."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QLabel

from interface import icamento_criterios_ui as U
from nucleo import icamento as I
from nucleo import icamento_criterios as IC
from testes.test_icamento_painel import _abrir
from testes.test_simulacoes import app, j  # noqa: F401


def test_todas_tristate_e_opcoes(app):  # noqa: F811
    g = U.GrupoCriterios(olhais=["1", "7"])
    assert g.verificacoes() == list(IC.VERIFICACOES) and g.ck_todas.checkState() == Qt.Checked
    sinais = []
    g.mudou.connect(lambda: sinais.append(1))
    g.ck_ver["olhais"].setChecked(False)
    assert g.ck_todas.checkState() == Qt.PartiallyChecked and sinais
    g.ck_todas.setCheckState(Qt.Unchecked)
    g._todas()
    assert g.verificacoes() == [] and g.ck_todas.checkState() == Qt.Unchecked
    g.ck_todas.setCheckState(Qt.Checked)
    g._todas()
    assert g.verificacoes() == list(IC.VERIFICACOES)
    for k in IC.VERIFICACOES:                                  # só uma (separada)
        g.ck_ver[k].setChecked(k == "soldas")
    assert g.verificacoes() == ["soldas"] and g.ck_todas.checkState() == Qt.PartiallyChecked
    g.sp_corr.setValue(2.0)
    g.sp_dist.setValue(750.0)
    op = g.opcoes()
    assert op["corrosao_mm"] == 2.0 and op["distancia_gc"] == 750.0 and op["verificacoes"] == ["soldas"]
    assert set(op["olhais_geo"]) == {"1", "7"}
    assert all(op["olhais_geo"]["1"][c] == p for c, _, _, p in IC.CAMPOS_OLHAL)     # padrões preenchidos
    assert "0,75 m" in g.lb_criterios.text()                       # a tabela dos critérios acompanha as opções


def test_tabela_dos_olhais_guarda_valores_e_recusa_texto(app):  # noqa: F811
    g = U.GrupoCriterios(olhais=["1", "2"])
    t = g.tb_olhais
    assert t.columnCount() == 2 and t.rowCount() == len(IC.CAMPOS_OLHAL)      # um olhal por coluna
    k = next(k for k, c in enumerate(IC.CAMPOS_OLHAL) if not isinstance(c[3], str))
    chave = IC.CAMPOS_OLHAL[k][0]
    t.item(k, 1).setText("33,5")
    assert g.opcoes()["olhais_geo"]["2"][chave] == 33.5
    t.item(k, 1).setText("abc")                                 # inválido: volta o anterior
    assert t.item(k, 1).text() == "33.5" and g.opcoes()["olhais_geo"]["2"][chave] == 33.5
    ks = [k for k, c in enumerate(IC.CAMPOS_OLHAL) if isinstance(c[3], str)]
    for k in ks:                                                # escolha (filete / penetração) é lista
        cb = t.cellWidget(k, 0)
        assert isinstance(cb, QComboBox)
        cb.setCurrentIndex(cb.count() - 1)
        assert g.opcoes()["olhais_geo"]["1"][IC.CAMPOS_OLHAL[k][0]] == cb.currentText()
    g.definir_olhais(["2", "5"])                                # olhal que fica guarda o valor; o novo vem padrão
    assert g.opcoes()["olhais_geo"]["2"][chave] == 33.5 and set(g.opcoes()["olhais_geo"]) == {"2", "5"}
    g2 = U.GrupoCriterios(g.opcoes(), ["2", "5"])               # recarregar as opções gravadas
    assert g2.opcoes() == g.opcoes()


def test_resumo_e_tabelas_do_resultado():
    op = dict(IC.PADRAO, verificacoes=["lingas", "barras"])
    ent = {k: {"titulo": IC.VERIFICACOES[k], "colunas": ["Item", "UF"], "linhas": [["a", 0.5]], "razao_max": 0.5,
               "atende": True, "nota": ""} for k in ("barras", "lingas")}
    res = {"verificacoes": ent, "criterios": IC.criterios_tabela(op), "avisos": [], "razao_max": 0.5,
           "atende": True}                                      # resultado no formato do núcleo (sem rodar)
    tabs = U.tabelas_resultado(res)
    assert [t[0] for t in tabs] == [IC.VERIFICACOES["barras"], IC.VERIFICACOES["lingas"]]   # ordem do pacote
    linhas = U.resumo(res)
    assert all("UF máx" in x for x in linhas if "Içamento (" in x) and linhas[-1].endswith("ATENDE")
    assert IC.PACOTE in U.normas() and U.normas()[:len(I.NORMAS)] == I.NORMAS


def test_painel_mostra_o_grupo_so_com_o_pacote_e_grava_no_modelo(j, tmp_path):  # noqa: F811
    m, P = _abrir(j, tmp_path)
    j._em_segundo_plano = lambda func, fim, *a, **k: fim(func(*a, **k))
    p = j.icamento()
    p.cb_norma.setCurrentText(I.NORMAS[2])
    assert p.criterios.isHidden()                               # outras normas: painel como antes
    p.cb_norma.setCurrentText(IC.PACOTE)
    assert not p.criterios.isHidden()
    assert p.criterios.olhais() == [m.nome_junta(x) for x in j.ic_olhais]       # uma linha por olhal
    j.ic_definir(j.ic_olhais[:3])
    assert p.criterios.tb_olhais.columnCount() == 3
    j.ic_definir(I.olhais_sugeridos(m))
    abertos = []
    j.abrir_referencia = lambda t="": abertos.append(t)
    p.criterios.bt_ref.click()
    assert abertos == [U.TOPICO]
    p.criterios.ck_ver["tracao"].setChecked(False)
    p.criterios.sp_corr.setValue(1.5)
    j.modificado = False
    arq = j.ic_confirmar(gerar=True)
    n = j.proj.sap
    assert arq is not None and I.config(n)["norma"] == IC.PACOTE
    op = IC.opcoes(n)
    assert "tracao" not in op["verificacoes"] and op["corrosao_mm"] == 1.5 and len(op["olhais_geo"]) == 4

    def so_olhais(d):                                           # diálogo de verificação: só uma verificação
        assert d.criterios is not None and d.criterios.sp_corr.value() == 1.5
        for k, ck in d.criterios.ck_ver.items():
            ck.setChecked(k == "olhais")
        d._fim("verificar")
        return d.result() == QDialog.Accepted
    assert j.icamento(so_olhais) == "verificar"
    assert list(j.icamento_res["verificacoes"]) == ["olhais"] and IC.opcoes(n)["verificacoes"] == ["olhais"]
    assert [t[0] for t in j.tabelas_fadiga_icamento()] == [IC.VERIFICACOES["olhais"]]
    j._dlg_tabelas.close()

    def nenhuma(d):
        for ck in d.criterios.ck_ver.values():
            ck.setChecked(False)
        d._fim("verificar")
        assert "ao menos uma" in d.lb_erro.text()
        return False
    assert j.icamento(nenhuma) is None


def test_textos_do_grupo_sem_corte(j, tmp_path):  # noqa: F811
    j.resize(1366, 768)
    j.show()
    _abrir(j, tmp_path)
    p = j.icamento()
    p.cb_norma.setCurrentText(IC.PACOTE)
    QApplication.processEvents()
    g = p.criterios
    for lb in g.findChildren(QLabel):
        if lb.isVisible() and lb.text():
            assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
    assert g.bt_ref.width() >= g.bt_ref.sizeHint().width() - 1
    for sp in (g.sp_corr, g.sp_dist):
        assert sp.isVisible() and sp.width() >= min(sp.minimumSizeHint().width(), 50) - 1
    t = g.tb_olhais
    assert t.height() >= t.horizontalHeader().height() + sum(t.rowHeight(r) for r in range(t.rowCount()))
    vh = t.verticalHeader()                                     # rótulos dos campos inteiros, fixos à esquerda
    assert vh.width() >= vh.sizeHint().width() - 1
    for c in range(t.columnCount()):                            # colunas dos olhais não cortam o valor
        assert t.columnWidth(c) >= t.horizontalHeader().sectionSizeHint(c) - 1


@pytest.mark.parametrize("norma", [IC.PACOTE])
def test_dialogo_antigo_aceita_o_pacote(j, tmp_path, norma):  # noqa: F811
    from interface.icamento_ui import DialogoIcamento
    m, P = _abrir(j, tmp_path)
    d = DialogoIcamento(j, m)
    d.cb_norma.setCurrentText(norma)
    assert d.cb_norma.currentText() == norma and d.cb_local.isEnabled() and d.ler()["norma"] == norma
