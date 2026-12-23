"""Ir para a correção (pedido de 23/dez: "depois de fazer uma análise e encontrar erro, permita ao clicar ele
direcionar para a aba ou recurso que precisa ser colocado ou editado"): cada linha do Verificar modelo ganha
"Corrigir…" (e o duplo clique) que troca a aba da faixa, abre o painel certo e deixa os nós/barras escolhidos; a dica
do botão diz para onde vai; o clique simples continua só mostrando na vista e a janela segue usável."""
from nucleo import modelador as M
from interface.janela import ir_para_correcao as IR
from interface.janela import verificar_modelo as JV
from testes import test_interface_solidworks as _TS
from testes.test_verificar_modelo_ui import _carregar

app, j = _TS.app, _TS.j                                              # fixtures da janela


def _aba(j):
    return j.cm.atual()


def _linha(d, trecho):
    return next(k for k, x in enumerate(d.itens) if trecho in x["texto"])


def test_mecanismo_vai_a_fixacao_com_os_nos_e_a_janela_continua(j, tmp_path):
    m, n, fs = _carregar(j, tmp_path, "Rótula (fixo)")
    d = JV.abrir_verificar(j)
    r = _linha(d, "giro em torno de X")
    b = d.tab.cellWidget(r, 3)
    assert b.isEnabled() and "Fixação" in b.toolTip() and b.text() == "Corrigir…"
    d.tab.setCurrentCell(r, 2)                                       # clique simples: só mostra (como antes)
    assert j.destaque[0] == "conferir" and j.cc_tipo is None
    b.click()
    assert _aba(j).startswith("5 ") and j.cc_tipo == "apoio"
    alvo = set(d.itens[r]["nos"])
    assert alvo and set(j.cc_sel) == alvo
    assert j.destaque[0] == "conferir" and set(j.destaque[1]) == alvo
    assert d.isVisible() and d.tab.rowCount() == len(d.itens)       # a lista continua aberta e usável
    d.bt_de_novo.click()
    assert d.tab.rowCount() == len(d.itens) and d.tab.cellWidget(0, 3) is not None
    d.close()


def test_duplo_clique_faz_o_mesmo(j, tmp_path):
    m, n, fs = _carregar(j, tmp_path)
    m.restricoes.clear()
    d = JV.abrir_verificar(j)
    r = _linha(d, "Nenhuma fixação")
    d.tab.cellDoubleClicked.emit(r, 2)
    assert _aba(j).startswith("5 ") and j.cc_tipo == "apoio"
    d.close()


def test_liberacoes_abrem_o_painel_barras(j, tmp_path):
    m, n, fs = _carregar(j, tmp_path)
    item = {"nivel": "erro", "tipo": "ligacao", "texto": f"Barra {fs[1]}: T liberada nas DUAS pontas",
            "nos": [n[1], n[2]], "barras": [fs[1]]}
    assert IR.ir_para(j, item) == "liberacoes"
    assert j.editor._edicao == ["Barras", ("barras", [fs[1]])] and _aba(j).startswith("2 ")
    assert j.barra_sel == fs[1]


def test_material_faltando_abre_materiais_com_as_barras(j, tmp_path):
    m, n, fs = _carregar(j, tmp_path)
    m.secoes["T48"]["Material"] = "XYZ"
    d = JV.abrir_verificar(j)
    r = _linha(d, "Perfil T48: material")
    assert "Materiais" in d.tab.cellWidget(r, 3).toolTip()
    assert d.corrigir(r) == "material"
    assert j.pm_ativo and j.pm.modo == "material" and set(j.pm.sel) == set(fs) and _aba(j).startswith("2 ")
    d.close()


def test_material_fora_do_usual_abre_o_material(j, tmp_path):
    m, n, fs = _carregar(j, tmp_path)
    nome = m.secoes["T48"]["Material"]
    item = {"nivel": "aviso", "tipo": "unidade", "texto": f"Material {nome}: Fy = 5 MPa fora do usual", "nos": [],
            "barras": []}
    assert IR.ir_para(j, item) == "material_editar"
    assert j.editor._edicao == ["Materiais", ("material", nome)]


def test_sem_perfil_abre_o_membro_estrutural_com_as_linhas(j, tmp_path):
    m, n, fs = _carregar(j, tmp_path)
    item = {"nivel": "erro", "tipo": "secao", "texto": "1 barra(s) sem perfil definido", "nos": [],
            "barras": [fs[0]]}
    assert IR.ir_para(j, item) == "perfil"
    assert j.esb.membro and _aba(j).startswith("2 ")
    from nucleo import esboco as S
    assert j.esb.sel and set(S.barras_das_linhas(m, j.esb.sel)) == {fs[0]}
    j.esb.fechar_membro(redesenhar=False)


def test_carga_abre_cargas_no_padrao(j, tmp_path):
    m, n, fs = _carregar(j, tmp_path)
    m.padroes["SC"].barras[0].trechos[0] = (0.0, 1.0, 0.0, 0.0)
    d = JV.abrir_verificar(j)
    r = _linha(d, "carga distribuída ZERO")
    assert d.corrigir(r) == "cargas"
    assert j.cc_tipo == "dist" and j._cc_par["padrao"] == "SC" and j.cc_sel == [fs[1]] and _aba(j).startswith("5 ")
    d.close()


def test_combinacao_vazia_abre_o_editor_da_combinacao(j, tmp_path):
    m, n, fs = _carregar(j, tmp_path)
    m.combos["VAZIA"] = {"tipo": "Linear Add", "aco": None, "casos": []}
    d = JV.abrir_verificar(j)
    r = _linha(d, "Combinação VAZIA vazia")
    vistos = []
    assert d.corrigir(r, preencher=lambda dlg: vistos.append(dlg) or False) == "combinacao"
    assert vistos and type(vistos[0]).__name__ == "DialogoCombinacao" and _aba(j).startswith("6 ")
    d.close()


def test_concreto_abre_a_secao_de_concreto(j, tmp_path):
    m, n, fs = _carregar(j, tmp_path)
    item = {"nivel": "erro", "tipo": "material", "texto": "Seção de concreto T48: aço da armadura CA-50 não definido",
            "nos": [], "barras": list(fs)}
    vistos = []
    assert IR.ir_para(j, item, lambda dlg: vistos.append(dlg) or False) == "concreto"
    assert vistos and type(vistos[0]).__name__ == "DialogoSecaoConcreto" and _aba(j).startswith("4 ")


def test_sapata_abre_o_painel_sapata_do_no(j, tmp_path):
    m, n, fs = _carregar(j, tmp_path)
    item = {"nivel": "aviso", "tipo": "apoio", "texto": f"sapata do nó {n[0]}: sem pilar no nó e sem a0 × b0",
            "nos": [n[0]], "barras": []}
    assert IR.ir_para(j, item) == "sapata"
    assert j.cc_tipo == "sapata" and j.cc_sel == [n[0]] and _aba(j).startswith("4 ")
    sem_apoio = dict(item, texto=f"sapata no nó {n[1]}, que não é apoio: ela não é verificada", nos=[n[1]])
    assert IR.ir_para(j, sem_apoio) == "fixacao" and j.cc_tipo == "apoio" and j.cc_sel == [n[1]]


def test_no_solto_area_link_e_barra_do_validar(j, tmp_path):
    m, n, fs = _carregar(j, tmp_path)
    solto = M.adicionar_no(m, 9000, 0, 0)
    d = JV.abrir_verificar(j)
    r = _linha(d, "nó(s) solto(s)")
    assert d.corrigir(r) == "nos" and j.editor._edicao == ["Nós", ("nos", [solto])] and _aba(j).startswith("1 ")
    d.close()
    base = {"nivel": "erro", "tipo": "modelo", "nos": [], "barras": []}
    assert IR.ir_para(j, dict(base, texto="área 3: nó inexistente")) == "areas"
    assert j.editor._edicao[0] == "Áreas"
    assert IR.ir_para(j, dict(base, texto="link L1: propriedade 'X' não definida")) == "link"
    assert j.pm_ativo and j.pm.modo == "link" and _aba(j).startswith("5 ")
    assert IR.ir_para(j, dict(base, texto=f"barra {fs[2]}: comprimento nulo")) == "barras"
    assert j.editor._edicao == ["Barras", ("barras", [fs[2]])]


def test_todo_item_do_verificar_tem_destino(j, tmp_path):
    """Modelo cheio de problemas: todo item gerado tem para onde ir (e a dica diz qual)."""
    m, n, fs = _carregar(j, tmp_path, "Rótula (fixo)")
    m.secoes["T48"]["Material"] = "XYZ"
    m.combos["VAZIA"] = {"tipo": "Linear Add", "aco": None, "casos": []}
    m.padroes["NADA"] = M.Padrao("NADA")
    M.adicionar_no(m, 9000, 0, 0)
    from nucleo import verificar_modelo as VM
    itens = VM.verificar(m) + VM.verificar(M.novo_modelo())
    assert len({x["tipo"] for x in itens}) >= 5
    for x in itens:
        assert IR.alvo(x) in IR.ALVOS and IR.destino(x), x


def test_diagnostico_barra_abre_o_membro_e_abracadeira(j, tmp_path, monkeypatch):
    m, n, fs = _carregar(j, tmp_path)
    from interface.janela import diagnostico as JD
    d = JD.DialogoDiagnostico(j)
    d.diag = {"falhas": [{"tipo": "barra", "barra": fs[1], "nome": str(fs[1]), "razao": 1.3, "combo": "C1",
                          "verificacao": "flexão", "sugestoes": []},
                         {"tipo": "abracadeira", "no": n[1], "nome": str(n[1]), "razao": 1.1, "combo": "C1",
                          "verificacao": "deslizamento"}]}
    d.tab.setRowCount(2)
    for i, x in enumerate(d.diag["falhas"]):
        d.tab.setCellWidget(i, len(JD.COLUNAS) - 1, d._botao_corrigir(i, x))
    assert "Membro estrutural" in d.tab.cellWidget(0, len(JD.COLUNAS) - 1).toolTip()
    assert d.corrigir(0) == "perfil_barra"
    assert j.barra_sel == fs[1] or j.esb.membro
    from nucleo import esboco as S
    assert j.esb.membro and set(S.barras_das_linhas(m, j.esb.sel)) == {fs[1]}
    j.esb.fechar_membro(redesenhar=False)
    chamadas = []
    monkeypatch.setattr(j, "escolher_abracadeira", lambda no: chamadas.append(("no", no)) or True)
    monkeypatch.setattr(j, "abracadeiras", lambda escolher=None: chamadas.append(("dlg", escolher)))
    assert d.corrigir(1) == "abracadeira" and chamadas[0] == ("no", n[1]) and _aba(j).startswith("3 ")
    d.close()


def test_dicas_e_botao_traduzidos(monkeypatch):
    """Inglês e espanhol: o botão, a dica de cada destino (Ir para: …) e a direção Normal à área."""
    from nucleo import idioma as I
    from nucleo.areas import NORMAL
    try:
        for cod, corrigir, ir in (("en", "Fix…", "Go to: "), ("es", "Corregir…", "Ir a: ")):
            monkeypatch.setenv("OPENFRIM_IDIOMA", cod)
            I.carregar()
            assert I.texto("Corrigir…") == corrigir and I.texto(NORMAL) != NORMAL
            for onde, _ in IR.ALVOS.values():
                tr = I.texto(f"Ir para: {onde}")
                assert tr.startswith(ir) and tr != f"Ir para: {onde}", (cod, onde, tr)
                assert I.texto(onde) != onde, (cod, onde)
    finally:
        monkeypatch.delenv("OPENFRIM_IDIOMA", raising=False)
        I.definir("pt")
