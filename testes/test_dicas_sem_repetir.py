"""Balões animados sem cena repetida (29/dez: "ainda tem animação repetida" — Resultados: perfis desenhava o mesmo que
Estrutura: perfis; Esforços = Esforços: diagrama; Tensões = Figura de utilização; Ver malha e Configurar cascas…
reaproveitavam Resultados: perfis e Chapa). O último quadro de cada par tem de ser diferente."""
import hashlib
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

PARES = [("estr_perfil", "res_perfil"), ("res_esforco", "diagrama"), ("diagrama", "valores"),
         ("res_tensao", "figura_u"), ("res_tensao", "razao"), ("ver_malha", "res_perfil"), ("cfg_casca", "chapa")]


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _fim(chave):
    from interface.dica_animada import _Tela
    from interface.dica_roteiro import ROTEIROS, duracao
    t = _Tela(chave)
    t.t = duracao(ROTEIROS[chave]) - 0.05
    return hashlib.md5(bytes(t.grab().toImage().constBits())).hexdigest()


@pytest.mark.parametrize("a,b", PARES)
def test_par_com_cenas_diferentes(app, a, b):
    assert _fim(a) != _fim(b)


def test_botoes_do_modo_cascas_tem_cena_propria():
    from interface.dica_cenas import POR_NOME
    from interface.dica_roteiro import tem_demo
    assert POR_NOME["Ver malha"] == "ver_malha" and POR_NOME["Configurar cascas…"] == "cfg_casca"
    assert tem_demo("ver_malha") and tem_demo("cfg_casca")


def _campo(tipo, t):
    """md5 do quadro da animação de campo `tipo` no instante t e o valor destacado."""
    from PySide6.QtGui import QImage, QPainter
    from interface import dica_campo_pincel
    from interface.dica_campo_anim import desenhar
    img = QImage(260, 140, QImage.Format_ARGB32)
    p = QPainter(img)
    desenhar(p, 260, 140, "campo:" + tipo, t)
    p.end()
    q = dica_campo_pincel.ULTIMO                               # None nos tipos genéricos (numero, opcao)
    return hashlib.md5(bytes(img.constBits())).hexdigest(), q.destaque if q is not None else None


# casca-4 (29/dez): Topo × Fundo × Meio (Face da casca) e Quadriláteros × Triângulos × Misto (Forma do elemento)
@pytest.mark.parametrize("tipo, esperado", [("casca_face", ("Superior (topo)", "Inferior (fundo)", "Meio (membrana)")),
                                            ("casca_forma", ("Quadriláteros", "Triângulos", "Misto"))])
def test_casca_tres_estados_diferentes(app, tipo, esperado):
    vistos = [_campo(tipo, 0.1 + 1.3 * k) for k in range(3)]
    assert tuple(d for _, d in vistos) == esperado
    assert len({h for h, _ in vistos}) == 3


def test_campos_de_casca_sem_cena_repetida(app):
    """Cada campo/botão de Configurar cascas… com a sua cena (nenhuma igual a outra nem às da laje)."""
    from interface.dicas_campos_casca import DICAS_CASCA
    tipos = sorted({a for a, _ in DICAS_CASCA.values()}) + ["laje_malha", "laje_casca", "laje_h", "numero", "opcao"]
    fins = {t: _campo(t, 2.9)[0] for t in tipos}
    assert len(set(fins.values())) == len(tipos), fins
