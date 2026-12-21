"""Tabela larga legível na memória (21/dez): colunas vazias saem, texto longo vira código com legenda, mais de
MAX_COLUNAS colunas parte em blocos com a 1ª coluna repetida (a tabela de chumbadores saiu com 22 colunas)."""
from nucleo.memoria_calculo.tabela_compacta import MAX_COLUNAS, compactar

LONGO = "4 × 5/8\" ASTM F1554 Gr 36, hef 400 mm (pré-concretado) em ressalto 300 × 300 × 300 mm"


def test_colunas_vazias_saem_e_texto_longo_vira_codigo():
    cols = ["Apoio", "Chumbador", "Nua", "Fendilhamento", "Razão"]
    lin = [["7", LONGO, "0,01", "–", "0,07"], ["9", LONGO, "0,02", "–", "0,05"], ["11", "curto", "0,0", "–", "0,01"]]
    blocos, leg = compactar(cols, lin)
    assert len(blocos) == 1
    c, ls = blocos[0]
    assert c == ["Apoio", "Chumbador", "Nua", "Razão"]                   # Fendilhamento só com "–" saiu
    assert [x[1] for x in ls] == ["(a)", "(a)", "(b)"]                    # repetido = um código só; coluna toda
    assert leg == [f"(a) Chumbador: {LONGO}", "(b) Chumbador: curto"]       # codificada (leitura uniforme)


def test_tabela_larga_parte_em_blocos_com_a_primeira_coluna():
    cols = ["Apoio"] + [f"C{k}" for k in range(20)]
    lin = [["7"] + [str(k) for k in range(20)], ["9"] + [str(k + 1) for k in range(20)]]
    blocos, leg = compactar(cols, lin)
    assert not leg and len(blocos) == 3
    assert all(c[0] == "Apoio" and len(c) <= MAX_COLUNAS for c, _ in blocos)
    assert sum(len(c) - 1 for c, _ in blocos) == 20                       # nenhuma coluna perdida
    assert blocos[1][1][1][0] == "9" and blocos[1][1][1][1] == str(MAX_COLUNAS - 1 + 1)


def test_tabela_estreita_fica_igual():
    cols, lin = ["Apoio", "Razão"], [["1", "0,5"]]
    assert compactar(cols, lin) == ([(cols, lin)], [])
