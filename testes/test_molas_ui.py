"""Mola de extremidade de barra digitada pela interface (18/dez): caixa "Liberações e molas" da aba Barras, unidade
do sistema escolhido (kN·m/rad, kN/m… → N·mm/rad, N/mm), coluna na tabela, painel da barra selecionada, símbolo na
vista distinto da rótula, desfazer/refazer, ida e volta no .$2k e a mensagem dos motores sem mola (sugere OpenSees)."""
from __future__ import annotations

import pytest

from nucleo import molas_unidades as MU
from nucleo.grafico import OpcoesGrafico, SISTEMAS
from testes.test_simulacoes import app, j  # noqa: F401


# ---- núcleo: unidades ---------------------------------------------------------------------------------------------
def _opc(sistema: str) -> OpcoesGrafico:
    return OpcoesGrafico().com_sistema(sistema)


@pytest.mark.parametrize("sistema, giro, k_giro, transl, k_transl", [
    ("kN, kN·m, mm, MPa", "kN·m/rad", 1e6, "kN/mm", 1e3),
    ("N, mm, MPa", "N·mm/rad", 1.0, "N/mm", 1.0),
    ("kN, m", "kN·m/rad", 1e6, "kN/m", 1.0),
    ("kgf, cm", "kgf·cm/rad", 9.80665 * 10, "kgf/cm", 9.80665 / 10),
])
def test_unidade_e_fator(sistema, giro, k_giro, transl, k_transl):
    """1 unidade da tela = k_giro N·mm/rad (giro) e k_transl N/mm (translação)."""
    o = _opc(sistema)
    assert MU.unidade("M3I", o) == giro and MU.unidade("TJ", o) == giro
    assert MU.unidade("PI", o) == transl and MU.unidade("V2J", o) == transl
    assert MU.da_tela(1.0, "M2J", o) == pytest.approx(k_giro)
    assert MU.da_tela(1.0, "V3I", o) == pytest.approx(k_transl)
    for lib in ("M3I", "PJ"):                                     # ida e volta
        assert MU.para_tela(MU.da_tela(123.4, lib, o), lib, o) == pytest.approx(123.4)


def test_todos_os_sistemas_convertem():
    for s in SISTEMAS:
        o = _opc(s)
        for lib in ("PI", "V2I", "V3I", "TI", "M2I", "M3I"):
            assert MU.para_tela(MU.da_tela(7.0, lib, o), lib, o) == pytest.approx(7.0)


def test_negativa_e_erro_e_texto_da_barra():
    with pytest.raises(ValueError, match="negativa"):
        MU.da_tela(-1, "M3I")
    b = {"rel_i": ("M3I",), "rel_j": ("M2J",), "mola": {"M3I": 2.5e9}}
    assert MU.texto_barra(b, _opc("kN, m")) == "M3I k=2500 kN·m/rad; M2J livre"
    assert MU.texto_barra({"rel_i": (), "rel_j": ()}) == "—"


def test_motores_sem_mola_sugerem_opensees():
    """Code_Aster e PyNite sem a mola sugerem o OpenSees; o solver interno a tem desde a erros-16."""
    from nucleo import motor_code_aster as CA, motor_pynite as PN
    from nucleo.solver import resolver_1a_ordem
    from testes.test_molas_extremidade import _viga
    from nucleo.modelo import Ligacao
    assert abs(resolver_1a_ordem(_viga(Ligacao(kz=1e9))).reacoes[0, 5]) > 0    # o interno tem a mola (erros-16)
    with pytest.raises(ValueError, match="OpenSees"):
        CA.comandos(_viga(Ligacao(kz=1e9)), "1a")
    if PN.disponivel():
        with pytest.raises(ValueError, match="OpenSees"):
            PN.montar(_viga(Ligacao(kz=1e9)))


# ---- interface ----------------------------------------------------------------------------------------------------
@pytest.fixture
def viga(j):  # noqa: F811
    j.novo("viga")
    j.escolher_unidades("kN, m")
    while j.editor._pendentes:                                     # abas que ficaram para depois, já preenchidas
        j.editor._pendentes.popitem()[1]()
    f = sorted(j.proj.sap.barras)[0]
    j.selecionar(f)
    yield j, f
    j.escolher_unidades(next(iter(SISTEMAS)))                     # as unidades ficam gravadas: volta ao padrão


def _digitar(cx, lib: str, k: str):
    cx.ck[lib].setChecked(True)
    cx.ed[lib].setText(k)


def test_mola_digitada_vai_para_o_modelo_tabela_e_painel(viga):
    jan, f = viga
    cx = jan.editor.cx_molas
    assert cx.lb_un["M3"].text() == "kN·m/rad" and cx.lb_un["P"].text() == "kN/m"
    _digitar(cx, "M3I", "2500")                                   # 2 500 kN·m/rad
    _digitar(cx, "M2J", "")                                       # liberado sem mola = rótula
    _digitar(cx, "PJ", "12,5")                                    # 12,5 kN/m
    assert jan.editor.aplicar_molas([f]) == 1
    b = jan.proj.sap.barras[f]
    assert b["rel_i"] == ("M3I",) and set(b["rel_j"]) == {"PJ", "M2J"}
    assert b["mola"] == pytest.approx({"M3I": 2.5e9, "PJ": 12.5})
    i = next(i for i in range(jan.editor.t_barras.rowCount()) if jan.editor.t_barras.texto(i, 0) == str(f))
    col = jan.editor.t_barras.texto(i, 8)
    assert "M3I k=2500 kN·m/rad" in col and "M2J livre" in col and "PJ k=12,5 kN/m" in col
    jan.selecionar(f)
    assert "Liberações: M3I k=2500 kN·m/rad" in jan.lb_barra.text()


def test_unidade_da_tela_muda_e_o_valor_acompanha(viga):
    jan, f = viga
    cx = jan.editor.cx_molas
    _digitar(cx, "M3I", "2500")
    jan.editor.aplicar_molas([f])
    jan.escolher_unidades("N, mm, MPa")
    assert cx.lb_un["M3"].text() == "N·mm/rad"
    assert cx.ed["M3I"].text() == "2500000000"
    cx.ed["M3I"].setText("1e9")                                   # digitado em N·mm/rad
    jan.editor.aplicar_molas([f])
    assert jan.proj.sap.barras[f]["mola"]["M3I"] == pytest.approx(1e9)


def test_desfazer_e_refazer_a_mola(viga):
    jan, f = viga
    _digitar(jan.editor.cx_molas, "M3J", "800")
    jan.editor.aplicar_molas([f])
    assert jan.proj.sap.barras[f]["mola"] == {"M3J": pytest.approx(8e8)}
    assert jan.desfazer()
    assert "mola" not in jan.proj.sap.barras[f] and not jan.proj.sap.barras[f]["rel_j"]
    assert jan.refazer()
    assert jan.proj.sap.barras[f]["mola"] == {"M3J": pytest.approx(8e8)}


def test_valor_invalido_nao_grava(viga, monkeypatch):
    jan, f = viga
    erros = []
    monkeypatch.setattr(jan.editor, "_erro", lambda e: erros.append(str(e)))
    _digitar(jan.editor.cx_molas, "M3I", "abc")
    assert jan.editor.aplicar_molas([f]) == 0 and erros and "M3I" in erros[0]
    _digitar(jan.editor.cx_molas, "M3I", "-5")
    assert jan.editor.aplicar_molas([f]) == 0 and "negativa" in erros[-1]
    assert "mola" not in jan.proj.sap.barras[f]


def test_ida_e_volta_s2k_da_mola_digitada(viga, tmp_path):
    from nucleo.conversor_sap import ler_sap
    jan, f = viga
    _digitar(jan.editor.cx_molas, "M3I", "2500")
    _digitar(jan.editor.cx_molas, "V2J", "40")                      # 40 kN/m = 40 N/mm
    jan.editor.aplicar_molas([f])
    arq = jan.proj.salvar(tmp_path / "molas.$2k")
    b = ler_sap(arq).barras[f]
    assert b["mola"] == pytest.approx({"M3I": 2.5e9, "V2J": 40.0})
    assert b["rel_i"] == ("M3I",) and b["rel_j"] == ("V2J",)


def test_simbolo_da_mola_e_distinto_da_rotula(viga, monkeypatch):
    from interface.janela import simbolos_molas as SM
    jan, f = viga
    m = jan.proj.sap
    _digitar(jan.editor.cx_molas, "M3I", "2500")                    # I: mola
    _digitar(jan.editor.cx_molas, "M3J", "")                        # J: rótula
    jan.editor.aplicar_molas([f])
    rot, zig, ks = SM.geometria(m, jan._tam())
    assert len(rot) == 1 and len(zig) == 1 and len(ks) == 1
    pi, pj = m.juntas[m.barras[f]["i"]], m.juntas[m.barras[f]["j"]]
    import numpy as np
    assert np.linalg.norm(zig[0][0] - pi) < np.linalg.norm(zig[0][0] - pj)   # zigue-zague na ponta I
    assert np.linalg.norm(rot[0] - pj) < np.linalg.norm(rot[0] - pi)         # rótula na ponta J
    feitos, orig = [], SM.desenhar_liberacoes
    monkeypatch.setattr(SM, "desenhar_liberacoes", lambda jj, pl: feitos.append(orig(jj, pl)) or feitos[-1])
    jan.ck_apoios.setChecked(True)
    jan.cb_vista.setCurrentText("Modelo (seções)")
    jan.desenhar()
    assert feitos and feitos[-1] == (1, 1)                        # 1 rótula, 1 mola na vista
    sobre = jan.vista._ofm_sobre                                    # na camada de cima (aparece sobre os perfis 3D)
    assert sobre.GetViewProps().GetNumberOfItems() >= 2


def test_rotula_pelo_combo_mantem_a_mola_e_desfaz(viga):
    jan, f = viga
    _digitar(jan.editor.cx_molas, "M3I", "2500")
    _digitar(jan.editor.cx_molas, "M2I", "")
    jan.editor.aplicar_molas([f])
    jan.editor._marco_desfazer()
    jan.editor._definir_campo_barra(f, "rel_j", "M2 + M3 (rótula)") and jan.editor._editou()         # combo "Rótula fim": a mola de I fica
    b = jan.proj.sap.barras[f]
    assert b["rel_j"] == ("M2J", "M3J") and b["mola"] == {"M3I": pytest.approx(2.5e9)}
    assert jan.desfazer()
    assert jan.proj.sap.barras[f]["rel_j"] == ()


def test_textos_da_caixa_de_molas_nao_cortam(viga):
    """Rótulos, unidades e campos da caixa cabem inteiros (fontes reais, conftest) e ela não alarga o painel de
    edição Barras (à esquerda desde 22/dez)."""
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QApplication, QGroupBox, QLabel
    jan, f = viga
    jan.resize(1400, 800)
    jan.show()
    ed = jan.editor
    ed.editar("Barras", ("barras", [f]))
    _digitar(ed.cx_molas, "M3I", "2500")
    ed.aplicar_molas([f])
    QApplication.processEvents()
    cx = ed.cx_molas
    for lb in cx.findChildren(QLabel):
        if lb.isVisible() and lb.text() and not lb.wordWrap():
            assert lb.width() >= lb.minimumSizeHint().width(), lb.text()
    for e in cx.ed.values():
        assert e.width() >= QFontMetrics(e.font()).horizontalAdvance("livre (0)") + 8
    nova = next(g for g in ed.forms["Barras"].findChildren(QGroupBox) if g.title().startswith("Nova barra"))
    assert cx.minimumSizeHint().width() <= max(nova.minimumSizeHint().width(), 340)     # painel esquerdo estreito


def test_rotulas_em_excesso_nao_cobrem_o_modelo(monkeypatch):
    """Andaime: centenas de pontas rotuladas (abraçadeiras) não viram bolinhas sobre o modelo; a mola continua."""
    import numpy as np
    from interface.janela import simbolos_molas as SM
    rot = [np.zeros(3)] * (SM.MAX_ROTULAS + 1)
    zig = [np.zeros((SM.DENTES + 3, 3))]
    monkeypatch.setattr(SM, "geometria", lambda m, tam: (rot, zig, [np.zeros(3)]))
    feitos = []

    class _J:
        proj = type("P", (), {"sap": None})()

        def _tam(self):
            return 1000.0

        def _por_cima(self, pl, at):
            feitos.append(at)

        def _rotulos(self, pl, pts, txt, cor=None):
            pass

    class _PL:
        def add_mesh(self, malha, **kw):
            return kw.get("name")

    assert SM.desenhar_liberacoes(_J(), _PL()) == (0, 1)
    assert feitos == ["liberacoes_molas"]
