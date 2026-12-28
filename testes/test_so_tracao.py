"""Lingas e cabos só de tração (22/dez): no .$2k com limite de compressão 0 (FRAME TENSION AND COMPRESSION
LIMITS — o SAP2000 aplica em caso não linear) e, nos resultados da análise linear, aviso de linga comprimida."""
import numpy as np

from nucleo import cabos as CB
from nucleo import icamento as I
from nucleo import modelador as M
from nucleo import so_tracao as ST
from nucleo.conversor_sap import ler_sap
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.projeto import Projeto
from testes.test_fadiga_icamento import _estrado


def _icamento():
    m, P = _estrado()
    ol = [P[(0, 0)], P[(6000, 0)], P[(0, 4000)], P[(6000, 4000)]]
    return I.montar(m, ol, ["DEAD"], I.PACOTE, skl=1.25)


def test_lingas_e_cabos_saem_com_limite_de_compressao_zero(tmp_path):
    n, r = _icamento()
    a, b = M.adicionar_no(n, 0, 0, 5000), M.adicionar_no(n, 0, 2000, 5000)
    f = M.adicionar_barra(n, a, b, I.SECAO)
    CB.definir(n, f)
    assert ST.barras(n) == sorted(r["lingas"] + [f])
    arq = tmp_path / "ic.$2k"
    escrever_s2k(n, arq, limpo=True)                       # o arquivo do SAP2000 também leva o limite
    txt = arq.read_text(encoding="utf-8")
    bloco = txt.split(f'TABLE:  "{ST.TABELA}"')[1].split("\n\n")[0]
    linhas = [x for x in bloco.splitlines() if "Frame=" in x]
    assert len(linhas) == 5 and all("TensLimit=No" in x and "CompLimit=Yes" in x and "Compression=0" in x
                                   for x in linhas)
    escrever_s2k(n, arq)
    m2 = ler_sap(arq)                                      # os próprios: sem o aviso de "limite ignorado"
    assert not any("tração/compressão" in x for x in m2.avisos)
    assert ST.barras(m2) == ST.barras(n)


def test_limite_de_outro_programa_lido(tmp_path):
    """erros-42: antes só avisava; agora a barra guarda o limite (vale nas rodadas de caso não linear,
    test_erro42_limites)."""
    m, _ = _estrado()
    arq = tmp_path / "x.$2k"
    escrever_s2k(m, arq, limpo=True)
    txt = arq.read_text(encoding="utf-8").replace(
        "END TABLE DATA", f'TABLE:  "{ST.TABELA}"\n   Frame=1   TensLimit=No   CompLimit=Yes   Compression=0\n\n'
        "END TABLE DATA")
    arq.write_text(txt, encoding="utf-8")
    lido = ler_sap(arq)
    assert not any("tração/compressão" in x for x in lido.avisos)
    assert [f for f, b in lido.barras.items() if b.get("limite") == (None, 0.0)] == [next(
        f for f in lido.barras if lido.nome_barra(f) == "1")]


def test_aviso_de_linga_comprimida_na_analise_linear(tmp_path):
    n, r = _icamento()
    pj = Projeto(tmp_path / "ic.$2k", tmp_path / "t", n)
    rod = pj.rodar(I.COMBOS["estatico"], "1a", "interno")
    assert not any("comprimid" in x for x in rod.avisos)
    n2, r2 = _icamento()
    for f in r2["lingas"]:                                 # barra comum na lista IcLingas (sem o elemento linga, que
        n2.barras[f].pop("linga")                          # afrouxa — test_lingas): o aviso continua valendo
        n2.barras[f].pop("cabo")
    _, P = _estrado()
    M.carga_nodal(n2, "DEAD", P[(3000, 4000)], (0, 0, 200000.0, 0, 0, 0))   # puxa a peça para cima do gancho
    pj2 = Projeto(tmp_path / "ic2.$2k", tmp_path / "t2", n2)
    rod2 = pj2.rodar(I.COMBOS["estatico"], "1a", "interno")
    _, mapa = pj2._entrada(I.COMBOS["estatico"])
    comp = ST.comprimidas(n2, mapa, rod2.passos[-1])
    assert comp and all(f in r2["lingas"] and P < 0 for f, P in comp)
    assert any("Linga/cabo comprimido" in x for x in rod2.avisos)
    assert ST.avisos(n2, mapa, rod2.passos, "flamb") == []
    assert np.isfinite([P for _, P in comp]).all()
