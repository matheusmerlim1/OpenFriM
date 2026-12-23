"""Olho da árvore — Mostrar / Ocultar (pedido de 23/dez: "em cada elemento tem que adicionar um olho para mostrar ou
não aquele elemento, no caso mostrar um esboço, um plano"): núcleo (conjunto no modelo, filtro da vista, .$2k) e
interface (olho na árvore, Ctrl na pasta, menu, padrões, sapatas, esboço em edição, clique, textos)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import Qt  # noqa: E402

from nucleo import esboco as S, esboco_geo as G, visibilidade as V  # noqa: E402
from testes.test_interface_solidworks import app, j  # noqa: E402,F401  (fixtures)


def _portico(j):
    m = j.proj.sap
    pl = S.plano_base("XZ")
    for a, b in (((0, 0), (0, 3000)), ((0, 3000), (4000, 3000)), ((4000, 3000), (4000, 0))):
        G.linha(m, pl, a, b)
    S.membro_estrutural(m, [0, 1, 2], "W250X32.7")
    for jn in list(m.juntas)[:1]:
        m.restricoes[jn] = [True] * 6
    j._modelo_mudou()
    return m


def _membro(m):
    from nucleo.arvore_modelo import grupos_membros
    return ("membro", *next(iter(grupos_membros(m))))


def _cells_perfil(j):
    at = j.vista.renderer.actors
    return sum(at[k].GetMapper().GetInput().GetNumberOfCells() for k in at
               if k.startswith("perfil_") and not k.endswith("_arestas"))


def _item(j, ch):
    return j.arvore.item_de(ch)


# ---- núcleo ---------------------------------------------------------------------------------------------------------
def test_conjunto_pasta_e_filtro(j):
    m = _portico(j)
    ch = _membro(m)
    assert not V.oculto(m, ch) and V.filtrar(m) is m
    assert V.alternar(m, ("grupo_pecas",)) and V.oculto(m, ch) and V.pasta_de(ch) == ("grupo_pecas",)
    v = V.filtrar(m)
    assert not v.barras and len(m.barras) == 3 and v.juntas is m.juntas           # o modelo não muda
    V.alternar(m, ("grupo_pecas",))
    V.definir(m, ("grupo_fix",), True)
    V.definir(m, ("padrao", "DEAD"), True)
    v = V.filtrar(m)
    assert not v.restricoes and m.restricoes and len(v.barras) == 3 and V.padroes_ocultos(m) == {"DEAD"}


def test_gravado_no_s2k_e_fora_do_limpo(j, tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    m = _portico(j)
    for ch in (_membro(m), ("plano", "Plano XZ (Y = 0)"), ("esboco", "Esboço1"), ("sapata", 3), ("padrao", "DEAD")):
        V.definir(m, ch, True)
    a = tmp_path / "v.$2k"
    escrever_s2k(m, str(a))
    assert V.TABELA in a.read_text(encoding="utf-8", errors="ignore")
    assert ler_sap(str(a)).ocultos_vista == m.ocultos_vista
    b = tmp_path / "limpo.$2k"
    escrever_s2k(m, str(b), limpo=True)
    assert V.TABELA not in b.read_text(encoding="utf-8", errors="ignore")
    assert ler_sap(str(b)).ocultos_vista == set()                              # arquivo sem a tabela: tudo visível


# ---- interface ------------------------------------------------------------------------------------------------------
def test_olho_no_membro_esconde_e_nao_clica(j):
    m = _portico(j)
    j.ck_perfis.setChecked(True)
    j.desenhar()
    antes = _cells_perfil(j)
    ch = _membro(m)
    it = _item(j, ch)
    assert not it.icon(1).isNull() and it.toolTip(1)
    j.arvore.itemClicked.emit(it, 1)                                           # clique no olho
    assert V.oculto(m, ch) and j.modificado
    assert _cells_perfil(j) < antes
    assert it.foreground(0).color().name() == "#9e9e9e"
    f = next(iter(m.barras))
    assert f in j.barras_ocultas() and j.modelo_visivel(m).barras == {}
    j.arvore.itemClicked.emit(_item(j, ch), 1)
    assert not V.oculto(m, ch) and _cells_perfil(j) == antes


def test_clique_no_nome_nao_alterna(j):
    m = _portico(j)
    ch = _membro(m)
    j.arvore.itemClicked.emit(_item(j, ch), 0)
    assert not V.oculto(m, ch)


def test_ctrl_na_pasta_alterna_cada_filho(j, monkeypatch):
    from PySide6.QtWidgets import QApplication
    m = _portico(j)
    monkeypatch.setattr(QApplication, "keyboardModifiers", staticmethod(lambda: Qt.ControlModifier))
    j.arvore.itemClicked.emit(_item(j, ("grupo_pecas",)), 1)
    assert V.oculto(m, _membro(m)) and ("grupo_pecas",) not in m.ocultos_vista
    j.arvore.itemClicked.emit(_item(j, ("grupo_pecas",)), 1)
    assert not V.oculto(m, _membro(m))


def test_mostrar_um_de_pasta_oculta(j):
    m = _portico(j)
    j.alternar_oculto(("grupo_pecas",))
    assert V.oculto(m, _membro(m))
    j.alternar_oculto(_membro(m))                                              # Mostrar no filho
    assert not V.oculto(m, _membro(m)) and ("grupo_pecas",) not in m.ocultos_vista


@pytest.mark.parametrize("ch", [("grupo_fix",), ("grupo_pecas",), ("plano", "Plano XZ (Y = 0)"), ("origem",)])
def test_menu_mostrar_ocultar(j, ch):
    _portico(j)
    it = _item(j, ch)
    nomes = [a.text() for a in j.arvore.montar_menu(None, it).actions()]
    assert "Ocultar" in nomes and nomes.count("Ocultar") == 1
    j.alternar_oculto(ch)
    nomes = [a.text() for a in j.arvore.montar_menu(None, _item(j, ch)).actions()]
    assert "Mostrar" in nomes and "Ocultar" not in nomes


def test_padrao_caixa_e_o_olho_e_fica_no_modelo(j):
    m = _portico(j)
    it = _item(j, ("padrao", "DEAD"))
    it.setCheckState(0, Qt.Unchecked)
    assert ("padrao", "DEAD") in m.ocultos_vista and "DEAD" in j.arvore.ocultos
    assert j.arvore.padroes_visiveis() == []
    j.alternar_oculto(("grupo_cargas",), ocultar=False)
    it = _item(j, ("padrao", "DEAD"))
    it.setCheckState(0, Qt.Checked)
    assert not V.oculto(m, ("padrao", "DEAD"))
    j.arvore.ocultos = {"DEAD"}                                                # Mostrar só este (outro padrão)
    assert V.padroes_ocultos(m) == {"DEAD"}


def test_pasta_sapatas_e_o_botao_mostrar_sapatas(j):
    m = _portico(j)
    j.alternar_oculto(("grupo_sapatas",))
    assert not j.ac_mostrar_sapatas.isChecked() and not j.mostrar_sapatas
    j.ac_mostrar_sapatas.setChecked(True)
    assert not V.oculto(m, ("grupo_sapatas",))
    j.ac_mostrar_sapatas.setChecked(False)
    assert V.oculto(m, ("sapata", 1))


def test_esboco_oculto_aparece_quando_editado(j):
    from nucleo.visibilidade import linha_oculta
    m = j.proj.sap
    pl = S.plano_base("XZ")
    G.linha(m, pl, (0, 0), (0, 3000))
    j._modelo_mudou()
    ln = S.esboco_do_modelo(m)["linhas"][0]
    nome = ln.get("esboco") or ln.get("plano")
    chave = ("esboco", nome) if ln.get("esboco") else ("plano", nome)
    def pontos():
        at = j.vista.renderer.actors
        return sum(at[k].GetMapper().GetInput().GetNumberOfPoints() for k in at if k.startswith("PolyData("))
    j.desenhar()
    antes = pontos()
    j.alternar_oculto(chave)
    assert linha_oculta(ln, j.esbocos_ocultos()) and pontos() < antes          # a linha some da vista
    esb = j.esb
    esb.entrar(ln.get("plano") or pl.nome)
    assert esb.ativo and esb._meu(ln)                                          # o aberto continua visível
    esb.sair(True)


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_olho_nao_corta_o_nome(j, tema):
    from PySide6.QtWidgets import QApplication
    antes = j.tema
    j.definir_tema(tema)
    try:
        j.show()
        _portico(j)
        QApplication.processEvents()
        h = j.arvore.header()
        assert h.sectionSize(1) >= 18 and h.visualIndex(1) == 0              # olho à esquerda do nome
        it = _item(j, ("grupo_pecas",))
        r = j.arvore.visualItemRect(it)
        assert j.arvore.columnWidth(0) >= j.arvore.fontMetrics().horizontalAdvance(it.text(0))
        assert r.height() >= 16
    finally:
        j.definir_tema(antes)


def test_traducoes():
    from interface.estudo_pm.arvore_olho import DICA
    from nucleo import idioma as I
    for cod in ("en", "es"):
        assert I._ler(cod).t(DICA) != DICA, cod
    assert [I._ler("en").t(s) for s in ("Mostrar", "Ocultar")] == ["Show", "Hide"]      # no espanhol é igual


def test_chapa_oculta_sai_da_vista_e_nao_vira_area_clicavel(j):
    from nucleo import chapas as CH
    from testes.test_arvore_features import XY, _ret
    m = j.proj.sap
    nome = _ret(m, XY, [(0, 0, 0), (1000, 0, 0), (1000, 500, 0), (0, 500, 0)])
    c = CH.nova(m.esboco, nome, 10.0, "A36")
    CH.reconstruir(m)
    j._modelo_mudou()
    j.desenhar()
    assert any(k.startswith(f"chapa_{c['nome']}") for k in j.vista.renderer.actors)
    j.alternar_oculto(("chapa", c["nome"]))
    assert not any(k.startswith(f"chapa_{c['nome']}") for k in j.vista.renderer.actors)
    v = j.modelo_visivel(m)
    assert not [a for a in v.areas.values() if a.get("chapa") == c["nome"]] and v.esboco["chapas"] == []
    assert CH.lista(m.esboco)                                                 # o modelo continua com a chapa
