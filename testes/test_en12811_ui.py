"""Diálogo "Cargas EN 12811-1" (pedido de 16/dez): botão na aba 3 (era a 5), campos com dica, cria padrões EN_ e
combinações ENU/ENK, põe a análise em 2ª ordem, não corta texto e erro de entrada não mexe no modelo."""
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QLabel, QMessageBox, QPushButton

from interface import en12811_ui as U
from nucleo import esboco as S
from nucleo import modelador as M
from nucleo import trelica3d as T3
from testes.test_chapas import app, j  # noqa: F401

RET = [(0, 0, 0), (5000, 0, 0), (5000, 1200, 0), (0, 1200, 0)]


def _andaime(j):
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    for k in range(4):
        S.nova_linha(e, RET[k], RET[(k + 1) % 4])
    T3.nova(m, "andaime", [e["linhas"][0]["id"]], altura=4000.0, afastados=False)
    j.editor.recarregar()
    j._modelo_mudou()
    return m


def test_botao_e_dialogo_criam_padroes_e_combinacoes(j, monkeypatch):
    assert "Cargas EN 12811-1" in j.cm.paginas["3 Treliça e pau de carga"].botoes   # aba 3 (23/dez)
    avisos = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: avisos.append(a[2]))
    assert U.abrir(j, lambda d: True) is None and "Andaime" in avisos[0]   # sem andaime: avisa
    m = _andaime(j)
    no = next(iter(m.juntas))

    def preencher(d):
        assert d.cb_classe.currentData() == 3 and d.ls_niveis.count() == 3
        assert d.cb_classe.toolTip() and d.sp_q50.toolTip() and d.sp_cs.toolTip() and d.ck_motor.toolTip()
        d.cb_classe.setCurrentIndex(d.cb_classe.findData(4))
        assert "q2 = 5" in d.lb_classe.text() and d.ck_q2.isEnabled()
        d.sp_q50.setValue(0.8)
        d.sp_fator.setValue(0.7)
        d.sp_phi.setValue(1.0)
        next(b for b in d.findChildren(QPushButton) if b.text() == "Da Figura 6").click()
        assert abs(d.sp_cs.value() - 0.25) < 1e-9
        d.gb_icar.setChecked(True)
        d.ed_no.setText(m.nome_junta(no))
        d.sp_peso.setValue(5.0)
        return True
    res = U.abrir(j, preencher)
    assert res and res.combos and "EN_ICAR" in m.padroes and "EN_Q2_N1" in m.padroes
    assert abs(sum(F[2] for _, F in m.padroes["EN_ICAR"].nos) + 6000.0) < 1e-6       # 5 kN × 1,2
    assert j.cb_analise.currentData() == "2a"
    assert any(c.startswith("ENU") for c in m.combos) and any(c.startswith("ENK") for c in m.combos)
    assert j.cb_combo.findText(next(iter(res.combos))) >= 0                          # já na lista de combinações


def test_erro_de_entrada_nao_muda_o_modelo(j, monkeypatch):
    m = _andaime(j)
    erros = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: erros.append(a[2]))

    def preencher(d):
        d.gb_icar.setChecked(True)
        d.ed_no.setText("nao-existe")
        return True
    pads = set(m.padroes)
    assert U.abrir(j, preencher) is None and "não existe" in erros[0]
    assert set(m.padroes) == pads and not m.combos


def test_dialogo_sem_texto_cortado(j):
    _andaime(j)
    d = U.DialogoEN12811(j, j.proj.sap)
    d.show()
    QApplication.processEvents()
    for w in d.findChildren(QLabel) + d.findChildren(QCheckBox):
        if w.text() and w.isVisible():
            fm = QFontMetrics(w.font())
            if isinstance(w, QLabel) and w.wordWrap():
                assert fm.boundingRect(0, 0, w.width(), 10000, 0x1000, w.text()).height() <= w.height() + 1, w.text()
            else:
                assert fm.horizontalAdvance(w.text()) <= w.width() + (0 if isinstance(w, QLabel) else 4), w.text()
    for cb in d.findChildren(QComboBox):
        for i in range(cb.count()):
            assert QFontMetrics(cb.font()).horizontalAdvance(cb.itemText(i)) + 30 <= cb.width(), cb.itemText(i)
    d.close()


def test_abracadeiras_pela_janela_usam_segunda_ordem(j, monkeypatch):
    from nucleo import en12811_combos as EC
    m = _andaime(j)
    M.definir_combinacao(m, "W", [("DEAD", 1.0)])
    EC.gerar(m, T3.lista(S.esboco_do_modelo(m))[0], EC.Opcoes(niveis=[2]))
    j._modelo_mudou()
    j._em_segundo_plano = lambda func, fim, *a, **k: fim(func(*a, **k))
    logs = []
    monkeypatch.setattr(j, "log", lambda t: logs.append(t))

    def escolher(d):
        d.marcar(["ENU01"])
        return True
    j.abracadeiras(escolher)
    assert ("ENU01", "2a") in j.proj.rodadas and any("2ª ordem" in t for t in logs)


def test_dialogo_com_tubos_soltos_do_solidworks(j):
    """Sem feature Andaime, os tubos soltos (importados) aparecem como andaime no diálogo e geram as combinações."""
    from nucleo import en12811_soltos as SO
    from testes.test_en12811_soltos import _importado
    j.proj.sap = _importado()
    j.editor.recarregar()
    j._modelo_mudou()

    def preencher(d):
        assert d.cb_andaime.currentData() == SO.NOME and d.ls_niveis.count() == 2
        return True
    res = U.abrir(j, preencher)
    assert res and any(k.startswith("ENK") for k in res.combos)
