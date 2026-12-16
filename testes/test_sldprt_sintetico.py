"""Gerador de arquivos sintéticos (nucleo.sldprt.sintetico): o que ele grava é lido de volta pelo contêiner e pelo
leitor Parasolid — é a base dos demais testes de nucleo.sldprt."""
from nucleo.sldprt import container as C
from nucleo.sldprt import parasolid as X
from nucleo.sldprt import sintetico as S


def test_ff_so_na_primeira_ocorrencia_do_tipo():
    xt = S.xt_prisma([[(0, 0), (1, 0), (1, 1), (0, 1)]], 10)
    assert xt.startswith(S.CABECALHO)
    assert xt.count(b"\x00\x1d\xff") == 1                     # 8 pontos, só o 1º com 0xFF


def test_sldprt_ida_e_volta():
    xt = S.xt_prisma([("C", 0, 0, 5)], 10)
    dados = S.sldprt([xt], [{"nome": "I1", "comprimento": 10, "descricao": "BARRA Ø10", "quantidade": 1}],
                     {"Material": "Aço"})
    s = {x["nome"]: x["dados"] for x in C.secoes(dados)}
    assert X.particao(s["Contents/Config-0-Partition"]) == xt
    assert "BARRA".encode() in s["docProps/Config-0-Cutlist-Properties.xml"]
    assert "Aço".encode() in s["docProps/custom.xml"]
