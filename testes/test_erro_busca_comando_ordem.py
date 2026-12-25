"""Erro de 25/dez (usuários simulados, perfil SAP2000): a busca de comando "Analisar" trazia primeiro "Analisar
abraçadeiras — Ferramentas" (ordem da faixa), e Enter executava o comando errado. Agora: atalho de busca exato,
nome igual ao digitado, nome que começa por ele, nome que tem as palavras, e só então os achados pela categoria."""
from interface.procurar_comando import ProcurarComando
from testes.test_interface_solidworks import app, j  # noqa: F401


def _nomes(d, txt):
    return [c.nome for c in d.encontrados(txt)]


def test_nome_exato_primeiro(j):  # noqa: F811
    d = ProcurarComando(j)
    try:
        r = _nomes(d, "Analisar")
        assert r[0] == "Analisar" and "Analisar abraçadeiras" in r
        assert _nomes(d, "analisar abraçadeiras")[0] == "Analisar abraçadeiras"
        r = _nomes(d, "relat")
        assert r[0].lower().startswith("relat")                 # começa pelo digitado antes de quem só contém
        assert set(_nomes(d, "Analisar")) == {c.nome for c in d.cmds if all(
            p in d._alvo[c.chave] for p in ["analisar"])}       # a mesma lista, só reordenada
    finally:
        d.close()
