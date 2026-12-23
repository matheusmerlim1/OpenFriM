"""Andaime na interface (15/dez): botão Andaime (retângulo → grade de vãos e níveis, tubo Ø48,3 × 3,2 ajustável),
clicar num tubo abre a feature inteira, Ajustar tubo (3 tubos juntos viram 2 ou 5), Remover tubo, Incluir tubo entre
dois nós e Treliça com 5 tubos — tudo pelo PropertyManager, ✓ e Ctrl+Z."""
import pytest

from nucleo import esboco as S
from nucleo import trelica3d as T3
from testes.test_chapas import app, j  # noqa: F401

RET = [(0, 0, 0), (7500, 0, 0), (7500, 1200, 0), (0, 1200, 0)]


def _cliques(j, monkeypatch, linhas=(), ents=()):
    """A vista devolve, clique a clique, as linhas do esboço e as barras/nós dados."""
    fl, fe = list(linhas), list(ents)
    monkeypatch.setattr(j.esb, "linha_na_tela", lambda x, y, tol_px=10.0: fl.pop(0) if fl else None)
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: fe.pop(0) if fe else None)


def _barra(m, a, b):
    return next(f for f, x in m.barras.items() if {tuple(m.juntas[x["i"]]), tuple(m.juntas[x["j"]])} ==
                {tuple(map(float, a)), tuple(map(float, b))})


def _no(m, p):
    return next(n for n, c in m.juntas.items() if tuple(c) == tuple(map(float, p)))


def _andaime(j, monkeypatch):
    e = S.esboco_do_modelo(j.proj.sap)
    for k in range(4):
        S.nova_linha(e, RET[k], RET[(k + 1) % 4])
    j.ac_andaime.trigger()
    assert j.esb.ferr_solda == "andaime" and j.esb.pfs.valores()["diametro"] == 48.3
    _cliques(j, monkeypatch, [2])
    assert j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("altura", 4000.0)
    j.esb.pfs.definir("afastados", False)                                    # no eixo (afastados: test_andaime_afastado)
    assert len(j.esb.segmentos_previa()) == 62                                 # prévia = o que vai ser criado
    j.canto._ok()
    (t,) = e["trelicas"]
    return t


def test_andaime_criar_e_clicar_num_tubo_abre_tudo(j, monkeypatch):
    m = j.proj.sap
    t = _andaime(j, monkeypatch)
    assert t["tipo"] == "andaime" and len(t["barras"]) == 62 and len(m.restricoes) == 8
    j.ac_trelica.trigger()                                                    # outro botão, clique num tubo do andaime
    _cliques(j, monkeypatch, [], [t["barras"][5]])
    assert j.esb.clique_trelica(0, 0)
    assert j.esb.ferr_solda == "andaime" and j.esb._fs["editar"] == "Andaime-1"   # o conjunto todo, como um só
    j.esb.pfs.definir("diametro", 60.3)
    j.esb.pfs.definir("parede", 3.9)
    j.esb.aplicar_solda()
    assert {m.barras[f]["secao"] for f in t["barras"]} == {"TUBO 60.3x3.9"} and len(t["barras"]) == 62
    j.desfazer()
    assert {j.proj.sap.barras[f]["secao"] for f in S.esboco_do_modelo(j.proj.sap)["trelicas"][0]["barras"]} == \
           {"TUBO 48.3x3.2"}


def test_ajustar_remover_incluir_tubo(j, monkeypatch):
    m = j.proj.sap
    t = _andaime(j, monkeypatch)
    f = _barra(m, (0, 0, 0), (0, 0, 2000))
    j.ac_tubo.trigger()
    _cliques(j, monkeypatch, [], [f])
    assert j.esb.clique_tubo(0, 0)
    assert j.esb.pfs.valores()["tubos"] == 1 and j.esb.pfs.valores()["parede"] == 3.2   # mostra o tubo clicado
    j.esb.pfs.definir("tubos", 3)
    j.esb.aplicar_solda()
    f = _barra(m, (0, 0, 0), (0, 0, 2000))
    assert m.barras[f]["secao"] == "TUBO 48.3x3.2 x3" and j.esb.ferr_solda is None
    j.ac_tubo.trigger()                                                       # 3 tubos → 5, sem redesenhar
    _cliques(j, monkeypatch, [], [f])
    j.esb.clique_tubo(0, 0)
    assert j.esb.pfs.valores()["tubos"] == 3
    j.esb.pfs.definir("tubos", 5)
    j.esb.aplicar_solda()
    assert m.barras[_barra(m, (0, 0, 0), (0, 0, 2000))]["secao"] == "TUBO 48.3x3.2 x5"
    j.ac_remover_tubo.trigger()
    _cliques(j, monkeypatch, [], [_barra(m, (0, 0, 2000), (2500, 0, 2000)), _barra(m, (0, 0, 4000), (0, 1200, 4000))])
    j.esb.clique_tubo(0, 0)
    j.esb.clique_tubo(0, 0)
    j.esb.aplicar_solda()
    assert len(t["barras"]) == 60 and len(t["removidos"]) == 2
    j.ac_incluir_tubo.trigger()
    _cliques(j, monkeypatch, [], [_no(m, (0, 0, 2000)), _no(m, (2500, 1200, 2000))])
    assert j.esb.aplicar_solda() is False                                     # sem os dois nós: não faz nada
    j.esb.clique_tubo(0, 0)
    j.esb.clique_tubo(0, 0)
    j.esb.pfs.definir("papel", "planta")
    j.esb.aplicar_solda()
    assert len(t["barras"]) == 61 and t["extras"][0][1] == "planta"
    j.ac_andaime.trigger()                                                    # refazer: o que foi mexido fica
    _cliques(j, monkeypatch, [0])
    j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("nivel", 2000.0)
    j.esb.aplicar_solda()
    assert len(t["barras"]) == 61
    assert m.barras[_barra(m, (0, 0, 0), (0, 0, 2000))]["secao"] == "TUBO 48.3x3.2 x5"
    j.desfazer()
    j.desfazer()
    assert len(S.esboco_do_modelo(j.proj.sap)["trelicas"][0]["barras"]) == 60


def test_trelica_com_5_tubos_pela_interface(j, monkeypatch):
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (6000, 0, 0))
    j.ac_trelica.trigger()
    _cliques(j, monkeypatch, [0])
    j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("tubos", 5)
    j.esb.pfs.definir("b0", 800.0)
    j.esb.pfs.definir("h0", 800.0)
    j.esb.aplicar_solda()
    (t,) = e["trelicas"]
    assert t["tubos"] == 5 and isinstance(t["tubos"], int) and len(t["barras"]) == 30 + 35 + 60 + 10


def test_incluir_travessa_intermediaria_pelo_meio_das_longarinas(j, monkeypatch):
    """Pedido de 15/dez (demo): travessa intermediária no topo — clique no meio de uma longarina e da outra (sem nó
    ali): a longarina é dividida no meio, a travessa entra no andaime e fica ao refazer."""
    m = j.proj.sap
    t = _andaime(j, monkeypatch)
    l0, l1 = _barra(m, (0, 0, 4000), (2500, 0, 4000)), _barra(m, (0, 1200, 4000), (2500, 1200, 4000))
    T3.ajustar_tubos(m, [l0], 2, 48.3, 3.2)                                   # longarina em feixe: o ajuste fica nos 2 pedaços
    l0 = _barra(m, (0, 0, 4000), (2500, 0, 4000))
    j.ac_incluir_tubo.trigger()
    _cliques(j, monkeypatch, [], [None, l0, None, l1])                       # nó: nenhum; barra: a longarina
    j.esb.clique_tubo(0, 0)
    j.esb.clique_tubo(0, 0)
    assert j.esb.pfs.lb_sel.text() == f"meio da barra {l0} → meio da barra {l1}"
    j.esb.pfs.definir("papel", "travessa")
    assert j.esb.aplicar_solda()
    assert len(t["barras"]) == 62 + 1 + 2 and t["extras"] == [["1250_0_4000/1250_1200_4000", "travessa"]]
    assert _barra(m, (1250, 0, 4000), (1250, 1200, 4000)) and _barra(m, (0, 0, 4000), (1250, 0, 4000))
    j.ac_andaime.trigger()
    _cliques(j, monkeypatch, [0])
    j.esb.clique_trelica(0, 0)
    j.esb.aplicar_solda()                                                     # refazer: a travessa continua
    assert len(t["barras"]) == 65 and _barra(m, (1250, 0, 4000), (1250, 1200, 4000))
    assert {m.barras[_barra(m, a, b)]["secao"] for a, b in (((0, 0, 4000), (1250, 0, 4000)),
                                                             ((1250, 0, 4000), (2500, 0, 4000)))} == {"TUBO 48.3x3.2 x2"}


def test_apagar_pilar_pela_tabela_de_barras_fica_fora_ao_refazer(j, monkeypatch):
    """Pedido de 15/dez: cada peça do andaime pode ser apagada — inclusive pela tabela Barras (Remover): sai como
    tubo da feature e continua fora quando o andaime for refeito."""
    m = j.proj.sap
    t = _andaime(j, monkeypatch)
    f = _barra(m, (2500, 0, 2000), (2500, 0, 4000))                            # um pilar (montante)
    ed = j.editor
    ed.recarregar()
    linha = next(i for i in range(ed.t_barras.rowCount()) if int(ed.t_barras.texto(i, 0)) == f)
    ed.t_barras.selectRow(linha)
    ed._remover_barras()                                                     # botão "Remover selecionadas" (Barras)
    assert len(t["barras"]) == 61 and len(t["removidos"]) == 1
    j.ac_andaime.trigger()
    _cliques(j, monkeypatch, [0])
    j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("vao_l", 1200.0)
    j.esb.aplicar_solda()
    assert len(t["barras"]) == 61


def test_membro_estrutural_tubo_de_andaime_com_n_tubos(j):
    """Pedido de 15/dez: no Membro estrutural, o botão Tubo de andaime e quantos tubos a linha tem (feixe) — 3 tubos
    viram 2 ou 5 clicando na linha de novo; "Usar este perfil" traz de volta o nº de tubos da linha."""
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (0, 0, 3000))
    esb = j.esb
    esb.abrir_membro()
    assert not esb.pmb.bt_andaime.isChecked() and not esb.pmb.sp_tubos.isEnabled()
    esb.pmb.definir_andaime(3)
    assert not esb.pmb.cb_perfil.isEnabled() and esb.pmb.seletor.secao["Tubos"] == 3   # prévia 3D com 3 tubos
    esb._membro_sel([0])
    esb.aplicar_membro()
    (f,) = m.barras
    assert m.barras[f]["secao"] == "TUBO 48.3x3.2 x3" and m.secoes["TUBO 48.3x3.2 x3"]["Tubos"] == 3
    esb.abrir_membro()                                                        # clicar na linha de novo: 3 → 5
    esb.pmb.mostrar_atual(0, esb._linha_com_barra(0), m)
    esb.pmb.definir_andaime(None)
    assert esb.pmb.usar_atual() and esb.pmb.andaime() == (3, 48.3, 3.2)
    esb.pmb.sp_tubos.setValue(5)
    esb._membro_sel([0])
    esb.aplicar_membro()
    (f,) = m.barras
    assert m.barras[f]["secao"] == "TUBO 48.3x3.2 x5"


def test_andaime_cada_vao_pelo_property_manager(j, monkeypatch):
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    for k in range(4):
        S.nova_linha(e, RET[k], RET[(k + 1) % 4])
    j.ac_andaime.trigger()
    pf = j.esb.pfs
    assert not pf.campos["vaos_c"].isEnabled() and pf.campos["vao_c"].isEnabled()
    pf.definir("modo_c", "lista")
    assert pf.campos["vaos_c"].isEnabled() and not pf.campos["vao_c"].isEnabled()   # só o que vale no modo
    pf.definir("vaos_c", "3000; 1500; 3000")
    pf.definir("afastados", False)
    _cliques(j, monkeypatch, [0])
    j.esb.clique_trelica(0, 0)
    pf.definir("altura", 4000.0)
    j.canto._ok()
    (t,) = e["trelicas"]
    assert sorted({float(c[0]) for c in m.juntas.values()}) == [0, 3000, 4500, 7500]
    j.ac_andaime.trigger()                                                    # editar: o PropertyManager traz a lista
    _cliques(j, monkeypatch, [0])
    j.esb.clique_trelica(0, 0)
    assert pf.valores()["vaos_c"] == "3000;1500;3000" and pf.campos["vaos_c"].isEnabled()


def test_botao_contraventamento_e_divisoria_dos_grupos(j, monkeypatch):
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (0, 0, 4000))
    S.nova_linha(e, (2000, 0, 4000), (2000, 0, 0))
    j.ac_contrav.trigger()
    _cliques(j, monkeypatch, [0, 1])
    j.esb.clique_trelica(0, 0)
    j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("painel", 2000.0)
    assert len(j.esb.segmentos_previa()) == 3 + 4
    msgs = []
    monkeypatch.setattr(j, "log", lambda txt, *a, **k: msgs.append(txt))
    j.canto._ok()
    (t,) = e["trelicas"]
    assert t["tipo"] == "contrav" and len(t["barras"]) == 7
    assert any("tubo Ø48.3 × 3.2" in x for x in msgs) and not any("Pipe" in x for x in msgs)   # demo de 15/dez
    from PySide6.QtWidgets import QFrame

    def nomes(aba):
        h = j.cm.paginas[aba].h
        ws = [h.itemAt(i).widget() for i in range(h.count()) if h.itemAt(i).widget() is not None]
        return [w.defaultAction().text() if hasattr(w, "defaultAction") and w.defaultAction() else
                ("|" if isinstance(w, QFrame) else "?") for w in ws]
    n2, n3 = nomes("2 Perfil"), nomes("3 Treliça e pau de carga")   # pedido de 16/dez: aba própria
    assert "Treliça" not in n2 and n2[n2.index("Lista de soldas") + 1] == "|"
    assert n3 == ["Treliça", "Torre", "Andaime", "Plataforma", "Contraventamento", "Mão francesa", "Pega viga",
                  "Guarda-corpo", "Combinar em treliça", "|", "Ajustar tubo", "Remover tubo", "Incluir tubo", "|", "Cabo",
                  "|", "Verificar abraçadeiras"]   # 17/dez: + Pega viga; 18/dez: + Combinar; 22/dez: + Guarda-corpo


def test_feature_na_arvore_editar_e_excluir(j, monkeypatch):
    """Pedido de 15/dez: depois de criado, o Andaime fica na árvore da esquerda (como no FeatureManager) — duplo clique
    abre a configuração de novo, Del exclui com as barras."""
    m = j.proj.sap
    _andaime(j, monkeypatch)                                                  # a árvore se atualiza sozinha
    its = [it for it in j.arvore._todos() if it.data(0, 0x0100) == ("trelica", "Andaime-1")]
    assert len(its) == 1 and its[0].text(0).startswith("Andaime-1") and "62 barra(s)" in its[0].text(0)
    j.esb.ferr_solda = None
    j.arvore._duplo(its[0], 0)                                                # duplo clique: abre o PropertyManager
    assert j.esb.ferr_solda == "andaime" and j.esb._fs["editar"] == "Andaime-1"
    j.esb.pfs.definir("altura", 6000.0)
    j.esb.aplicar_solda()
    t = S.esboco_do_modelo(m)["trelicas"][0]
    assert t["altura"] == 6000.0 and max(c[2] for c in m.juntas.values()) == 6000.0
    j._arvore_excluir(("trelica", "Andaime-1"))                               # Del
    assert not S.esboco_do_modelo(m)["trelicas"] and not m.barras
    j.arvore.carregar(m)
    assert not [it for it in j.arvore._todos() if (it.data(0, 0x0100) or ("",))[0] == "trelica"]
    j.desfazer()
    assert len(S.esboco_do_modelo(j.proj.sap)["trelicas"]) == 1


def test_editando_andaime_clique_no_tubo_e_delete_tira(j, monkeypatch):
    """Pedido de 15/dez: com o andaime aberto para editar, clicar numa linha (tubo) e apertar Delete tira o tubo."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    m = j.proj.sap
    t = _andaime(j, monkeypatch)
    j.ac_andaime.trigger()
    _cliques(j, monkeypatch, [], [t["barras"][0], t["barras"][5]])
    assert j.esb.clique_trelica(0, 0) and j.esb._fs["editar"] == "Andaime-1"   # 1º clique: abre a feature
    assert j.esb.clique_trelica(0, 0)                                           # 2º: marca o tubo
    alvo = t["barras"][5]
    assert alvo in j.esb._fs["tubos_sel"] and "Delete tira" in j.esb.pfs.lb_sel.text()
    j.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Delete, Qt.NoModifier))
    assert len(t["barras"]) == 61 and len(m.barras) == 61 and j.esb.ferr_solda == "andaime"   # continua editando
    j.esb.pfs.definir("altura", 4000.0)
    j.esb.aplicar_solda()                                                       # ✓ refaz: o tubo continua fora
    assert len(S.esboco_do_modelo(m)["trelicas"][0]["barras"]) == 61
    j.desfazer()
    j.desfazer()
    assert len(S.esboco_do_modelo(j.proj.sap)["trelicas"][0]["barras"]) == 62


def test_painel_do_andaime_nao_corta_o_texto(j, monkeypatch):
    """Pedido de 15/dez: o PropertyManager do Andaime (listas longas) cortava o texto à direita."""
    from PySide6.QtWidgets import QApplication
    j.resize(1400, 800)
    j.show()
    _andaime(j, monkeypatch)
    j.ac_andaime.trigger()
    QApplication.processEvents()
    pfs = j.esb.pfs
    assert pfs.minimumSizeHint().width() < 520                                  # antes as listas passavam de 700


def test_torre_sobre_o_andaime_usando_o_topo_como_base(j, monkeypatch):
    """Pedido de 15/dez: Torre (ou Andaime) clicando num tubo do topo de um andaime — o contorno do topo vira a base
    e a torre sobe dali, presa nos nós do andaime, sem apoio novo; Esc antes do ✓ não deixa linhas sobrando."""
    import numpy as np
    from nucleo import andaime as A
    m = j.proj.sap
    t = _andaime(j, monkeypatch)                                               # 7,5 × 1,2 × 4 m
    topo = next(f for f in t["barras"] if m.juntas[m.barras[f]["i"]][2] == m.juntas[m.barras[f]["j"]][2] == 4000)
    cantos = A.contorno_barras(m, topo)
    assert len(cantos) == 4 and {tuple(c) for c in cantos} == {(x, y, 4000.0) for x in (0.0, 7500.0)
                                                                 for y in (0.0, 1200.0)}
    e = S.esboco_do_modelo(m)
    n_linhas, n_apoios = len(e["linhas"]), len(m.restricoes)
    j.ac_torre.trigger()
    _cliques(j, monkeypatch, [], [topo])
    assert j.esb.clique_trelica(0, 0) and len(e["linhas"]) == n_linhas + 4
    j.esb.fechar_solda()                                                       # Esc: a base copiada sai
    assert len(e["linhas"]) == n_linhas
    j.ac_torre.trigger()
    _cliques(j, monkeypatch, [], [topo])
    j.esb.clique_trelica(0, 0)
    j.esb.pfs.definir("altura", 3000.0)
    j.esb.pfs.definir("painel", 1500.0)
    assert j.esb.pfs.valores()["apoio"] == "nenhum" and j.esb.segmentos_previa()
    j.canto._ok()
    torre = next(x for x in e["trelicas"] if x["tipo"] == "torre")
    zs = [m.juntas[m.barras[f][q]][2] for f in torre["barras"] for q in ("i", "j")]
    assert min(zs) == 4000.0 and max(zs) == 7000.0 and len(m.restricoes) == n_apoios   # sobe do topo, sem apoio novo
    pes = {n for n, c in m.juntas.items() if c[2] == 4000.0}
    assert all(any(np.allclose(m.juntas[n], c) for n in pes) for c in cantos)  # mesmos nós do andaime (ligada)
    assert len([n for n, c in m.juntas.items() if np.allclose(c, cantos[0])]) == 1


def test_tubo_clicado_muda_de_cor(j, monkeypatch):
    """Pedido de 16/dez: a barra clicada no Ajustar tubo muda de cor (azul, mais grossa) em vez de só ganhar a
    bolinha; tirando a seleção ou fechando a ferramenta, volta ao normal."""
    m = j.proj.sap
    _andaime(j, monkeypatch)
    f = _barra(m, (0, 0, 0), (0, 0, 2000))
    j.ac_tubo.trigger()
    _cliques(j, monkeypatch, [], [f])
    j.esb.clique_tubo(0, 0)
    atores = j.vista.renderer.actors
    assert "solda_barras" in atores and "solda_sel" not in atores
    _cliques(j, monkeypatch, [], [f])
    j.esb.clique_tubo(0, 0)                                                   # clique de novo tira
    assert "solda_barras" not in j.vista.renderer.actors
    _cliques(j, monkeypatch, [], [f])
    j.esb.clique_tubo(0, 0)
    j.esb.fechar_solda()
    j.desenhar()
    assert "solda_barras" not in j.vista.renderer.actors


def test_incluir_tubo_mostra_o_tubo_antes_do_ok(j, monkeypatch):
    """Pedido de 16/dez: no Incluir tubo, com os dois pontos dados, a vista mostra o tubo que vai entrar (cilindro com o
    Ø do PropertyManager quando Estrutura: perfis está ligado; senão, a linha); some ao aplicar."""
    m = j.proj.sap
    _andaime(j, monkeypatch)
    j.ck_perfis.setChecked(True)
    j.ac_incluir_tubo.trigger()
    _cliques(j, monkeypatch, [], [_no(m, (0, 0, 2000)), _no(m, (2500, 1200, 2000))])
    j.esb.clique_tubo(0, 0)
    assert "tubo_novo" not in j.vista.renderer.actors                         # um ponto só: ainda não
    j.esb.clique_tubo(0, 0)
    ator = j.vista.renderer.actors["tubo_novo"]
    b = ator.GetBounds()
    assert b[5] - b[4] == pytest.approx(48.3, abs=2)                          # cilindro Ø48,3 deitado em Z = 2000
    j.ck_perfis.setChecked(False)
    j.desenhar()
    assert "tubo_novo" in j.vista.renderer.actors
    j.esb.aplicar_solda()
    j.desenhar()
    assert "tubo_novo" not in j.vista.renderer.actors


def test_contraventamento_reaproveita_pilar_de_outro(j, monkeypatch):
    """23/dez: "não consigo gerar um contraventamento com os dois tubos da frente porque ele seleciona o conjunto com
    o contraventamento, não o tubo separado" — a linha (pilar) de um contraventamento serve para outro; editar é
    clicando num tubo dele."""
    m = j.proj.sap
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (0, 0, 4000))
    S.nova_linha(e, (2000, 0, 4000), (2000, 0, 0))
    S.nova_linha(e, (0, 2000, 0), (0, 2000, 4000))
    j.ac_contrav.trigger()
    _cliques(j, monkeypatch, [0, 1])
    j.esb.clique_trelica(0, 0)
    j.esb.clique_trelica(0, 0)
    j.canto._ok()
    j.ac_contrav.trigger()
    _cliques(j, monkeypatch, [0, 2])                       # o pilar 0 já é do 1º contraventamento
    j.esb.clique_trelica(0, 0)
    assert not j.esb._fs.get("editar") and len(j.esb._fs["linhas"]) == 1
    j.esb.clique_trelica(0, 0)
    j.canto._ok()
    assert [t["tipo"] for t in e["trelicas"]] == ["contrav", "contrav"]
