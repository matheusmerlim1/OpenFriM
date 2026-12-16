"""Pedido de 16/dez: "permita dar um duplo clique nos textos aqui e editar o que está escrito" — o título no alto da
vista 3D. Duplo clique abre o campo; Enter grava (vale no Print, nas figuras e no relatório); Esc cancela; vazio ou
botão direito › Voltar ao título automático; duplo clique fora do título continua como antes."""
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from testes.test_abracadeiras import _contrav
from testes.test_simulacoes import app, j  # noqa: F401


class _Duplo:
    """Evento do VTK: posição e nº de repetições (1 = duplo clique)."""

    def __init__(self, x, y, rep=1):
        self.xy, self.rep = (int(round(x)), int(round(y))), rep

    def GetEventPosition(self):
        return self.xy

    def GetRepeatCount(self):
        return self.rep


def _aberto(j, tmp_path):
    p, _ = _contrav(tmp_path)
    p.salvar(tmp_path / "c.$2k")
    j.abrir(str(tmp_path / "c.$2k"))
    j.vista.ren_win.SetSize(1000, 700)
    j.desenhar()
    bb = j._caixa_titulo()
    assert bb is not None and j._cab_atual
    return ((bb[0] + bb[1]) / 2, (bb[2] + bb[3]) / 2)


def _editar(j, xy, texto=None, tecla=Qt.Key_Return):
    j._clique_tela(_Duplo(*xy), None)
    ed = j.ed_titulo
    assert not ed.isHidden()
    if texto is not None:
        ed.setText(texto)
    QTest.keyClick(ed, tecla)
    return ed


def test_duplo_clique_no_titulo_edita_e_vale_no_print_e_relatorio(j, tmp_path):
    xy = _aberto(j, tmp_path)
    auto = j._cab_atual
    j._clique_tela(_Duplo(*xy), None)
    ed = j.ed_titulo
    assert not ed.isHidden() and ed.text() == auto and ed.selectedText() == auto      # texto atual, todo selecionado
    assert ed.width() >= min(ed.fontMetrics().horizontalAdvance(auto) + 20, j.vista.width() - ed.x() - 8)  # não corta
    ed.setText("Pórtico do andaime — modelo")
    QTest.keyClick(ed, Qt.Key_Return)
    assert ed.isHidden()
    assert j._cab_atual == "Pórtico do andaime — modelo" and j.titulo_personalizado() == "Pórtico do andaime — modelo"
    assert j.titulos_figura()[0] == "Pórtico do andaime — modelo"                  # Print da janela / figura
    arq = j.salvar_figura(str(tmp_path / "f.png"), tamanho=(400, 300))
    assert arq and j._cab_fig == "Pórtico do andaime — modelo"
    j.imagem_analise(tmp_path / "r.png", j.cb_combo.currentText(), j.cb_vista.currentText(), tamanho=(400, 300),
                     limpa=True)                                                   # relatório / PowerPoint
    assert j.ultima_imagem["cab"] == "Pórtico do andaime — modelo"


def test_esc_cancela_e_vazio_volta_ao_automatico(j, tmp_path):
    xy = _aberto(j, tmp_path)
    auto = j._cab_atual
    _editar(j, xy, "não grava", Qt.Key_Escape)
    assert j._cab_atual == auto and j.titulo_personalizado() is None
    _editar(j, xy, "Meu título")
    assert j._cab_atual == "Meu título"
    _editar(j, _centro(j), "")
    assert j._cab_atual == auto and j.titulo_personalizado() is None


def _centro(j):
    bb = j._caixa_titulo()
    return (bb[0] + bb[1]) / 2, (bb[2] + bb[3]) / 2


def test_menu_do_botao_direito_volta_ao_automatico(j, tmp_path):
    xy = _aberto(j, tmp_path)
    auto = j._cab_atual
    m = j.menu_titulo()
    textos = {a.text(): a for a in m.actions()}
    assert "Editar título…" in textos and not textos["Voltar ao título automático"].isEnabled()
    _editar(j, xy, "Outro")
    m = j.menu_titulo()
    a = next(a for a in m.actions() if a.text() == "Voltar ao título automático")
    assert a.isEnabled()
    a.trigger()
    assert j._cab_atual == auto
    assert j.direito_no_titulo(*_centro(j)) and not j.direito_no_titulo(500, 300)


def test_titulo_por_vista_e_por_modelo(j, tmp_path):
    xy = _aberto(j, tmp_path)
    vista0 = j.cb_vista.currentText()
    _editar(j, xy, "Título do modelo")
    outra = next(j.cb_vista.itemText(i) for i in range(j.cb_vista.count()) if j.cb_vista.itemText(i) != vista0)
    j.cb_vista.setCurrentText(outra)
    j.desenhar()
    assert j._cab_atual != "Título do modelo"                                     # outra vista: automático
    j.cb_vista.setCurrentText(vista0)
    j.desenhar()
    assert j._cab_atual == "Título do modelo"                                     # volta: o do usuário
    from nucleo.projeto import Projeto
    j._carregar(Projeto.novo(tmp_path / "outro"))                                 # outro modelo: sem o título
    j.desenhar()                                                                  # (o título fica no modelo dele)
    assert j._cab_atual != "Título do modelo"


def test_titulo_que_cita_a_combinacao_vale_so_nela():
    """Chave do título: a combinação só entra quando o automático a cita ("Cargas — DEAD")."""
    from interface.janela.titulo_vista import TituloVistaMixin

    class _Cb:
        def __init__(self, t):
            self.t = t

        def currentText(self):
            return self.t
    o = TituloVistaMixin()
    o.cb_vista, o.cb_combo = _Cb("Cargas"), _Cb("DEAD")
    assert o._chave_titulo("Cargas — DEAD") == ("Cargas", "DEAD")
    assert o._chave_titulo("Modelo — cor por perfil") == ("Cargas", "")


def test_duplo_clique_fora_do_titulo_continua_igual(j, tmp_path):
    _aberto(j, tmp_path)
    chamados = []
    j.clique_abracadeira = lambda *a: chamados.append(a) or False
    j.abrac_modo = "ponto"
    assert not j.clique_titulo(_Duplo(500, 300))
    j._clique_tela(_Duplo(500, 300), None)                     # segue o caminho de sempre (aqui: abraçadeira/ponto)
    assert chamados and (getattr(j, "ed_titulo", None) is None or j.ed_titulo.isHidden())
    assert j.clique_titulo(_Duplo(*_centro(j), rep=0))         # clique simples no título: é dele, mas não edita
    assert getattr(j, "ed_titulo", None) is None or j.ed_titulo.isHidden()


def test_esboco_sem_titulo_duplo_clique_vai_para_o_esboco(j, tmp_path):
    """No esboço o alto da vista fica vazio: o duplo clique é do esboço (cota), como antes."""
    _aberto(j, tmp_path)
    j.esb.entrar(plano="XY")
    j.desenhar()
    assert j._caixa_titulo() is None
    vistos = []
    j.esb.duplo_clique = lambda x, y: vistos.append((x, y)) or True
    j._clique_tela(_Duplo(20, 680), None)
    assert vistos == [(20, 680)]
