"""Itens de andaime só na aba 3 (pedido de 23/dez: "ITENS DE ANDAIME TEM QUE FICAR NA ABA 3 ONDE TEM TRELIÇA E TUDO
MAIS"; regra "andaime é tudo de andaime"): nenhum botão só de andaime fora da aba 3 nem no menu, e os que vieram das
abas 5, 7 e 8 e do menu Arquivo estão na aba 3, com o mesmo comportamento."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from testes.test_interface_solidworks import app, j  # noqa: E402,F401  (fixtures)

ABA3 = "3 Treliça e pau de carga"
# palavras que marcam item só de andaime (no texto do botão / do menu)
ANDAIME = ("andaime", "abraçadeira", "abracadeira", "braçadeira", "12811", "tubo de andaime", "pega viga",
           "mão francesa", "plataforma", "envolver")
MOVIDOS = {"Cargas EN 12811-1": "5 Fixações e cargas", "Analisar abraçadeiras": "7 Resultados",
           "EN 12811-1:2003": "8 Referência", "Ligar tubos do andaime nas abraçadeiras": "menu Arquivo"}


def _de_andaime(texto: str) -> bool:
    t = " ".join(texto.replace("&", "").split()).lower()
    return any(k in t for k in ANDAIME)


def _menus(menu):
    for a in menu.actions():
        if a.menu() is not None:
            yield from _menus(a.menu())
        elif not a.isSeparator():
            yield a.text()


def test_nenhum_item_de_andaime_fora_da_aba_3(j):
    fora = [(aba, nome) for aba, pg in j.cm.paginas.items() if aba != ABA3 for nome in pg.botoes if _de_andaime(nome)]
    assert not fora, fora
    no_menu = [t for a in j.menuBar().actions() if a.menu() for t in _menus(a.menu()) if _de_andaime(t)]
    assert not no_menu, no_menu


def test_itens_movidos_estao_na_aba_3(j):
    bots = j.cm.paginas[ABA3].botoes
    for nome in MOVIDOS:
        assert nome in bots, nome
        for aba, pg in j.cm.paginas.items():
            assert aba == ABA3 or nome not in pg.botoes, (nome, aba)
    assert bots["Analisar abraçadeiras"].menu() is not None              # a seta (todas, maior, ponto, editar)


def test_mesmo_comportamento(j, monkeypatch):
    """Cada botão movido chama a mesma função de antes."""
    from interface import en12811_ui
    chamadas = []
    monkeypatch.setattr(en12811_ui, "abrir", lambda jan, *a: chamadas.append("en"))
    monkeypatch.setattr(j, "abracadeiras", lambda *a: chamadas.append("abrac"))
    monkeypatch.setattr(j, "ligar_tubos", lambda *a, **k: chamadas.append("ligar"))
    monkeypatch.setattr(j, "abrir_referencia", lambda n: chamadas.append(n))
    bots = j.cm.paginas[ABA3].botoes
    for nome in ("Cargas EN 12811-1", "Analisar abraçadeiras", "Ligar tubos do andaime nas abraçadeiras",
                 "EN 12811-1:2003"):
        bots[nome].defaultAction().trigger()
    assert chamadas == ["en", "abrac", "ligar", "EN 12811-1:2003"]


def test_aba_3_em_ingles_e_espanhol():
    """Os textos dos botões movidos e a dica nova da aba têm tradução (o mesmo texto de antes, mesmas entradas)."""
    from interface.janela.ribbon_trelica import DICA_ABA, GRUPOS
    from nucleo.idioma import _ler
    for cod in ("en", "es"):
        tr = _ler(cod)
        for s in [DICA_ABA] + [b for v in GRUPOS.values() for b in v if not b.startswith("EN 12811")]:
            assert s in tr.exato or tr.t(s) != s, (cod, s)         # "Torre" em espanhol é "Torre": basta a entrada
