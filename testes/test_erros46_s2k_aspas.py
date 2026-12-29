"""Regressão (erros-46): texto com aspas e espaço juntos não voltava igual do .$2k — seção 'TUBO 1"' voltava
'TUBO 1', '"abc"' voltava 'abc', 'x"   y' voltava 'x'; tab e espaço não separável (\\xa0) iam crus e partiam o
campo. Agora: entre aspas quando tem qualquer espaço, vazio ou começa com aspas; aspa de dentro dobrada ("")."""
from nucleo import modelos_prontos as MP
from nucleo.conversor_sap import ler_sap
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.edicao.exportar_sap_tabelas import _linha, _v
from nucleo.leitor_s2k import ler_tabelas

TEXTOS = ['TUBO 1"', 'TUBO 1-1/2"', 'a"b', '"abc"', '"a b"', 'x"   y', 'a   b', ' a', 'b ', 'a\tb', 'tab\t',
          'a _', 'x=y z', 'C:\\x y\\z', '', '"', '""', '\xa0x', 'Seção "U" 3 x 1/8', 'Yes']


def test_texto_volta_igual(tmp_path):
    p = tmp_path / "t.$2k"
    linhas = ['TABLE:  "T"']
    for t in TEXTOS:
        linhas += [_linha(A=t, B=1.0), _linha(B=2.0, A=t, C="fim")]
    p.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    regs = ler_tabelas(p)["T"]
    assert len(regs) == 2 * len(TEXTOS)
    for k, t in enumerate(TEXTOS):
        assert regs[2 * k] == {"A": t, "B": 1.0}, t
        assert regs[2 * k + 1] == {"B": 2.0, "A": t, "C": "fim"}, t


def test_texto_simples_continua_cru():
    """Arquivo igual ao de antes para o que já voltava certo (nome sem espaço, 1/2", texto com espaço)."""
    assert _linha(A="W200x15", B='1/2"', C="a b") == '   A=W200x15   B=1/2"   C="a b"'
    assert _v("a b") == '"a b"' and _v("") == '""'


def test_arquivo_antigo_com_aspa_solta_le_como_antes(tmp_path):
    p = tmp_path / "v.$2k"
    p.write_text('TABLE:  "T"\n   A="TUBO 1""   B=1\n   A=""   B=2\n', encoding="utf-8")
    assert ler_tabelas(p)["T"] == [{"A": "TUBO 1", "B": 1.0}, {"A": "", "B": 2.0}]


def test_secao_com_polegada_ida_e_volta(tmp_path):
    """O Renomear recusa aspas (erros-45), mas o nome pode vir de fora (SOLIDWORKS, outro .$2k)."""
    m = MP.gerar("plataforma")
    velho = next(iter(m.secoes))
    novo = 'TUBO 1" "SCH 40"'
    m.secoes[novo] = dict(m.secoes.pop(velho), SectionName=novo)    # ex.: perfil vindo da lista de corte do SW
    for b in m.barras.values():
        if b["secao"] == velho:
            b["secao"] = novo
    m1 = ler_sap(escrever_s2k(m, tmp_path / "a.$2k"))
    assert novo in m1.secoes
    assert any(b["secao"] == novo for b in m1.barras.values())
    m2 = ler_sap(escrever_s2k(m1, tmp_path / "b.$2k"))
    assert set(m2.secoes) == set(m1.secoes)
