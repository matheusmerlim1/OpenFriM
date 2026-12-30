"""Gerar automático com diálogo de escolha (pedido do usuário 29/dez, fila da rodada 5 item 1): folhas (isométrica
com a lista detalhada, vistas, prancha geral com a consolidada, folha única), vistas de plano, detalhes de ligação/
treliça, notas gerais, formato/escala — lembra a última escolha e desfaz de uma vez. Pelo botão da aba."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtWidgets import QToolButton  # noqa: E402

from nucleo.detalhe import automatico as AU, folhas as FL, ocupacao as OC  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")
app, j = _U.app, _U.j


def _botao(j, texto):
    return next(b for b in j.cm.paginas[_U.A.TITULO].findChildren(QToolButton)
                if b.defaultAction() and b.defaultAction().text() == texto)


def test_normalizar_e_folhas_da_escolha():
    e = AU.normalizar({"vistas": ["lateral_dir", "frontal", "xx"], "formato": "A9", "geral": 0})
    assert e["vistas"] == ["frontal", "lateral_dir"] and e["formato"] == "" and e["geral"] is False
    regs = AU.folhas(AU.normalizar({"vistas": ["posterior"], "conjunto": False, "geral": False, "formato": "A2"}))
    assert [r["tipo"] for r in regs] == ["branca"] and regs[0]["formato"] == "A2"
    assert [r["tipo"] for r in AU.folhas(AU.normalizar({"unica": True}))] == ["unica", "geral"]
    nada = AU.normalizar({"conjunto": False, "vistas": [], "geral": False})
    assert [r["tipo"] for r in AU.folhas(nada)] == ["conjunto"]


def test_botao_abre_a_escolha_aplica_lembra_e_desfaz(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    antes = [f.tipo for f in ed.des.folhas]
    pedidos = []

    def responder(titulo, atual):
        pedidos.append(atual)
        return {"geral": False, "vistas": ["frontal", "superior", "posterior", "inferior"], "ligacoes": False,
                "notas": True, "formato": "A2", "escala": ""}
    ed.pedir_form = responder
    bt = _botao(j, "Gerar automático")
    assert max(bt.fontMetrics().horizontalAdvance(t) for t in bt.text().split("\n")) <= bt.sizeHint().width()
    bt.defaultAction().trigger()
    assert pedidos and pedidos[0]["vistas"] == list(AU.PADRAO_VISTAS)          # 1ª vez: o padrão
    tipos = [f.tipo for f in ed.des.folhas]
    assert tipos[:2] == ["conjunto", "vistas"] and "geral" not in tipos and "branca" in tipos
    assert all(f.formato == "A2" for f in ed.des.folhas)
    vs = [v.nome for v in ed.des.folhas[1].vistas]
    assert "lateral" not in vs and {"frontal", "superior"} <= set(vs)
    extra = next(f for f in ed.des.folhas if f.tipo == "branca")
    assert sorted(v.nome for v in extra.vistas) == ["inferior", "posterior"]
    assert OC.sobreposicoes(ed.des, ed.des.folhas.index(extra)) == []
    notas = {n["folha"] for n in ed.estado["notas"] if n.get("gerais")}
    assert {f.id for f in ed.des.folhas if f.tipo != "lista"} <= notas
    _botao(j, "Gerar automático").defaultAction().trigger()                     # lembra a última escolha
    assert "posterior" in pedidos[-1]["vistas"] and pedidos[-1]["geral"] is False
    ed.pedir_form = lambda t, v: None                                          # cancelar: nada muda
    n = ed.pilha.count()
    _botao(j, "Gerar automático").defaultAction().trigger()
    assert ed.pilha.count() == n
    while ed.pilha.canUndo():
        ed.desfazer()
    assert [f.tipo for f in ed.des.folhas] == antes
    assert FL.registros(ed.estado, ed.des.padrao)
