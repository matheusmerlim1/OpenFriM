"""Campo "Buscar perfil" no Membro estrutural (pedido de 16/dez): digitar parte do nome lista os perfis de todas as
normas/tipos; escolher posiciona norma › tipo › tamanho."""
from interface import busca_perfil as B
from testes.test_chapas import app, j  # noqa: F401
from testes.test_soldagem_ui import _portico

GRUPOS = {"AISC": {"W": ["W250X32.7", "W310X38.7", "W150X13"], "HP": ["HP310X79"]},
          "Gerdau": {"W": ["W250X32.7", "W200X15"]}, "No modelo": {"Seções": ["W250X32.7", "TUBO 48"]}}


def test_procurar_ignora_espaco_maiuscula_e_poe_quem_comeca_primeiro():
    r = B.procurar(GRUPOS, "w 250")
    assert [i[0] for i in r] == ["W250X32.7"] and r[0][1] == "AISC"           # uma vez, grupo do catálogo
    assert {i[0] for i in B.procurar(GRUPOS, "310")} == {"HP310X79", "W310X38.7"}
    assert B.procurar(GRUPOS, "tubo")[0][1] == "No modelo"
    assert B.procurar(GRUPOS, "") == [] and B.procurar(GRUPOS, "zzz") == []
    assert B.procurar(GRUPOS, "w")[0][0].startswith("W")


def test_buscar_no_membro_estrutural_posiciona_norma_tipo_tamanho(j):
    _portico(j)
    j.esb.abrir_membro()
    pm = j.esb.pmb
    bp = pm.busca
    assert not bp.isHidden()
    bp.setText("w250x32")
    bp.textEdited.emit("w250x32")
    assert bp._itens and all("250" in i[0] for i in bp._itens)
    alvo = bp._itens[0]
    bp.comp.activated[str].emit(B.rotulo(alvo))
    assert pm.cb_perfil.currentText() == alvo[0] and pm.cb_norma.currentText() == alvo[1]
    assert pm.cb_tipo.currentText() == alvo[2] and bp.text() == ""
    bp.setText("hp")                                                          # Enter usa o primeiro da lista
    bp.textEdited.emit("hp")
    primeiro = bp._itens[0][0]
    bp.returnPressed.emit()
    assert pm.cb_perfil.currentText() == primeiro and primeiro.upper().startswith("HP")
