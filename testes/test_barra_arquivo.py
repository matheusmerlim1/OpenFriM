"""Barra de arquivo no estilo do SOLIDWORKS (pedido de 10/dez): ícones próprios (início, novo, abrir, salvar,
imprimir, desfazer, refazer, selecionar, rodar) e botões de voltar/continuar alterações que valem também para cargas."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from testes.test_area_pm import _grade, j  # noqa: E402,F401


def test_icones_desenhados_e_diferentes():
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])     # QPixmap precisa da aplicação
    from interface.icones_arquivo import NOMES, desenhar
    imgs = {}
    for n in NOMES:
        img = desenhar(n, 32).toImage()
        assert any(img.pixelColor(x, y).alpha() > 0 for x in range(32) for y in range(32)), n
        imgs[n] = tuple(img.pixel(x, y) for x in range(0, 32, 2) for y in range(0, 32, 2))
    assert len(set(imgs.values())) == len(NOMES)                    # nenhum ícone repetido
    with pytest.raises(KeyError):
        desenhar("nao-existe")


def test_barra_tem_os_botoes_na_ordem_e_com_menus(j):
    ac = j.acoes_arquivo
    assert list(ac) == ["inicio", "novo", "abrir", "salvar", "imprimir", "desfazer", "refazer", "selecionar", "rodar"]
    assert all(not a.icon().isNull() for a in ac.values())
    assert [x.text() for x in ac["salvar"].menu().actions()] == ["Salvar", "Salvar como…", "Exportar para o SAP2000…",
                                                                    "Exportar para o SOLIDWORKS (.sldprt)…"]
    assert ac["novo"].menu() is not None and ac["imprimir"].menu() is not None


def test_desfazer_e_refazer_uma_carga(j):
    m, n, br = _grade()
    j.proj.sap.__dict__.update(m.__dict__)
    j._modelo_mudou()
    j.esb.historico.clear()
    j._atualizar_desfazer()
    assert not j.acoes_arquivo["desfazer"].isEnabled() and not j.acoes_arquivo["refazer"].isEnabled()
    j.abrir_carga_clique("dist")
    j.pcc.definir("padrao", "SC")
    j.cc_definir_selecao([br["ab"]])
    j.pcc.definir("valor", 2.0)
    assert j.cc_aplicar()
    assert j.proj.sap.padroes["SC"].barras
    assert j.acoes_arquivo["desfazer"].isEnabled()
    j.acoes_arquivo["desfazer"].trigger()                         # ↶ volta: a carga some
    assert "SC" not in j.proj.sap.padroes or not j.proj.sap.padroes["SC"].barras
    assert j.acoes_arquivo["refazer"].isEnabled()
    j.acoes_arquivo["refazer"].trigger()                          # ↷ continua: a carga volta
    assert j.proj.sap.padroes["SC"].barras


def test_selecionar_no_esboco_e_inicio(j):
    j.esb.entrar(ferramenta="linha")
    j.acoes_arquivo["selecionar"].trigger()
    assert j.esb.ferramenta == "selecionar"
    j.esb.sair(True)
    j.camera("xy")
    j.acoes_arquivo["inicio"].trigger()
    assert j._camera == "iso"
