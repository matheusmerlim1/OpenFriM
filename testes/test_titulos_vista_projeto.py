"""Título da vista editado (duplo clique, 16/dez) gravado no projeto: salvar e abrir mantém o título; arquivo antigo
(sem a tabela) abre sem título editado; títulos com espaço, aspas ou só algarismos voltam iguais; editar marca o
projeto como modificado; a atualização pelo arquivo de origem leva os títulos."""
from nucleo import modelador as M
from nucleo import titulos_vista as TV
from nucleo.leitor_s2k import ler_tabelas
from nucleo.sap.leitura import ler_sap
from testes.test_simulacoes import app, j  # noqa: F401
from testes.test_titulo_vista import _aberto, _editar


def _m():
    m = M.novo_modelo()
    M.adicionar_barra(m, M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 1000), M.secao_para(m, "W150X29.8"))
    return m


def test_titulos_vao_e_voltam_no_s2k(tmp_path):
    m = _m()
    m.titulos_vista = {("Modelo — cor por perfil", ""): 'Pórtico "A" — 1ª fase; 50%',
                       ("Cargas (todas)", "COMB 1"): "123"}
    arq = M.escrever_s2k(m, tmp_path / "p.$2k")
    assert len(ler_tabelas(arq)[TV.TABELA]) == 2
    assert ler_sap(arq).titulos_vista == m.titulos_vista


def test_arquivo_antigo_sem_tabela_abre_sem_titulos(tmp_path):
    arq = M.escrever_s2k(_m(), tmp_path / "antigo.$2k")
    assert TV.TABELA not in ler_tabelas(arq)                          # nada editado: tabela não é gravada
    m = ler_sap(arq)
    assert m.titulos_vista == {} and TV.titulos(m) is m.titulos_vista
    assert TV.ler_s2k(None) == {} and TV.ler_s2k([{"Vista": "~X", "Combo": "~", "Titulo": "~"}]) == {}


def test_titulo_editado_fica_no_projeto_salvo_e_reaberto(j, tmp_path):
    xy = _aberto(j, tmp_path)
    auto = j._cab_atual
    j.modificado = False
    _editar(j, xy, "Contraventamento — vista geral")
    assert j.modificado and j.proj.sap.titulos_vista                   # editar = projeto modificado
    arq = j.salvar()
    j.abrir(str(arq))
    j.desenhar()
    assert j._cab_atual == "Contraventamento — vista geral" and not j.modificado
    j.titulo_automatico()                                              # voltar ao automático também vai no arquivo
    assert j._cab_atual == auto and j.modificado and j.proj.sap.titulos_vista == {}
    j.abrir(str(j.salvar()))
    j.desenhar()
    assert j._cab_atual == auto


def test_atualizar_pela_origem_leva_os_titulos():
    from nucleo import origem as O
    velho, novo = _m(), _m()
    velho.titulos_vista = {("Modelo", ""): "Meu título"}
    O.atualizar(velho, novo)
    assert novo.titulos_vista == {("Modelo", ""): "Meu título"}
