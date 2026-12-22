"""Cargas pré-estabelecidas — janela (pedido de 22/dez): busca na árvore, cartão do item, contas na tela, aplicar
pelos números (sem a janela principal) e pela vista (painel Cargas preenchido, padrão novo com o tipo), favoritos e
Meus itens gravados na configuração, balão animado em todo rótulo, traduções, animações que terminam na hora nos
testes, botão da faixa e textos sem corte no tema claro e no escuro."""
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QFontMetrics, QTextDocument
from PySide6.QtWidgets import QApplication, QFormLayout, QLabel

from interface import cargas_pre_anim as A
from interface.cargas_pre_ui import DialogoCargasPre
from interface.dicas_campos_cargas_pre import DICAS_CARGAS_PRE
from interface.dicas_campos_textos import dica
from nucleo import cargas_pre as CP
from nucleo import modelador as M
from testes.test_interface_solidworks import app, j  # noqa: F401


@pytest.fixture(autouse=True)
def _sem_tempo():
    A.INSTANTANEO = True                          # animações terminam na hora (testes não dependem do tempo)
    yield
    A.INSTANTANEO = False


class _Proj:
    def __init__(self, m):
        self.sap = m


class _J:
    """Janela principal mínima: só o modelo e o log (aplicar pelos números não precisa da vista)."""

    def __init__(self, m):
        self.proj, self.logs = _Proj(m), []

    def log(self, t):
        self.logs.append(t)


def _modelo():
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, y, 3000) for x, y in ((0, 0), (4000, 0), (4000, 2000), (0, 2000))]
    fs = [M.adicionar_barra(m, n[k], n[(k + 1) % 4], "T48") for k in range(4)]
    return m, n, fs


def _definir(cb, dado):
    cb.setCurrentIndex(cb.findData(dado))


def test_busca_filtra_e_cartao_mostra_fonte(app):  # noqa: F811
    d = DialogoCargasPre(_J(_modelo()[0]))
    assert d.arvore.isAnimated() is False                     # INSTANTANEO: árvore sem animação
    d.ed_busca.setText("concreto armado")
    folhas = [it.data(0, 0x0100) for it in d._folhas()]
    assert folhas == ["pe-concreto-armado"] and "1 de" in d.lb_total.text()
    d.selecionar("pe-concreto-armado")
    assert "NBR 8800" in d.lb_fonte.text() and "4.5.3.1" in d.lb_fonte.text() and not d.lb_tipico.isVisibleTo(d)
    assert d.cartao.graphicsEffect() is None                   # fade terminou (nada parado)
    d.ed_busca.setText("")
    d.selecionar("uso-escritorio")
    assert d.lb_tipico.isVisibleTo(d) and CP.TIPICO in d.lb_fonte.text()
    assert d.cb_padrao.currentText() == "LIVE"
    d.selecionar("pe-aco")
    assert d.cb_padrao.currentText() == "DEAD" and d.form.isRowVisible(d.sp_esp)


def test_contas_na_tela_e_campos_por_alvo(app):  # noqa: F811
    d = DialogoCargasPre(_J(_modelo()[0]))
    d.selecionar("cn-n0279-plataforma")
    d.sp_larg.setValue(1.5)
    assert d.calcular()["valor"] == pytest.approx(3.75) and "3,75 kN/m" in d.lb_memo.text()
    _definir(d.cb_alvo, "nos")
    assert d.form.isRowVisible(d.sp_area) and not d.form.isRowVisible(d.sp_larg)
    d.sp_area.setValue(4.0)
    assert d.calcular() == {"valor": pytest.approx(10.0), "unidade": "kN", "alvo": "nos", "memo": d.calcular()["memo"]}
    d.selecionar("pe-argamassa")
    _definir(d.cb_alvo, "areas")
    d.sp_esp.setValue(0.05)
    assert d.calcular()["valor"] == pytest.approx(1.05)
    d.selecionar("gc-14718-coletivo-alto")                     # kN/m não vai para área: o alvo vira barras
    assert d.cb_alvo.currentData() == "barras" and d.cb_dir.currentData() == "X"
    d.selecionar("vento-nbr6123")
    assert d.gr_vento.isVisibleTo(d) and not d.form.isRowVisible(d.sp_valor)
    d.sp_v0.setValue(35.0)
    d.sp_cp.setValue(0.8)
    _definir(d.cb_alvo, "areas")
    assert d.calcular()["valor"] == pytest.approx(0.8 * 0.613 * 34.3 ** 2 / 1e3, rel=1e-6)
    assert d.cb_padrao.currentText() == "WIND"


def test_aplicar_pelos_numeros_e_aviso(app):  # noqa: F811
    m, n, fs = _modelo()
    jj = _J(m)
    d = DialogoCargasPre(jj)
    d.selecionar("cn-n0279-plataforma")
    _definir(d.cb_escolher, "numeros")
    d.ed_ids.setText(f"{fs[0]}-{fs[1]}")
    d.sp_larg.setValue(2.0)
    assert d.aplicar()
    p = m.padroes["LIVE"]
    assert p.tipo == "Live" and [c.barra for c in p.barras] == fs[:2] and p.barras[0].trechos[0][2] == 5.0
    assert "N-0279" in jj.logs[-1] and d.findChildren(A.Toast)
    erros = []
    d.erro_hook = erros.append
    d.ed_ids.setText("abc")
    assert not d.aplicar() and "não é número" in erros[-1]
    _definir(d.cb_alvo, "nos")
    d.ed_ids.setText(str(n[0]))
    d.sp_area.setValue(3.0)
    assert d.aplicar() and m.padroes["LIVE"].nos[0][1][2] == pytest.approx(-7500.0)


def test_favoritos_e_meus_itens_ficam_na_configuracao(app, tmp_path):  # noqa: F811
    cfg = QSettings(str(tmp_path / "c.ini"), QSettings.IniFormat)
    d = DialogoCargasPre(_J(_modelo()[0]), cfg)
    d.selecionar("pe-aco")
    d.alternar_favorito()
    top = d.arvore.topLevelItem(0)
    assert top.text(0) == "★ Favoritos" and top.child(0).data(0, 0x0100) == "pe-aco"
    d.selecionar("cn-n0279-plataforma")
    d.sp_valor.setValue(3.2)
    novo = d.salvar_meu("Plataforma da casa de bombas")
    assert novo.valor == 3.2 and novo.unidade == "kN/m²" and d.item_atual().id == novo.id
    d2 = DialogoCargasPre(_J(_modelo()[0]), QSettings(str(tmp_path / "c.ini"), QSettings.IniFormat))
    assert d2.favoritos() == ["pe-aco"] and [i.titulo for i in d2.meus()] == ["Plataforma da casa de bombas"]
    assert d2.selecionar(novo.id) and d2.bt_remover.isVisibleTo(d2)
    assert d2.remover_meu() and d2.meus() == []


def test_todo_rotulo_tem_balao_animado_e_traducao(app):  # noqa: F811
    d = DialogoCargasPre(_J(_modelo()[0]))
    rotulos = []
    for f in d.findChildren(QFormLayout):
        for r in range(f.rowCount()):
            it = f.itemAt(r, QFormLayout.LabelRole)
            if it is not None and isinstance(it.widget(), QLabel):
                rotulos.append(it.widget())
    assert len(rotulos) >= 17
    for lb in rotulos:
        assert dica(lb.text()) is not None and getattr(lb, "_ofm_dica", None) is lb, lb.text()
    from interface.dica_campo_anim import TIPOS
    from nucleo import idioma as I
    import json
    from pathlib import Path
    for cod in ("en", "es"):
        tr = I._ler(cod)
        exato = json.loads((Path(I.__file__).parent / f"{cod}_interface_15.json").read_text(encoding="utf-8"))["exato"]
        for rot, (anim, txt) in DICAS_CARGAS_PRE.items():
            assert anim in TIPOS and tr.t(txt) != txt and (tr.t(rot) != rot or rot in exato), (cod, rot)
        for txt in [*CP.CATEGORIAS, *{i.sub for i in CP.CATALOGO}, *{i.titulo for i in CP.CATALOGO}]:
            assert tr.t(txt) != txt or txt in exato, (cod, txt)


def test_animacao_respeita_a_chave_geral(app, tmp_path):  # noqa: F811
    A.INSTANTANEO = False
    cfg = QSettings(str(tmp_path / "a.ini"), QSettings.IniFormat)
    assert A.ligadas(cfg)
    cfg.setValue(A.CHAVE, False)
    assert not A.ligadas(cfg)
    d = DialogoCargasPre(_J(_modelo()[0]), cfg)
    assert not d.arvore.isAnimated() and A.aparecer(d.cartao, "cartao", cfg) is None
    cfg.setValue(A.CHAVE, True)
    a = A.aparecer(d.cartao, "cartao", cfg)
    assert a is not None and d.cartao.graphicsEffect() is not None and 150 <= a.duration() <= 250
    A.terminar(d.cartao)
    assert d.cartao.graphicsEffect() is None


def test_botao_da_faixa_e_aplicar_pela_vista(j):  # noqa: F811
    from interface.janela.cargas_concreto_ribbon import botoes_cargas_concreto

    class _Painel:
        def __init__(self):
            self.acoes = []

        def grande(self, a, menu=None):
            self.acoes.append(a)

    p = _Painel()
    ac = botoes_cargas_concreto(j, p, j._cmd)
    assert p.acoes == [ac] and ac.text() == "Cargas pré-estabelecidas"
    m = j.proj.sap
    n = [M.adicionar_no(m, x, 0, 3000) for x in (0, 4000)]
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    f = M.adicionar_barra(m, n[0], n[1], "T48")
    ac.trigger()
    d = j._dlg_cargas_pre
    assert d.isVisible()
    d.selecionar("cn-n0279-escada")
    d.sp_larg.setValue(0.6)
    assert d.aplicar() and j.cc_tipo == "dist" and not d.isVisible()
    v = j.pcc.valores()
    assert v["valor"] == pytest.approx(1.5) and v["padrao"] == "LIVE" and v["direcao"] == "Gravity"
    j.cc_definir_selecao([f])
    j.pcc.ok.emit()                                           # ✓ do painel: aplica e o padrão novo ganha o tipo
    assert m.padroes["LIVE"].tipo == "Live" and m.padroes["LIVE"].barras[0].trechos[0][2] == pytest.approx(1.5)


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_textos_sem_corte_nos_dois_temas(app, tema):  # noqa: F811
    from interface import tema as T
    T.aplicar_qt(app, tema)
    try:
        d = DialogoCargasPre(_J(_modelo()[0]))
        d.resize(760, 700)
        d.show()
        vistos = 0
        for iid in ("pe-concreto-leve", "uso-deposito", "cn-dnv-c101-a", "vento-nbr6123", "gc-14718-privativo"):
            d.selecionar(iid)
            QApplication.processEvents()
            for w in d.findChildren(QLabel):
                if w.text() and w.isVisible() and w.wordWrap():
                    vistos += 1
                    doc = QTextDocument()
                    doc.setHtml(w.text())
                    alto = QFontMetrics(w.font()).boundingRect(0, 0, w.width(), 10000, 0x1000, doc.toPlainText())
                    assert alto.height() <= w.height() + 2, (tema, iid, w.text())
        assert vistos >= 40
        d.close()
    finally:
        T.aplicar_qt(app, "claro")
