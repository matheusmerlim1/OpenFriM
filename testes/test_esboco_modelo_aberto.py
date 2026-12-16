"""Modelo já pronto aberto (pedido de 16/dez: "ao abrir um modelo de referência já criado, permita editar o sketch
desse modelo"): projeto salvo, SAP2000 .s2k, IGES, SOLIDWORKS e modelo pronto mostram as linhas das barras como
esboço na árvore; duplo clique ou botão direito › Editar abre; mover a ponta de uma linha com perfil leva a barra."""
import copy
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6 import QtWidgets  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402

from nucleo import esboco as S  # noqa: E402
from nucleo import modelos_prontos as MP  # noqa: E402
from nucleo.esboco_modelo import esbocos as ES  # noqa: E402
from nucleo.esboco_modelo.adotar import adotar, plano_comum  # noqa: E402
from nucleo.modelador import importar_linhas, novo_modelo, secao_catalogo  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

XY, XZ = "Plano XY (Z = 0)", "Plano XZ (Y = 0)"


def _modelo(linhas, perfil="W250X32.7"):
    m = novo_modelo()
    m.secoes[perfil] = secao_catalogo(perfil, "A36" if "A36" in m.materiais else next(iter(m.materiais)))
    importar_linhas(m, [(np.array(a, float), np.array(b, float)) for a, b in linhas], perfil)
    return m


# ---- núcleo ------------------------------------------------------------------------------------------------------
def test_portico_plano_vira_um_esboco_e_adotar_de_novo_nao_repete():
    m = MP.gerar("portico", None)
    assert adotar(m) == ["Esboço1"]
    e = m.esboco
    assert ES.lista(e) == [{"nome": "Esboço1", "plano": XZ}]
    assert len(e["linhas"]) == len(m.barras) and all(ln["esboco"] == "Esboço1" and ln["plano"] == XZ and ln["perfil"]
                                                     for ln in e["linhas"])
    assert adotar(m) == [] and len(ES.lista(e)) == 1 and len(e["linhas"]) == len(m.barras)


def test_modelo_espacial_vai_para_o_esboco_3d():
    m = MP.gerar("predio", {"vaos_x": 2, "vaos_y": 1, "pavimentos": 2})
    assert adotar(m) == [S.ESBOCO_3D]
    assert not ES.lista(m.esboco)
    assert {ln["plano"] for ln in m.esboco["linhas"]} == {S.ESBOCO_3D}
    assert all(not ln.get("esboco") for ln in m.esboco["linhas"])


def test_plano_fora_da_origem_cria_o_plano_na_cota():
    m = _modelo([((0, 2000, 0), (0, 2000, 3000)), ((0, 2000, 3000), (4000, 2000, 3000))])
    nome, = adotar(m)
    assert ES.plano_de(m.esboco, nome) == "Plano XZ (Y = 2000)"
    assert "Plano XZ (Y = 2000)" in [p.nome for p in S.planos_do_modelo(m)]
    assert plano_comum(m, [(0, 2000, 0), (5, 2000, 9)]) == "Plano XZ (Y = 2000)"      # agora já existe: não repete
    assert plano_comum(m, [(0, 0, 0), (1000, 1000, 1000), (0, 1000, 0)]) is None       # plano inclinado


def test_cada_origem_vira_um_esboco_e_o_que_ja_tem_esboco_nao_muda():
    m = novo_modelo()
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (0, 0, 3000), "IGES a: Esboço 1")
    S.nova_linha(e, (0, 0, 3000), (5000, 0, 3000), "IGES a: Esboço 1")
    S.nova_linha(e, (0, 0, 0), (5000, 0, 0), "IGES a: Esboço 2")
    feito = ES.novo(e, XY)
    S.nova_linha(e, (0, 0, 0), (0, 900, 0), XY)["esboco"] = feito
    solta = S.nova_linha(e, (0, 0, 0), (900, 900, 0), XY)                # desenhada aqui, plano de verdade
    assert adotar(m) == ["Esboço2", "Esboço3"]
    assert [ln.get("esboco") for ln in e["linhas"]] == ["Esboço2", "Esboço2", "Esboço3", "Esboço1", None]
    assert solta["plano"] == XY and "esboco" not in solta


def test_salvar_e_abrir_de_novo_mantem_esbocos_e_esboco_3d(tmp_path):
    m = MP.gerar("predio", {"vaos_x": 1, "vaos_y": 1, "pavimentos": 1})
    S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (0, -900, 0), "Modelo")        # linha solta plana à parte
    adotar(m)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "m - opensees", m)
    p.salvar()
    m2 = Projeto.abrir(tmp_path / "m.$2k").sap
    assert adotar(m2) == []
    assert ES.lista(m2.esboco) == ES.lista(m.esboco)
    chave = [(ln["plano"], ln.get("esboco"), ln["perfil"]) for ln in m.esboco["linhas"]]
    assert [(ln["plano"], ln.get("esboco"), ln["perfil"]) for ln in m2.esboco["linhas"]] == chave


def test_linhas_das_barras_mantem_as_regras():
    """Linha sem perfil exatamente sobre a barra ganha o perfil; linha com perfil que cobre barras não repete."""
    m = _modelo([((0, 0, 0), (3000, 0, 0)), ((3000, 0, 0), (6000, 0, 0)), ((0, 0, 0), (0, 0, 3000))])
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (6000, 0, 0), XY, "W250X32.7")                    # cobre as duas barras de baixo
    sem = S.nova_linha(e, (0, 0, 0), (0, 0, 3000), XZ)
    assert S.linhas_das_barras(m) == 0
    assert sem["perfil"] == "W250X32.7" and len(e["linhas"]) == 2
    S.nova_linha(e, (0, 0, 0), (0, 0, 0), XY, "nula")                             # linha nula não atrapalha
    assert S.linhas_das_barras(m) == 0


# ---- interface ---------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    yield j
    j.modificado = False
    j.close()


def _item(j, chave):
    return next((it for it in j.arvore._todos() if it.data(0, Qt.UserRole) == chave), None)


def _mover_ponta(j, k, valor):
    ln = j.esb.linhas[k]
    j.esb.selecionar([], [f"L{ln['id']}.b"])
    assert j.esb.mudar_ponto(valor)


def test_modelo_pronto_abre_esboco_pela_arvore_e_a_barra_acompanha(j):
    j.novo("portico")
    it = _item(j, ("esboco", "Esboço1"))
    assert it is not None and "Editar esboço" in [a.text() for a in j.arvore.montar_menu(None, it).actions()]
    j.arvore._duplo(it, 0)
    assert j.esb.ativo and j.esb.esboco_nome == "Esboço1" and not j.esb._esboco_novo
    m = j.proj.sap
    k = next(k for k, ln in enumerate(j.esb.linhas) if ln["b"][2] > 0 and ln["a"][2] == 0)   # um pilar
    assert j.esb._meu(j.esb.linhas[k])
    alvo = j.esb.linhas[k]["b"] + np.array([0, 0, 250.0])
    _mover_ponta(j, k, j.esb.plano.para_2d(alvo))
    assert any(np.allclose(q, alvo) for q in m.juntas.values())                    # o nó (e a barra) foi junto
    j.esb.sair(True)
    assert _item(j, ("esboco", "Esboço1")) is not None and not j.esb.ativo


def test_s2k_aberto_tem_o_esboco_e_nao_fica_modificado(j, tmp_path):
    from nucleo.modelador import exportar_sap
    m = MP.gerar("portico", None)
    exportar_sap(copy.deepcopy(m), tmp_path / "p.s2k")
    j.abrir(str(tmp_path / "p.s2k"))
    assert _item(j, ("esboco", "Esboço1")) is not None and not j.modificado
    j._arvore_editar(("esboco", "Esboço1"))
    assert j.esb.ativo and j.esb.esboco_nome == "Esboço1"
    j.esb.sair(True)


def test_iges_cada_esboco_do_arquivo_vira_um_esboco(j, tmp_path):
    from testes.test_iges import _iges
    ents = [(110, 0, [0, 0, 0, 0, 0, 3000], 0), (110, 0, [0, 0, 3000, 6000, 0, 3000], 0),
            (110, 0, [6000, 0, 0, 6000, 0, 3000], 0), (110, 0, [0, 0, 1500, 6000, 0, 1500], 0),
            (402, 16, [3, 1, 3, 5], 0), (402, 16, [1, 7], 0)]
    (tmp_path / "x.igs").write_text(_iges(ents), encoding="latin-1")
    j.importar_iges(str(tmp_path / "x.igs"), "W250X32.7", [0], 50.0)
    assert _item(j, ("esboco", "Esboço1")) is not None and _item(j, ("esboco", "Esboço2")) is not None
    assert j.esb.editar_esboco("Esboço2") and j.esb.esboco_nome == "Esboço2"
    j.esb.sair(True)


def test_solidworks_espacial_abre_no_esboco_3d_e_a_barra_acompanha(j, tmp_path):
    from testes.test_leitor_sw import I, _corte, _dados
    pts = [([0, 0, 0], [0, 0, 3000]), ([0, 0, 3000], [4000, 0, 3000]), ([4000, 0, 3000], [4000, 0, 0]),
           ([0, 2000, 3000], [4000, 2000, 3000])]
    barras = [{"a": a, "b": b, "corte": _corte(I, a, b, 0.0)} for a, b in pts]
    j.importar_sw(str(tmp_path / "V.SLDPRT"), novo=True, dados=_dados(I, barras, perfil="I200"), vertical="Z")
    it = _item(j, ("plano", S.ESBOCO_3D))
    assert it is not None and it.text(0).startswith(S.ESBOCO_3D)
    assert "Editar esboço" in [a.text() for a in j.arvore.montar_menu(None, it).actions()]
    j.arvore._duplo(it, 0)
    assert j.esb.ativo and j.esb.modo3d
    k = next(k for k, ln in enumerate(j.esb.linhas) if ln["a"][1] == 2000)
    alvo = j.esb.linhas[k]["b"] + np.array([0, 0, 300.0])
    _mover_ponta(j, k, alvo)
    assert any(np.allclose(q, alvo) for q in j.proj.sap.juntas.values())
    j.esb.sair(True)


def test_andaime_grande_abre_rapido_e_com_ids_unicos():
    """Regressão (16/dez): adotar num andaime de milhares de tubos levava 8 s — nova_linha chamava garantir() a cada
    linha (O(n²)) e cada barra era testada contra todas as linhas. Grade 3D de 3 000+ barras tem de sair em < 3 s."""
    import time
    n = 14
    pts = {(x * 1000.0, y * 1000.0, z * 2000.0) for x in range(n) for y in range(n) for z in range(6)}
    linhas = [(p, (p[0] + d[0], p[1] + d[1], p[2] + d[2])) for p in pts
              for d in ((1000, 0, 0), (0, 1000, 0), (0, 0, 2000)) if (p[0] + d[0], p[1] + d[1], p[2] + d[2]) in pts]
    m = _modelo(linhas)
    assert len(m.barras) > 3000
    t = time.time()
    assert adotar(m, 1.0) == [S.ESBOCO_3D]
    assert time.time() - t < 3.0
    ids = [ln["id"] for ln in m.esboco["linhas"]]
    assert len(ids) == len(set(ids)) and len(ids) == len(m.barras)
    assert m.esboco["prox_id"] > max(ids) and all(ln["perfil"] for ln in m.esboco["linhas"])
