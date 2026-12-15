"""Andaime na interface (15/dez): botão Andaime (retângulo → grade de vãos e níveis, tubo Ø48,3 × 3,2 ajustável),
clicar num tubo abre a feature inteira, Ajustar tubo (3 tubos juntos viram 2 ou 5), Remover tubo, Incluir tubo entre
dois nós e Treliça com 5 tubos — tudo pelo PropertyManager, ✓ e Ctrl+Z."""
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
    h = j.cm.paginas["2 Perfil"].h
    ws = [h.itemAt(i).widget() for i in range(h.count()) if h.itemAt(i).widget() is not None]
    nomes = [w.defaultAction().text() if hasattr(w, "defaultAction") and w.defaultAction() else
             ("|" if isinstance(w, QFrame) else "?") for w in ws]
    k = nomes.index("Lista de soldas")
    assert nomes[k + 1] == "|" and nomes[k + 2] == "Treliça"                  # divisória entre os grupos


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
