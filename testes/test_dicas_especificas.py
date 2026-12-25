"""Balões animados específicos (23/dez: "as animações estão genéricas… têm que ser específicas de cada modelo" e
"tem várias animações genéricas que mostram clicando no botão e abrindo uma tabela genérica"): todo botão da faixa
tem cena própria, todo campo dos diálogos de concreto, sapata e cargas pré-estabelecidas tem desenho do seu tipo
com a cota do campo mudando, nada sai cortado e o desenho é o mesmo nos temas claro e escuro."""
import os

import pytest

from testes import janela_modulo as JM

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

TS = (0.05, 0.6, 1.3, 2.1, 2.9, 3.7, 4.6)
# botões que podem ficar na genérica, com o motivo (vazio: nenhum precisa)
GENERICO_OK: dict = {}
PREFIXOS = {"concreto": ("conc_", "laje_"), "sapata": ("sap_", "conc_"), "cargas_pre": ("cp_",)}


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _novas():
    from interface import (dica_cena_cargas_pre, dica_cena_concreto, dica_cena_ribbon_analise, dica_cena_ribbon_perfil,
                           dica_cena_ribbon_res, dica_cena_sapata)
    d = {}
    for m in (dica_cena_ribbon_perfil, dica_cena_concreto, dica_cena_sapata, dica_cena_cargas_pre,
              dica_cena_ribbon_analise, dica_cena_ribbon_res):
        d.update(m.CENAS)
    d.update(dica_cena_ribbon_res.cenas_referencia())
    return d


def _tipos_novos():
    from interface import (dica_campo_andaime, dica_campo_concreto, dica_campo_laje, dica_campo_perfil,
                           dica_cena_cargas_pre, dica_cena_sapata)
    d = {}
    for m in (dica_campo_concreto, dica_campo_laje, dica_cena_sapata, dica_cena_cargas_pre, dica_campo_perfil,
              dica_campo_andaime):
        d.update(m.TIPOS)
    return d


def _quadro(chave, t):
    from interface import dica_animada as DA
    tela = DA._Tela(chave)
    tela.t = t
    img = tela.grab().toImage()
    return tela.quadro, img


def _campo(tipo, t):
    from interface import dica_animada as DA
    from interface import dica_campo_pincel as P
    tela = DA._Tela("campo:" + tipo)
    tela.t = t
    img = tela.grab().toImage()
    return P.ULTIMO, img


def _dentro(q, nome):
    from interface.dica_animada import ALT, LARG
    for r, s, adv in q.textos:
        assert r.left() >= -0.5 and r.top() >= -0.5 and r.right() <= LARG + 0.5 and r.bottom() <= ALT + 0.5, (nome, s)
        assert adv <= r.width() + 0.5, (nome, s, adv, r.width())


# ---- cenas dos botões ------------------------------------------------------------------------------------------------
def test_cenas_novas_registradas():
    from interface.dica_cenas import CENAS
    for k in _novas():
        assert k in CENAS, k


@pytest.mark.parametrize("chave", sorted(_novas()))
def test_cena_nova_desenha_muda_e_nao_corta(app, chave):
    """Quadros em vários t sem erro; o começo é diferente do fim; nenhum texto passa da caixa."""
    from interface.dica_cena import SEGURAR, duracao
    from interface.dica_cenas import CENAS
    cena = CENAS[chave][0]
    T = duracao(cena)
    imgs = []
    for k in range(int(T / 0.2) + 1):
        q, img = _quadro(chave, k * 0.2)
        _dentro(q, chave)
        imgs.append(img)
    assert _quadro(chave, 0.05)[1] != _quadro(chave, T - SEGURAR + 0.3)[1], chave


def _nos_dois_temas(app, gerar):
    from PySide6.QtGui import QPalette
    from interface import tema
    antes = QPalette(app.palette())
    imgs = []
    try:
        for paleta in (QPalette(antes), tema.paleta_escura()):
            app.setPalette(paleta)
            imgs.append(gerar())
    finally:
        app.setPalette(antes)
    return imgs


@pytest.mark.parametrize("chave", ["meus_perfis", "pilar_concreto", "opcoes_grafico", "cargas_pre", "sapata",
                                   "ref:NBR 8800:2008"])
def test_cena_nova_igual_no_claro_e_no_escuro(app, chave):
    a, b = _nos_dois_temas(app, lambda: _quadro(chave, 2.0)[1])
    assert a == b, chave


# ---- campos ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("tipo", sorted(_tipos_novos()))
def test_campo_desenha_cota_muda_e_nao_corta(app, tipo):
    """Cada tipo novo: desenha em vários t, o valor em destaque muda com o tempo, nenhum texto cortado."""
    valores = set()
    for t in TS:
        q, _img = _campo(tipo, t)
        assert q is not None, tipo                                        # desenhou pelo tipo específico
        _dentro(q, tipo)
        valores.add(q.destaque)
    assert len(valores) > 1, (tipo, valores)


@pytest.mark.parametrize("tipo", ["conc_s", "sap_A", "cp_camada", "laje_d1_inf"])
def test_campo_igual_no_claro_e_no_escuro(app, tipo):
    a, b = _nos_dois_temas(app, lambda: _campo(tipo, 1.0)[1])
    assert a == b, tipo


def test_todo_campo_dos_dialogos_tem_desenho_do_seu_tipo():
    """Concreto (pilar, viga, laje, material, norma), sapata e cargas pré-estabelecidas: nenhum campo cai na
    treliça, no número digitado ou na caixa de opções genéricos."""
    from interface.dica_campo_anim import TIPOS
    from interface.dicas_campos_cargas_pre import DICAS_CARGAS_PRE
    from interface.dicas_campos_concreto import DICAS_CONCRETO
    from interface.dicas_campos_sapata import DICAS_SAPATA
    for ctx, d in (("concreto", DICAS_CONCRETO), ("sapata", DICAS_SAPATA), ("cargas_pre", DICAS_CARGAS_PRE)):
        for rot, (tipo, _txt) in d.items():
            assert tipo in TIPOS and tipo.startswith(PREFIXOS[ctx]), (ctx, rot, tipo)


TRELICA = {"comprimento", "altura", "largura", "planta", "pontas", "montantes", "linha", "diagonais", "giro", "recuo",
           "excentricidade", "tubos", "ligacoes", "nivel", "vao"}


def test_campos_fora_da_trelica_nao_usam_desenho_de_trelica():
    """Revisão de todos os balões (23/dez): linga, solda, furo, chanfro, reforço, tampa, guarda-corpo, mão francesa
    e as cotas do Meus perfis não mostram mais a treliça."""
    from interface.dicas_campos_ferramentas import DICAS_FERRAMENTAS
    from interface.dicas_campos_lingas import DICAS_LINGAS
    from interface.dicas_campos_textos import DICAS
    rotulos = list(DICAS_LINGAS) + ["Perna do filete", "Diâmetro do furo", "Distância", "d1 — perna na 1ª barra",
                                    "Chanfro do canto", "Raio da borda", "Recuo", "Altura do guarda-corpo (corrimão)",
                                    "Comprimento do braço (sem linha)", "Altura da inclinada na torre", "Altura d",
                                    "Espessura da alma tw", "Diâmetro externo D", "Diâmetro do cabo"]
    for rot in rotulos:
        tipo = (DICAS_LINGAS.get(rot) or DICAS_FERRAMENTAS.get(rot) or DICAS[rot])[0]
        assert tipo not in TRELICA and tipo in _tipos_novos(), (rot, tipo)


def test_espacamento_s_mostra_o_pilar_com_estribos(app):
    """O caso da reclamação: "Espaçamento s" no Pilar de concreto → pilar em elevação, cota do espaçamento mudando."""
    from interface.dicas_campos_concreto import DICAS_CONCRETO
    assert DICAS_CONCRETO["Espaçamento s"][0] == "conc_s"
    vals = [_campo("conc_s", t)[0].destaque for t in (0.0, 0.75, 1.5)]
    assert len(set(vals)) == 3 and all(v.isdigit() for v in vals)


def test_mesmo_rotulo_em_ferramentas_diferentes(app):
    """"Cobrimento inferior" na viga de concreto e na sapata: cada janela mostra o seu desenho."""
    from interface import dica_campos as C
    from PySide6.QtWidgets import QLabel, QWidget

    Sapata = type("DialogoSapata", (QWidget,), {"__module__": "interface.sapata_ui"})
    Concreto = type("DialogoConcreto", (QWidget,), {"__module__": "interface.concreto_dialogos"})
    tipos = {}
    for cls in (Sapata, Concreto):
        w = cls()
        lb = QLabel("Cobrimento inferior", w)
        lb._ofm_dica = lb
        tipos[cls.__name__] = C.conteudo(lb)[1]
        w.deleteLater()
    assert tipos == {"DialogoSapata": "sap_cob", "DialogoConcreto": "conc_cob_inf"}


# ---- texto do título nunca cortado -----------------------------------------------------------------------------------
def test_titulo_perto_da_borda_nao_perde_o_comeco(app):
    """Raiz do "s perfis…": a caixa do texto fica dentro da área e tem a largura do texto."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QImage, QPainter
    from interface import dica_desenho as D
    img = QImage(260, 140, QImage.Format_ARGB32)
    p = QPainter(img)
    r = D._txt(p, QPointF(4, 40), "Meus perfis… (catálogo do usuário)")
    adv = p.fontMetrics().horizontalAdvance("Meus perfis… (catálogo do usuário)")
    p.end()
    assert r.left() >= 0 and r.right() <= 260 and r.width() >= adv


# ---- na janela -------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def j(app, tmp_path_factory):
    pytest.importorskip("pyvistaqt")
    from interface.app import Janela
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path_factory.mktemp("dicas_esp")))
    JM.marcar(w)                                    # o conftest não a apaga entre os testes do módulo
    yield w
    JM.apagar(w)


def test_nenhum_botao_da_faixa_cai_na_animacao_generica(j):
    from interface import dica_animada as DA
    genericos = []
    for aba, pg in j.cm.paginas.items():
        for nome, b in pg.botoes.items():
            ch = DA.chave_de(b)
            if ch and ch.startswith("generico:") and nome not in GENERICO_OK:
                genericos.append((aba, nome, ch))
    assert not genericos, genericos


def test_botoes_com_o_mesmo_icone_tem_cenas_diferentes(j):
    from interface import dica_animada as DA
    pg = j.cm.paginas
    esperado = {("6 Análise e ajustes", "Nós"): "tabela_nos", ("6 Análise e ajustes", "Exibição"): "exibicao",
                ("7 Resultados", "Tabelas"): "tabelas_res",
                ("5 Fixações e cargas", "Ver todas as cargas"): "ver_cargas",
                ("5 Fixações e cargas", "Conferir entradas"): "conferir_entradas",
                ("7 Resultados", "Diagnóstico"): "diagnostico",
                ("4 Concreto", "Cargas pré-estabelecidas"): "cargas_pre",
                ("2 Perfil", "Meus perfis…"): "meus_perfis", ("7 Resultados", "Opções do gráfico…"): "opcoes_grafico",
                ("8 Referência", "NBR 8800:2008"): "ref:NBR 8800:2008",
                ("8 Referência", "AISC 360-16"): "ref:AISC 360-16"}
    for (aba, nome), ch in esperado.items():
        assert DA.chave_de(pg[aba].botoes[nome]) == ch, (aba, nome)
