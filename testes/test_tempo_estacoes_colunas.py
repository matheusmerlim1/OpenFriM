"""Rodada 45 de tempo (memória do relatório): detalhes_barra.estacoes_barra sem a tabela de esforços guardada na
rodada tira as linhas da barra das colunas numpy (abracadeiras_lote.colunas) — a tabela de dicts de TODAS as
barras não é montada nem fica presa na rodada (~120 MB no relatório do andaime). As estações são as mesmas, com
os mesmos tipos (repr igual), das da tabela; o diagnóstico (estacoes_todas) e por_combo não mudam."""
from nucleo import detalhes_barra as DB
from nucleo import diagnostico_sugestoes as SG
from nucleo.projeto_rodadas import esforcos_guardados
from nucleo.saida_sap import tabela_esforcos
from testes.test_tempo_diagnostico_lote import _portico


def _limpar(rod):
    for k in ("_esforcos", "_estacoes", "_faixas", "_faixas_col"):
        rod.__dict__.pop(k, None)


def test_estacoes_pelas_colunas_iguais_as_da_tabela(tmp_path):
    p, a = _portico(tmp_path)
    for c in ("C1", "C2", "C3"):
        rod = p.rodadas[(c, "1a")]
        _limpar(rod)
        novas = {f: DB.estacoes_barra(p, f, rod) for f in p.sap.barras}
        assert -1 not in rod.__dict__.get("_esforcos", {})          # nada de tabela de dicts presa na rodada
        esforcos_guardados(p, rod, -1, tabela_esforcos, copiar=False)   # com a tabela: o caminho de antes
        antes = {f: DB.estacoes_barra(p, f, rod) for f in p.sap.barras}
        assert repr(novas) == repr(antes)
        assert all(len(v) >= 2 for v in novas.values())


def test_diagnostico_e_por_combo_iguais(tmp_path):
    p, a = _portico(tmp_path)
    rods = [p.rodadas[(c, "1a")] for c in ("C1", "C2", "C3")]
    for r in rods:
        _limpar(r)
    f = next(iter(p.sap.barras))
    novas = SG.estacoes_todas(p, f)
    pc_novo = DB.por_combo(p, f, a[f])
    for r in rods:
        esforcos_guardados(p, r, -1, tabela_esforcos, copiar=False)
    assert repr(novas) == repr(SG.estacoes_todas(p, f))
    assert repr(pc_novo) == repr(DB.por_combo(p, f, a[f]))


def test_copias_independentes(tmp_path):
    p, _a = _portico(tmp_path)
    rod = p.rodadas[("C1", "1a")]
    _limpar(rod)
    f = next(iter(p.sap.barras))
    x = DB.estacoes_barra(p, f, rod)
    x[0]["P"] = 123.0
    assert DB.estacoes_barra(p, f, rod)[0]["P"] != 123.0
