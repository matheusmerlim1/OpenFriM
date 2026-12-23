"""Tubo de andaime separado do Membro estrutural (23/dez: "essa informação tem que ficar na aba treliça andaime …
em perfil é tudo relacionado a estrutura metálica, andaime é tudo de andaime, concreto é tudo de concreto"): botão na
aba 3, o mesmo PropertyManager só com a caixa do tubo; a aba 2 sem ela; modelos antigos com tubos abrem iguais."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco as S  # noqa: E402
from testes.test_interface_solidworks import app, j  # noqa: E402,F401  (fixtures)


def _linhas(j, n=2):
    e = S.esboco_do_modelo(j.proj.sap)
    for k in range(n):
        S.nova_linha(e, (k * 2000.0, 0, 0), (k * 2000.0, 0, 3000))
    return j.proj.sap


def test_aba_2_sem_andaime_e_aba_3_com_o_botao(j):
    from PySide6.QtWidgets import QLabel
    _linhas(j)
    assert "Tubo de andaime" in j.cm.paginas["3 Treliça e pau de carga"].botoes
    assert "Tubo de andaime" not in j.cm.paginas["2 Perfil"].botoes
    j.esb.abrir_membro()
    pm = j.esb.pmb
    assert pm.g_andaime.isHidden() and pm.andaime() is None and not pm.sel.isHidden()
    textos = {lb.text() for lb in pm.findChildren(QLabel) if lb.isVisibleTo(pm)}
    assert not textos & {"Tubos na linha", "Diâmetro", "Parede", "Tubo"}
    j.esb.fechar_membro()


def test_botao_cria_os_tubos_como_antes(j):
    m = _linhas(j)
    j.ac_tubo_andaime.trigger()
    pm = j.esb.pmb
    assert j.cm.abas.tabText(j.cm.abas.currentIndex()) == "3 Treliça e pau de carga"
    pm.sp_tubos.setValue(2)
    j.esb._membro_sel([0, 1])
    r = j.esb.aplicar_membro()
    assert len(r["novas"]) == 2 and {b["secao"] for b in m.barras.values()} == {"TUBO 48.3x3.2 x2"}
    j.ac_tubo_andaime.trigger()                                      # alumínio 48,3 × 4,0
    pm = j.esb.pmb
    pm.cb_tubo.setCurrentIndex(1)
    assert pm.andaime() == (1, 48.3, 4.0)
    pm.sp_t.setValue(3.2)                                          # digitado: a lista acompanha
    assert pm.cb_tubo.currentIndex() == 0
    pm.sp_d.setValue(60.3)
    assert pm.cb_tubo.currentText() == "Personalizado"
    j.esb.fechar_membro()


def test_por_coordenadas_esconde_a_caixa(j):
    from interface.esboco import membro_coordenadas as MC
    _linhas(j)
    j.ac_tubo_andaime.trigger()
    pm = j.esb.pmb
    MC.definir_modo(pm, MC.COORD)
    assert pm.g_andaime.isHidden()
    MC.definir_modo(pm, MC.LINHAS)
    assert not pm.g_andaime.isHidden()
    j.esb.fechar_membro()


def test_modelo_antigo_com_tubos_abre_e_edita_no_modo_tubo(j, tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    m = _linhas(j)
    j.ac_tubo_andaime.trigger()
    j.esb.pmb.sp_tubos.setValue(3)
    j.esb._membro_sel([0])
    j.esb.aplicar_membro()
    arq = tmp_path / "t.$2k"
    escrever_s2k(m, str(arq))
    m2 = ler_sap(str(arq))
    (f,) = m2.barras
    s = m2.secoes[m2.barras[f]["secao"]]
    assert m2.barras[f]["secao"] == "TUBO 48.3x3.2 x3" and int(s["Tubos"]) == 3
    j.esb.editar_membro("TUBO 48.3x3.2 x3")
    pm = j.esb.pmb
    assert pm.modo_tubo and pm.andaime() == (3, 48.3, 3.2) and not pm.g_andaime.isHidden()
    j.esb.fechar_membro()


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_sem_texto_cortado(j, tema):
    from PySide6.QtWidgets import QApplication, QLabel
    antes = j.tema
    j.definir_tema(tema)
    try:
        j.resize(1366, 768)
        j.show()
        _linhas(j)
        j.ac_tubo_andaime.trigger()
        QApplication.processEvents()
        pm = j.esb.pmb
        for lb in pm.findChildren(QLabel):
            if lb.isVisible() and lb.text():
                assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
        assert pm.cb_tubo.width() >= pm.cb_tubo.fontMetrics().horizontalAdvance(pm.cb_tubo.currentText())
        bt = j.cm.paginas["3 Treliça e pau de carga"].botoes["Tubo de andaime"]
        assert bt.minimumSizeHint().width() >= bt.fontMetrics().horizontalAdvance("andaime")
        j.esb.fechar_membro()
    finally:
        j.definir_tema(antes)


def test_cena_e_traducoes():
    from interface.dica_cenas import tem_cena
    from nucleo import idioma as I
    assert tem_cena("tubo_andaime")
    for cod in ("en", "es"):
        t = I._ler(cod)
        for s in ("Tubo de andaime", "Tubos na linha", "Ø48,3 × 3,2 — aço (EN 12811-1 4.2.1.2)",
                  "Ø48,3 × 4,0 — alumínio (EN 12811-1 4.2.2.1)",
                  "Tubos soltos de andaime de tubo e abraçadeira; Personalizado = Ø e parede abaixo"):
            assert t.t(s) != s, (cod, s)
    assert I._ler("en").t("Personalizado") == "Custom"
