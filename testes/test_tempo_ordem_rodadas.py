"""Rodada 13 de tempo (23/dez): desde a 1ª ordem em threads (rodada 10) proj.rodadas recebia as combinações na ordem
em que as threads terminavam — a tabela de reações da memória (secao_resultados._reacoes), as tabelas, o relatório e
o diagnóstico mudavam entre dois F5 iguais. Agora tudo sai na ordem das combinações do modelo (projeto_rodadas.ordem):
o F5 com as threads terminando ao contrário dá o MESMO document.xml e as mesmas tabelas."""
import zipfile

from nucleo import cache_disco as CD, paralelo as PA, projeto_rodadas as PR, superposicao as SP
from nucleo import tabelas_sap
from testes.test_memoria_mc import portico
from testes.test_simulacoes import analisar, app, j  # noqa: F401


def _xml(arq):
    with zipfile.ZipFile(arq) as z:
        return z.read("word/document.xml")


def _ao_contrario(func, itens, n, progresso=None):
    """paralelo.mapear com as threads terminando na ordem inversa (a última combinação grava primeiro)."""
    out = {k: func(itens[k]) for k in reversed(range(len(itens)))}
    return [out[k] for k in range(len(itens))]


def _modelo(proj):
    return list(dict.fromkeys([*proj.sap.combos, *proj.sap.padroes]))


def _tabelas(j):
    """Tabelas de resultados (aba e exportações excel/csv) e as de todas as rodadas do projeto, como texto."""
    return repr(j.tabelas_resultados()) + repr(tabelas_sap.todas(j.proj))


def test_f5_com_threads_fora_de_ordem_mesma_memoria(j, tmp_path, monkeypatch):  # noqa: F811
    _, combos = portico(j, "NBR 8800:2008")
    todas = combos + ["DEAD", "SC", "VENTO"]
    dados = {"titulo": "T", "verificar": False, "data": "23/12/2026"}
    vistas = ["Deformada"]
    monkeypatch.setattr(SP, "rodar", lambda *a_, **k: {})            # cada combinação pelo motor, em 3 threads
    monkeypatch.setattr(CD, "separar_guardadas", lambda proj, cs, an, mo: ({}, list(cs)))
    monkeypatch.setattr(PA, "trabalhadores", lambda n, mb: 3)
    saidas = []
    for k, mapear in enumerate((PA.mapear, _ao_contrario)):          # 2º F5: as threads terminam ao contrário
        monkeypatch.setattr(PA, "mapear", mapear)
        j.proj.rodadas.clear()
        analisar(j, todas)
        assert [c for c, _ in j.proj.rodadas] == [c for c in _modelo(j.proj) if (c, "1a") in j.proj.rodadas]
        arq = j.gerar_relatorio({"word": tmp_path / str(k) / "mc.docx"}, combos, vistas, dict(dados))["word"]
        saidas.append((_xml(arq), _tabelas(j), list(j.proj.rodadas)))
    (xa, ta, ka), (xb, tb, kb) = saidas
    assert ka == kb and len(ka) > len(todas)                          # + as de serviço da memória, no lugar delas
    assert xa == xb and b"Rea\xc3\xa7\xc3\xb5es de apoio" in xa
    assert ta == tb


def test_ordem_do_modelo_com_analises_e_combinacao_de_fora(j):  # noqa: F811
    p = j.proj
    p.sap.combos.update({"Z": {}, "A": {}})
    rods = {("fora2", "1a"): 1, ("A", "flamb"): 2, ("fora1", "1a"): 3, ("A", "1a"): 4, ("Z", "2a"): 5, ("Z", "1a"): 6}
    p.rodadas.update(rods)
    PR.ordenar(p)
    assert list(p.rodadas) == [("Z", "1a"), ("Z", "2a"), ("A", "1a"), ("A", "flamb"), ("fora1", "1a"),
                               ("fora2", "1a")]
    assert p.rodadas[("A", "1a")] == 4
    p.__dict__["_em_lote"] = 1                                # dentro de rodar_varias as threads gravam: não reordena
    p.rodadas.pop(("Z", "1a"))
    p.rodadas[("Z", "1a")] = 6
    PR.ordenar(p)
    assert list(p.rodadas)[-1] == ("Z", "1a")
    p.__dict__["_em_lote"] = 0
    p.rodadas.clear()
