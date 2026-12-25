"""Erro de 25/dez (usuários simulados, perfil SAP2000): combinações da norma geradas ANTES de criar o LIVE não o
incluíam e nada avisava — o LIVE com carga ficava fora de toda combinação e a análise/verificação rodavam sem ele.
Agora o Conferir entradas / Verificar modelo avisam o padrão com carga fora de toda combinação (direto ou por outra
combinação) e o Corrigir… leva ao painel Norma e parâmetros (Gerar combinações da norma)."""
from nucleo import conferir_entradas as CE
from nucleo import modelador as M
from nucleo import verificar_modelo as VM
from nucleo.conversor_sap import Padrao
from nucleo.normas import gerar_combinacoes
from nucleo.comparacao import aplicar_combinacoes
from testes.test_interface_solidworks import app, j  # noqa: F401


def _modelo():
    m = M.novo_modelo()
    m.secoes["T48"] = M.secao_parametrica("T48", "Pipe", "A36", 48.3, tw=3.2)
    n = [M.adicionar_no(m, x, 0, z) for x, z in ((0, 0), (0, 3000), (4000, 3000), (4000, 0))]
    fs = [M.adicionar_barra(m, n[k], n[k + 1], "T48") for k in range(3)]
    for k in (n[0], n[3]):
        M.definir_apoio(m, k, M.APOIOS["Engaste"])
    return m, fs


def _fora(itens):
    return [x for x in itens if "fora de toda combinação" in x["texto"]]


def test_combinacoes_geradas_antes_do_padrao_avisam():
    m, fs = _modelo()
    pp = next(iter(m.padroes))
    m.padroes[pp].tipo = "Dead"
    aplicar_combinacoes(m, gerar_combinacoes("NBR 8800:2008", m.padroes), marcar=True)   # combos antes do LIVE
    assert m.combos and not _fora(CE.conferir(m))
    m.padroes["LIVE"] = Padrao("LIVE", 0.0)
    m.padroes["LIVE"].tipo = "Live"
    assert not _fora(CE.conferir(m))                       # padrão vazio: só o aviso de padrão sem carga
    m.padroes["LIVE"].peso_proprio = 1.0
    assert not _fora(CE.conferir(m))                       # só o peso próprio não conta
    m.padroes["LIVE"].peso_proprio = 0.0
    M.carga_distribuida(m, "LIVE", fs[1], "Gravity", 5.0)
    (x,) = _fora(VM.verificar(m, rigidez=False))
    assert x["nivel"] == "aviso" and " LIVE " in x["texto"]
    assert CE.fora_das_combinacoes(m) == ["LIVE"]
    aplicar_combinacoes(m, gerar_combinacoes("NBR 8800:2008", m.padroes), marcar=True)   # gerou de novo
    assert not _fora(CE.conferir(m))


def test_padrao_por_outra_combinacao_e_sem_combinacao():
    m, fs = _modelo()
    m.padroes["SC"] = Padrao("SC", 0.0)
    M.carga_distribuida(m, "SC", fs[1], "Gravity", 2.0)
    assert CE.fora_das_combinacoes(m) == []                # sem combinação nenhuma: roda padrão por padrão
    pp = next(iter(m.padroes))
    m.combos["A"] = {"tipo": "Linear Add", "casos": [("SC", 1.0)]}
    m.combos["B"] = {"tipo": "Linear Add", "casos": [(pp, 1.0), ("A", 1.5)]}
    assert CE.fora_das_combinacoes(m) == []
    m.combos.pop("A")
    m.combos["B"]["casos"] = [(pp, 1.0)]
    assert CE.fora_das_combinacoes(m) == ["SC"]


def test_corrigir_leva_a_norma(j):  # noqa: F811
    from interface.janela.ir_para_correcao import alvo, destino, ir_para
    m, fs = _modelo()
    m.combos["A"] = {"tipo": "Linear Add", "casos": [(next(iter(m.padroes)), 1.0)]}
    m.padroes["LIVE"] = Padrao("LIVE", 0.0)
    M.carga_distribuida(m, "LIVE", fs[1], "Gravity", 5.0)
    (it,) = _fora(CE.conferir(m))
    assert alvo(it) == "norma" and "Norma e parâmetros" in destino(it)
    j.novo()
    assert ir_para(j, it) == "norma" and j.editor._edicao[0] == "Norma"
