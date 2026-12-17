"""Cenas do balão animado (17/dez: "muitas animações como mão francesa são bem genéricas, só mostra o mouse se movendo
clicando na linha, mas não mostra o que realmente faz"): cada ferramenta de andaime/tubo (e os resultados que
caíam na animação genérica) tem a sua cena — o cursor faz a interação de verdade e o resultado aparece por partes."""
import math
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from interface.dica_cena import SEGURAR, Cena, duracao, estado, nomes  # noqa: E402

# ferramenta que GERA algo: no fim tem mais elementos desenhados que no começo (as outras recolorem ou tiram)
GERAM = ("mao", "pega_viga", "plataforma", "andaime", "torre", "trelica", "contrav", "tubo", "incluir_tubo", "cabo",
         "verificar_abrac", "detalhes_verif", "cargas_en", "comparar", "membro", "combinacao")
# botão da faixa → cena (aba, nome do botão)
BOTOES = {("3 Treliça e pau de carga", "Mão francesa"): "mao", ("3 Treliça e pau de carga", "Pega viga"): "pega_viga",
          ("3 Treliça e pau de carga", "Plataforma"): "plataforma", ("3 Treliça e pau de carga", "Andaime"): "andaime",
          ("3 Treliça e pau de carga", "Torre"): "torre", ("3 Treliça e pau de carga", "Treliça"): "trelica",
          ("3 Treliça e pau de carga", "Contraventamento"): "contrav",
          ("3 Treliça e pau de carga", "Ajustar tubo"): "tubo",
          ("3 Treliça e pau de carga", "Remover tubo"): "remover_tubo",
          ("3 Treliça e pau de carga", "Incluir tubo"): "incluir_tubo", ("3 Treliça e pau de carga", "Cabo"): "cabo",
          ("3 Treliça e pau de carga", "Verificar abraçadeiras"): "verificar_abrac",
          ("4 Fixações e cargas", "Cargas EN 12811-1"): "cargas_en",
          ("6 Resultados", "Analisar abraçadeiras"): "analisar_abrac",
          ("6 Resultados", "Verificar norma"): "verificar_norma", ("6 Resultados", "Comparar normas…"): "comparar",
          ("6 Resultados", "Filtro do resultado…"): "filtro", ("6 Resultados", "Sem resultado"): "sem_resultado",
          ("6 Resultados", "Dividir a tela"): "dividir_tela", ("2 Perfil", "Materiais"): "material",
          ("2 Perfil", "Membro estrutural"): "membro", ("4 Fixações e cargas", "Combinações"): "combinacao"}


# ---- linha do tempo (sem Qt) -----------------------------------------------------------------------------------------
def test_linha_do_tempo_da_cena():
    c = Cena((("ir", 0.5, 0.5), ("clique",), ("mostra", "a", 1.0), ("mostra", "b", 0.5)))
    e = estado(c, 0.0)
    assert e.cliques == 0 and not e.tem("a") and not e.fim
    e = estado(c, 0.6)                                                   # clicando
    assert e.clicando and e.cliques == 1 and e.cur == (0.5, 0.5)
    e = estado(c, 0.55 + 0.25 + 0.5)                                     # "a" pela metade, "b" ainda não
    assert e.s("a") == pytest.approx(0.5) and e.s("b") == 0.0 and not e.clicando
    e = estado(c, duracao(c) - SEGURAR / 2)                              # tudo pronto, parado
    assert e.fim and e.s("a") == e.s("b") == 1.0
    assert estado(c, duracao(c) + 0.01).cliques == 0                     # recomeça (laço)
    assert nomes(c) == ["a", "b"]
    with pytest.raises(ValueError):
        estado(Cena((("pular",),)), 0.0)


def test_partes_aparecem_em_ordem_e_nao_voltam():
    from interface.dica_cenas import CENAS
    for chave, (cena, _f) in CENAS.items():
        ant = {}
        T = duracao(cena) - SEGURAR
        for k in range(int(T / 0.05) + 1):
            e = estado(cena, k * 0.05)
            for n, v in e.prog.items():
                assert v >= ant.get(n, 0.0) - 1e-9, (chave, n)
            ant = dict(e.prog)
        assert set(ant) == set(nomes(cena)), chave


# ---- desenho ---------------------------------------------------------------------------------------------------------
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _quadro(app, chave, t):
    from interface import dica_animada as DA
    tela = DA._Tela(chave)
    tela.t = t
    img = tela.grab().toImage()
    return tela.quadro, img


@pytest.mark.parametrize("chave", GERAM)
def test_resultado_aparece_por_partes(app, chave):
    """No começo, só o que já existe; no meio e no fim, o que a ferramenta gerou (mais elementos)."""
    from interface.dica_cenas import CENAS
    cena = CENAS[chave][0]
    T = duracao(cena) - SEGURAR
    n = [_quadro(app, chave, t)[0].n for t in (0.05, T * 0.6, T + 0.3)]
    assert n[0] <= n[1] and n[0] < n[2], (chave, n)


def test_toda_cena_muda_o_desenho(app):
    """Também as que só recolorem/tiram (Remover tubo, Filtro, Sem resultado, Materiais): começo ≠ fim."""
    from interface.dica_cenas import CENAS
    for chave, (cena, _f) in CENAS.items():
        a = _quadro(app, chave, 0.05)[1]
        b = _quadro(app, chave, duracao(cena) - SEGURAR + 0.3)[1]
        assert a != b, chave


def test_nenhum_texto_cortado_nem_fora_do_balao(app):
    from interface.dica_animada import ALT, LARG
    from interface.dica_cenas import CENAS
    for chave, (cena, _f) in CENAS.items():
        T = duracao(cena)
        for k in range(int(T / 0.15) + 1):
            q, _img = _quadro(app, chave, k * 0.15)
            for r, s, adv in q.textos:
                assert r.left() >= 0 and r.top() >= 0 and r.right() <= LARG and r.bottom() <= ALT, (chave, s)
                assert adv <= r.width() + 0.5, (chave, s, adv, r.width())


def _dist_seg(p, a, b):
    ax, ay, bx, by = a.x(), a.y(), b.x(), b.y()
    L2 = (bx - ax) ** 2 + (by - ay) ** 2
    u = max(0.0, min(1.0, ((p.x() - ax) * (bx - ax) + (p.y() - ay) * (by - ay)) / L2))
    return math.hypot(p.x() - ax - u * (bx - ax), p.y() - ay - u * (by - ay))


def test_mao_francesa_clica_no_braco_e_a_quantidade_sobe(app):
    """O 1º clique cai na linha do braço; os outros no ▲ da Quantidade, que vai de 1 a 3 — e as mãos repetidas
    aparecem com a transversal atravessando todas."""
    from interface import dica_cena_mao as M
    from interface.dica_quadro import seta_painel
    cena = M.MAO
    cliques, t, ant = [], 0.0, 0
    while t < duracao(cena) - SEGURAR:
        e = estado(cena, t)
        if e.cliques > ant:
            cliques.append(e.cur)
        ant, t = e.cliques, t + 0.01
    assert len(cliques) == 3
    from PySide6.QtCore import QPointF
    c = QPointF(cliques[0][0] * 260, cliques[0][1] * 140)
    assert _dist_seg(c, M._MF(0, 0, 0), M._MF(M._L, 0, 0)) < 2.0
    assert all(abs(a - b) < 1e-9 for a, b in zip(cliques[1], seta_painel(*M._PAINEL)))
    q0, _ = _quadro(app, "mao", 2.0)
    q1, _ = _quadro(app, "mao", duracao(cena) - 0.5)
    assert ("1" in [s for _r, s, _a in q0.textos]) and ("3" in [s for _r, s, _a in q1.textos])
    assert q1.n > q0.n + 20                                            # 2 mãos francesas a mais


def test_balao_da_cena_repete_em_laco(app):
    from interface import dica_animada as DA
    from interface.dica_cenas import CENAS
    b = DA.BalaoDemo("pega_viga", "Pega viga", "Tubos presos por grampo de viga")
    b.timer.stop()
    T = duracao(CENAS["pega_viga"][0])
    b.tela.t = 1.7
    a = b.tela.grab().toImage()
    b.tela.t = 1.7 + T
    assert a == b.tela.grab().toImage()
    b.fechar()


def test_cena_igual_no_tema_claro_e_no_escuro(app):
    """O balão tem fundo e texto próprios: no tema escuro o desenho sai igual (legível) e o fundo continua claro.
    O tema volta ao que estava (só a paleta do app; a configuração do usuário não é tocada)."""
    from interface import dica_animada as DA
    from interface import tema
    antes = "escuro" if tema.escuro_na_tela(app) else "claro"
    imgs = []
    try:
        for nome in ("claro", "escuro"):
            tema.aplicar_qt(app, nome)
            b = DA.BalaoDemo("mao", "Mão francesa", "Braço em balanço de tubos")
            b.timer.stop()
            b.tela.t = 4.0
            img = b.grab().toImage()
            imgs.append(b.tela.grab().toImage())
            assert img.pixelColor(img.width() // 2, 3).lightness() > 200     # fundo do balão claro
            b.fechar()
    finally:
        tema.aplicar_qt(app, antes)
    assert imgs[0] == imgs[1]


def test_botao_comum_com_demo_ganha_balao(app):
    """Detalhes da verificação é um QPushButton (painel Barra selecionada): a propriedade "demo" dá a cena."""
    from PySide6.QtCore import QEvent, QPoint
    from PySide6.QtGui import QHelpEvent
    from interface import dica_animada as DA
    bt = QtWidgets.QPushButton("Detalhes da verificação (parcelas da razão)…")
    assert DA.chave_de(bt) is None                                       # sem demo: nada muda
    bt.setProperty("demo", "detalhes_verif")
    assert DA.instalar(bt) and DA.chave_de(bt) == "detalhes_verif"
    assert DA.filtro().eventFilter(bt, QHelpEvent(QEvent.ToolTip, QPoint(1, 1), QPoint(1, 1))) is True


# ---- na janela -------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def j(app, tmp_path_factory):
    pytest.importorskip("pyvistaqt")
    from interface.app import Janela
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path_factory.mktemp("dicas")))
    yield w
    w.modificado = False
    w.close()


def test_cada_botao_tem_a_sua_cena(j):
    """Nenhuma das ferramentas de andaime/tubo nem estes resultados caem na animação genérica; ícone repetido (a
    abraçadeira em 3 botões) ganha a cena pelo nome."""
    from interface import dica_animada as DA
    for (aba, nome), chave in BOTOES.items():
        assert DA.chave_de(j.cm.paginas[aba].botoes[nome]) == chave, nome
    assert DA.chave_de(j.bt_detalhes) == "detalhes_verif"
    assert DA.chave_de(j.cm.paginas["5 Análise e ajustes"].botoes["Nós"]) == "generico:tabela"   # abre janela
