"""Grupos do Membro estrutural (22/dez, como o SOLIDWORKS): o mesmo perfil em vários grupos, cada um com a sua
configuração (rotação, ponto de inserção, espelho, canto); Segmentos do caminho do grupo ativo (lista, remover,
destaque na vista); ✓ cria todos; salvar/abrir mantém; arquivo antigo abre como Grupo1; editar pela árvore reabre os
grupos; árvore mostra os grupos; Ctrl+Z volta tudo."""
import numpy as np
import pytest
import pyvista as pv
from PySide6.QtGui import QFontMetrics

from nucleo import esboco as S
from nucleo import modelador as MD
from nucleo.esboco_modelo import membro_grupos as MG
from testes.test_chapas import app, j  # noqa: F401

XZ = "Plano XZ (Y = 0)"
U = [((0, 0, 0), (0, 0, 1000)), ((0, 0, 1000), (1000, 0, 1000)), ((1000, 0, 1000), (1000, 0, 0))]


def _linhas(m):
    for a, b in U:
        S.adicionar_linha(m, np.array(a, float), np.array(b, float), XZ)
    return S.esboco_do_modelo(m)


def _ang(m):
    """{linha: ângulo da barra sobre ela}."""
    e = S.esboco_do_modelo(m)
    return {k: m.barras[S.barras_da_linha(m, ln)[0]]["ang"] for k, ln in enumerate(e["linhas"])}


def test_nucleo_dois_grupos_gravar_abrir_e_arquivo_antigo(tmp_path):
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = MD.novo_modelo()
    _linhas(m)
    r = MG.aplicar(m, "Membro1", "W200X26.6", [MG.grupo_novo("Grupo1", linhas=[0, 2]),
                                               MG.grupo_novo("Grupo2", 10, 90.0, linhas=[1])], "A36")
    assert len(r["novas"]) == 3 and _ang(m) == {0: 0.0, 1: 90.0, 2: 0.0}
    arq = tmp_path / "g.$2k"
    escrever_s2k(m, arq)
    e2 = S.esboco_do_modelo(ler_sap(arq))
    assert [(ln.get("membro"), ln.get("grupo")) for ln in e2["linhas"]] == \
        [("Membro1", "Grupo1"), ("Membro1", "Grupo2"), ("Membro1", "Grupo1")]
    assert [g["ang"] for g in e2["membros"][0]["grupos"]] == [0.0, 90.0]
    m3 = MD.novo_modelo()                                         # arquivo de antes dos grupos: sem as colunas
    _linhas(m3)
    S.membro_estrutural(m3, [0, 1, 2], "W200X26.6")
    escrever_s2k(m3, arq)
    e3 = S.esboco_do_modelo(ler_sap(arq))
    assert not any(ln.get("membro") for ln in e3["linhas"]) and not e3.get("membros")


def test_espelho_vira_rotacao_e_ponto_de_insercao():
    from nucleo.modelador import catalogo, secao_catalogo
    u = next(n for n, c in catalogo().items() if c.get("familia", "").startswith("U") or n.startswith("C1"))
    s = secao_catalogo(u, "A36")
    if s.get("Shape") == "Channel":                              # U: simétrico em cima/baixo → espelho vertical = 180°
        assert MG.efetivo(s, 1, 0.0, esp_v=True) == (7, 180.0)
        assert MG.efetivo(s, 1, 0.0, esp_h=True) == (7, 0.0)
    w = secao_catalogo("W200X26.6", "A36")
    assert MG.efetivo(w, 1, 30.0, esp_v=True) == (3, 30.0)        # W: só o ponto de inserção troca de lado


def _abrir(j):
    m = j.proj.sap
    _linhas(m)
    j.editor.recarregar()
    j._modelo_mudou()
    j.esb.abrir_membro("W200X26.6", modo="linhas")
    return m, j.esb, j.esb.pmb


def test_painel_grupos_trocar_excluir_e_ok(j):
    m, esb, pm = _abrir(j)
    esb._membro_sel([0, 2])
    pm.sp_ang.setValue(0)
    esb.gr_novo()
    assert pm.lista_grupos.count() == 2 and pm.gr_ativo == 1 and esb.sel == []
    esb._membro_sel([1, 2])                                       # L3 sai do Grupo1 (uma linha, um grupo)
    assert pm.gr[0]["linhas"] == [0] and pm.gr[1]["linhas"] == [1, 2]
    esb._membro_sel([1])
    pm.sp_ang.setValue(90)
    esb.gr_ativar(0)                                              # volta ao Grupo1: linhas e rotação dele
    assert esb.sel == [0] and pm.sp_ang.value() == 0 and pm.g_linhas.title().endswith("Grupo1")
    esb._membro_sel([0, 2])
    esb.gr_novo()
    assert esb.gr_excluir() and len(pm.gr) == 2 and pm.gr_ativo == 1   # excluir o grupo vazio
    assert pm.gr_ativo == 1 and esb.sel == [1] and pm.sp_ang.value() == 90
    n_hist = len(esb.historico)
    r = esb.aplicar_membro()
    assert r and not esb.membro and len(m.barras) == 3
    assert _ang(m) == {0: 0.0, 1: 90.0, 2: 0.0}
    j.arvore.carregar(m)
    textos = [it.text(0) for it in j.arvore._todos()]
    assert any("Grupo1 (2 barras, 0°)" in t for t in textos) and any("Grupo2 (1 barra, 90°)" in t for t in textos)
    j.desfazer()                                                  # Ctrl+Z: sem barras e sem o membro
    assert len(esb.historico) == n_hist and not j.proj.sap.barras
    assert not S.esboco_do_modelo(j.proj.sap).get("membros")


def test_editar_pela_arvore_reabre_todos_os_grupos(j):
    m, esb, pm = _abrir(j)
    esb._membro_sel([0, 2])
    esb.gr_novo()
    esb._membro_sel([1])
    pm.sp_ang.setValue(90)
    pm.ck_esp_v.setChecked(True)
    esb.aplicar_membro()
    j.arvore.carregar(m)
    it = next(i for i in j.arvore._todos() if "Grupo2" in i.text(0))
    j.arvore.itemDoubleClicked.emit(it, 0)
    assert esb.membro and [g["nome"] for g in pm.gr] == ["Grupo1", "Grupo2"]
    assert pm.gr[0]["linhas"] == [0, 2] and pm.gr[1]["linhas"] == [1] and pm.gr_ativo == 1
    assert pm.sp_ang.value() == 90 and pm.ck_esp_v.isChecked() and esb.sel == [1]
    pm.sp_ang.setValue(180)                                       # muda só o Grupo2 e grava de novo
    esb.aplicar_membro()
    assert _ang(m)[1] == pytest.approx(180.0) and _ang(m)[0] == 0.0
    assert len(S.esboco_do_modelo(m)["membros"]) == 1             # o mesmo membro (não duplica)


def test_membro_antigo_sem_grupo_abre_como_grupo1(j):
    m = j.proj.sap
    _linhas(m)
    S.membro_estrutural(m, [0, 1], "W200X26.6", ang=90.0)
    j.editor.recarregar()
    j._modelo_mudou()
    j.esb.editar_membro("W200X26.6", 10, 90.0)
    pm = j.esb.pmb
    assert [g["nome"] for g in pm.gr] == ["Grupo1"] and sorted(j.esb.sel) == [0, 1] and pm.sp_ang.value() == 90
    j.esb.cancelar_pm("membro")


def test_segmentos_do_caminho_lista_remove_e_destaca(j):
    from interface.esboco.acoes_grupos import COR_DESTAQUE
    m, esb, pm = _abrir(j)
    esb._membro_sel([0, 1, 2])
    assert [pm.lista.item(k).text().split("  (")[0] for k in range(pm.lista.count())] == \
        [f"L{k}@{S.esboco_do_modelo(m)['linhas'][k - 1].get('esboco') or XZ}" for k in (1, 2, 3)]
    it = pm.lista.item(1)
    pm.lista.itemClicked.emit(it)                                 # clicar no item: destaca a linha na vista
    j.desenhar()
    at = j.vista.renderer.actors.get("membro_destaque")
    assert at is not None and esb._seg_destaque == 1
    assert np.allclose(at.prop.color.float_rgb, pv.Color(COR_DESTAQUE).float_rgb, atol=0.01)
    P = np.asarray(at.mapper.dataset.points)
    assert np.allclose(P.min(axis=0), (0, 0, 1000)) and np.allclose(P.max(axis=0), (1000, 0, 1000))
    assert "L2" in pm.lb_atual.text() and "sem perfil" in pm.lb_atual.text()
    pm.lista.clearSelection()
    pm.lista.item(1).setSelected(True)
    pm.bt_remover.click()                                         # Remover (= Del / botão direito)
    assert esb.sel == [0, 2] and pm.lista.count() == 2 and esb._seg_destaque is None
    j.desenhar()
    assert "membro_destaque" not in j.vista.renderer.actors
    esb.gr_novo()
    esb._membro_sel([1])
    j.desenhar()
    at = j.vista.renderer.actors.get("membro_outros_grupos")       # o outro grupo aparece com a sua cor
    assert at is not None and len(at.mapper.dataset.points) == 4
    esb.cancelar_pm("membro")


def test_coordenadas_entram_no_grupo_ativo(j):
    m = j.proj.sap
    j.esb.abrir_membro("W200X26.6", modo="coord")
    pm = j.esb.pmb
    j.esb.gr_novo()
    pm.sp_ang.setValue(90)
    for e, v in zip(pm.e_p2, ("0", "0", "2000")):
        e.setText(v)
    r = j.esb.aplicar_membro(fechar=False)
    assert r and m.barras[r["novas"][0]]["ang"] == pytest.approx(90.0)
    e = S.esboco_do_modelo(m)
    ln = next(ln for ln in e["linhas"] if ln.get("membro"))
    assert ln["grupo"] == "Grupo2" and pm.gr[1]["linhas"]
    j.esb.cancelar_pm("membro")


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_painel_sem_texto_cortado(j, tema):
    from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QPushButton
    antes = j.tema
    j.definir_tema(tema)
    try:
        j.resize(1366, 768)
        j.show()
        _abrir(j)
        pm = j.esb.pmb
        j.esb._membro_sel([0, 1, 2])
        QApplication.processEvents()
        for g in (pm.g_grupos, pm.g_linhas, pm.g_canto):          # cabem na largura do painel (sem esticar)
            assert g.minimumSizeHint().width() <= pm.width(), g.title()
        for caixa in (pm.g_grupos, pm.g_linhas, pm.g_canto):
            for w in caixa.findChildren(QCheckBox) + caixa.findChildren(QPushButton):
                if w.isVisible() and w.text():
                    assert w.width() >= QFontMetrics(w.font()).horizontalAdvance(w.text()) + 8, w.text()
            for lb in caixa.findChildren(QLabel):
                if lb.isVisible() and lb.text() and not lb.wordWrap():
                    assert lb.width() >= lb.sizeHint().width() - 1, lb.text()
        for w in (pm.ck_esp_h, pm.ck_esp_v):
            assert w.width() >= QFontMetrics(w.font()).horizontalAdvance(w.text()) + 8, w.text()
        for k in range(pm.lista.count()):
            assert pm.lista.viewport().width() >= QFontMetrics(pm.lista.font()).horizontalAdvance(
                pm.lista.item(k).text())
        j.esb.cancelar_pm("membro")
    finally:
        j.definir_tema(antes)
