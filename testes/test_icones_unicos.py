"""Ícones da faixa de comandos sem repetição (29/dez: "ícones iguais tem que trocar" — a barra do detalhamento tinha
~12 botões de cota com o mesmo "|←25→|" e ~15 com a mesma tabela; "dois ícones iguais, precisa mudar" — Nós e
Exibição na aba de análise): todo comando de TODAS as abas e dos menus suspensos tem ícone próprio — os pixels do
QIcon (grande 32 px e pequeno 18 px, hash do QImage) não se repetem entre comandos diferentes. O mesmo comando em
dois lugares (mesmo texto) pode ter o mesmo ícone."""
import hashlib
import os
from pathlib import Path

import pytest

from testes import janela_modulo as JM

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

ABA_DET = "9 Detalhamento"
# o mesmo comando com textos diferentes (mesma função): pode ter o mesmo ícone
MESMO_COMANDO = {"Opções do gráfico…": "Opções do gráfico",                  # aba 6 e aba 7 (grafico.opcoes_grafico)
                 "Verificar abraçadeiras (remover / adicionar)…": "Verificar abraçadeiras"}   # botão e item da seta


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _hash(icon, tam):
    from PySide6.QtGui import QImage
    im = icon.pixmap(tam, tam).toImage().convertToFormat(QImage.Format_ARGB32)
    return hashlib.sha1(bytes(im.constBits())[:im.sizeInBytes()]).hexdigest()


def _vazio(tam):
    from interface.icones import icone
    return _hash(icone("__nenhum__", tam), tam)


@pytest.fixture(scope="module")
def j(app, tmp_path_factory):
    pytest.importorskip("pyvistaqt")
    from interface.app import Janela
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path_factory.mktemp("icones_unicos")))
    JM.marcar(w)
    yield w
    JM.apagar(w)


def _texto(a) -> str:
    t = " ".join(a.text().replace("&", "").split())
    return MESMO_COMANDO.get(t, t)


def comandos(j, abas=None):
    """(onde, texto, ação) de cada botão da faixa e de cada item dos menus suspensos (com submenus)."""
    out = []

    def menu(onde, m):
        for a in m.actions():
            if a.isSeparator():
                continue
            if a.menu() is not None:
                menu(onde + " › " + _texto(a), a.menu())
            else:
                out.append((onde, _texto(a), a))
    for aba, pg in j.cm.paginas.items():
        if abas and aba not in abas:
            continue
        for nome, b in pg.botoes.items():
            a = b.defaultAction() if hasattr(b, "defaultAction") else None
            if a is not None:
                out.append((aba, _texto(a), a))
            if hasattr(b, "menu") and b.menu() is not None:
                menu(aba + " › " + nome, b.menu())
    return out


def repetidos(cmds, tam):
    """Pares de comandos diferentes (texto diferente) com o mesmo ícone; ícone vazio conta como repetido."""
    vazio, vistos, rep = _vazio(tam), {}, []
    for onde, texto, a in cmds:
        if a.icon().isNull():
            continue
        h = _hash(a.icon(), tam)
        if h == vazio:
            rep.append((tam, "vazio", (onde, texto)))
            continue
        if h in vistos and vistos[h][1] != texto:
            rep.append((tam, vistos[h], (onde, texto)))
        vistos.setdefault(h, (onde, texto))
    return rep


def test_detalhamento_sem_icone_repetido(j):
    cmds = comandos(j, {ABA_DET})
    assert len(cmds) >= 50, len(cmds)
    assert all(not a.icon().isNull() for _, _, a in cmds)
    for tam in (32, 18):
        assert not repetidos(cmds, tam)


def test_faixa_toda_sem_icone_repetido(j):
    cmds = comandos(j)
    assert len(cmds) > 150, len(cmds)
    for tam in (32, 18):
        r = repetidos(cmds, tam)
        assert not r, "\n".join(map(str, r))


def test_icones_da_aba_9_no_proprio_modulo(app):
    """Os nomes dt_* não se repetem entre os 3 módulos, cada um desenha algo diferente e cada arquivo tem ≤ 400
    linhas."""
    from interface import icones_detalhe as D1, icones_detalhe2 as D2, icones_detalhe3 as D3
    from interface import icones_detalhe_base as DB
    from interface.icones import icone
    nomes = [n for m in (D1, D2, D3) for n in m.DESENHOS]
    assert len(nomes) == len(set(nomes)) and all(n.startswith("dt_") for n in nomes)
    hashes = {_hash(icone(n), 32) for n in nomes}
    assert _vazio(32) not in hashes and len(hashes) == len(nomes)
    for m in (D1, D2, D3, DB):
        assert len(Path(m.__file__).read_text(encoding="utf-8").splitlines()) <= 400


def test_balao_animado_da_aba_9_continua_o_mesmo(j):
    """O ícone novo não muda a cena do balão animado: sem cena pelo nome, ela vem da propriedade "demo" (o nome do
    ícone antigo: tabela, cota ou recarregar)."""
    from interface import dica_animada as DA
    for nome, b in j.cm.paginas[ABA_DET].botoes.items():
        ch = DA.chave_de(b)
        assert ch and not ch.startswith("generico:"), (nome, ch)
        assert b.defaultAction().property("demo") in ("tabela", "cota", "recarregar"), nome
