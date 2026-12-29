"""Prancha geral na interface do detalhamento: a folha 3 com as vistas, eixos e quantidades; arrastar a malha de eixos
e editar os rótulos; Cores por perfil e Rótulos das barras (liga/desliga com desfazer); Chamada de detalhe e Nota com
chamada (colocar, arrastar, editar, apagar, desfazer); Nova folha › Prancha geral; duplicar a prancha."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from interface.detalhe import acoes, acoes_folhas as AF  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")    # folha única: test_detalhe_unica

app, j = _U.app, _U.j                                       # fixtures


def _geral(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    k = [f.tipo for f in ed.des.folhas].index("geral")
    ed.mostrar_folha(k)
    return ed, k


def test_prancha_geral_na_tela_e_eixos_editaveis(j, tmp_path):
    ed, k = _geral(j, tmp_path)
    assert ed.abas.tabText(k) == "Folha 3"
    its = ed.cena.itens
    for vid in ("g:portico", "g:iso", "g:superior", "g:lateral"):
        assert "vista:" + vid in its
    assert "tabela:quant" in its and "campo:obra" in its and "campo:numero" in its
    gx = its["cota:g:superior:gx"]
    assert gx.parentItem() is its["vista:g:superior"]            # a malha anda com a vista
    gx._ini_dados = dict(gx.dados)
    gx.arrastar_cota(0.0, 5.0)                                    # para cima: bolhas mais longe
    ed.soltou(gx)
    assert ed.estado["cotas"]["g:superior:gx"]["lado"] == pytest.approx(gx._ini_dados["lado"] + 5)
    ed.pedir_texto = lambda *a: "E1, E2, E3"
    ed.duplo(ed.cena.itens["cota:g:superior:gx"])
    txt = [p[4] for p in ed.cena.itens["cota:g:superior:gx"].prims if p[0] == "t"]
    assert txt == ["E1", "E2", "E3"]
    ed.pedir_texto = lambda *a: "GALPÃO TESTE"
    ed.duplo(ed.cena.itens["campo:obra"])                         # faixa OBRA = campo Projeto
    assert ed.des.folhas[k].campos["projeto"] == "GALPÃO TESTE" == ed.des.folhas[0].campos["projeto"]
    ed.cena.clearSelection()
    ed.cena.itens["cota:g:superior:gx"].setSelected(True)
    ed._tecla(0x01000007)                                         # Delete: a malha fica oculta
    assert "cota:g:superior:gx" not in ed.cena.itens
    ed.desfazer()
    assert "cota:g:superior:gx" in ed.cena.itens


def test_cores_e_rotulos_liga_desliga(j, tmp_path):
    ed, k = _geral(j, tmp_path)

    def lcs():
        return [p for it in ed.cena.itens.values() if it.tipo == "vista" for p in it.prims if p[0] == "lc"]
    assert not lcs()
    acoes.opcao(ed, "cores")
    assert lcs() and ed.estado["opcoes"]["cores"] is True
    assert any(p[0] == "lc" for p in ed.cena.itens["tabela:quant"].prims)
    acoes.opcao(ed, "rotulos")
    assert "cota:g:portico:rot" in ed.cena.itens
    ed.desfazer()
    ed.desfazer()
    assert not lcs() and "cota:g:portico:rot" not in ed.cena.itens
    ed.mostrar_folha(0)
    acoes.opcao(ed, "cores", True)                                # vale em todas as folhas
    assert lcs()


def test_chamadas_colocar_arrastar_editar_apagar(j, tmp_path):
    ed, k = _geral(j, tmp_path)
    ed.ferramentas.ativar("detalhe")
    ed.ferramentas.clique_papel(100.0, 150.0)
    ed.ferramentas.clique_papel(140.0, 150.0)
    ch = ed.estado["chamadas"]
    assert [c["numero"] for c in ch] == ["A", "B"] and ch[0]["folha"] == ed.des.folhas[k].id   # letras, como no SW
    it = ed.cena.itens["chamada:1"]
    it._ini_dados = dict(it.dados)
    it.dados["pos"] = [it.dados["pos"][0] + 10, it.dados["pos"][1] + 5]
    ed.soltou(it)
    assert ed.estado["chamadas"][0]["pos"] == pytest.approx([126.0, 167.0])
    assert ed.estado["chamadas"][0]["ponta"] == pytest.approx([100.0, 150.0])       # a ponta fica
    ed.pedir_texto = lambda *a: "C"
    ed.duplo(ed.cena.itens["chamada:1"])
    assert ed.estado["chamadas"][0]["numero"] == "C"
    ed.ferramentas.ativar("chamada", "#c62828")
    ed.pedir_texto = lambda *a: "VER DETALHE A"
    ed.ferramentas.clique_papel(60.0, 60.0)
    nota = ed.cena.itens["chamada:3"]
    assert nota.g.cor == "#c62828" and [p[4] for p in nota.prims if p[0] == "t"] == ["VER DETALHE A"]
    ed.cena.clearSelection()
    nota.setSelected(True)
    ed._tecla(0x01000007)
    assert "chamada:3" not in ed.cena.itens and len(ed.estado["chamadas"]) == 2
    ed.desfazer()
    assert "chamada:3" in ed.cena.itens


def test_nova_prancha_geral_e_duplicar(j, tmp_path):
    ed, k = _geral(j, tmp_path)
    acoes.nova_chamada(ed, ed.des.folhas[k].id, "detalhe", (90.0, 90.0))
    fid = AF.nova_folha(ed, "geral")
    assert ed.des.folhas[ed.k].tipo == "geral" and ed.des.folhas[ed.k].id == fid
    # erros-44: a 2ª prancha tem vistas próprias (antes as mesmas "g:…" da folha 3 — editar uma mexia na outra)
    assert [v.id for v in ed.des.folhas[ed.k].vistas][:2] == [f"{fid}/g:portico", f"{fid}/g:iso"]
    nid = AF.duplicar_folha(ed, ed.des.folhas[k].id)               # cópia: vistas do usuário com o mesmo tipo
    fo = next(f for f in ed.des.folhas if f.id == nid)
    assert fo.tipo == "branca" and [v.nome for v in fo.vistas] == ["lateral", "iso", "superior", "lateral"]
    assert [c["folha"] for c in ed.estado["chamadas"]] == [ed.des.folhas[k].id, nid]
