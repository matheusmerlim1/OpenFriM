"""Tempo r56: a flambagem do KL global guardada na memória por assinatura do modelo (sem as outras combinações) e da
combinação (nucleo.flambagem_memoria) e a K/LU guardadas no trabalhador da flambagem em processos
(flambagem_processos._tarefa + flambagem_fatores.no_trabalhador) — os mesmos λ e modos bit a bit."""
import numpy as np

from nucleo import cache_disco as CD, flambagem_fatores as FF, flambagem_memoria as FM, flambagem_processos as FPR
from nucleo.modelador import escrever_s2k
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


def _projeto(tmp_path, nome, n_porticos=3, paineis=6):
    d = tmp_path / nome
    d.mkdir()
    arq = escrever_s2k(galpao(n_porticos, paineis, n_combos=3, n_strength=3), d / "g.$2k")
    proj = Projeto.abrir(str(arq), d / "trab")
    return proj, list(proj.sap.combos)[:3]


def _modos(rods):
    return [[(lam, d.tobytes()) for lam, d in r.modos] for r in rods]


def test_outra_combinacao_no_modelo_nao_refaz(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_FLAMB_SERIAL", "1")
    p, cs = _projeto(tmp_path, "a")
    ra = p.rodar_varias(cs, "flamb", "interno")
    assert FM.estado()["itens"] == len(cs)
    p.sap.combos["NOVA"] = {"tipo": "Linear Add", "aco": None, "casos": [["DEAD", 1.0]]}
    p.atualizar()                                          # o modelo mudou (outra combinação): rodadas saem
    assert not p.rodadas
    chamadas = []
    from nucleo import projeto_motores as PM
    orig = PM._flambagem_interna
    monkeypatch.setattr(PM, "_flambagem_interna", lambda mod: (chamadas.append(1), orig(mod))[1])
    rb = p.rodar_varias(cs, "flamb", "interno")
    assert not chamadas and FM.estado()["lidas"] == len(cs)
    assert [r.combo for r in rb] == cs and all((c, "flamb") in p.rodadas for c in cs)
    FM.limpar()                                            # refeita do zero: a mesma, bit a bit
    p.atualizar()
    rc = p.rodar_varias(cs, "flamb", "interno")
    assert chamadas and _modos(rb) == _modos(rc) == _modos(ra)


def test_mudar_fator_ou_geometria_muda_a_chave(tmp_path):
    p, cs = _projeto(tmp_path, "a")
    c = cs[0]
    k0 = FM.chave(p, c)
    assert k0 and k0 == FM.chave(p, c)
    casos = p.sap.combos[c]["casos"]
    casos[0] = [casos[0][0], casos[0][1] * 1.01]
    k1 = FM.chave(p, c)
    assert k1 != k0
    p.sap.combos["OUTRA"] = {"tipo": "Linear Add", "aco": None, "casos": [["DEAD", 2.0]]}
    assert FM.chave(p, c) == k1                            # as outras combinações não entram
    p.sap.secoes[next(iter(p.sap.secoes))]["t3"] = 999.0   # outra seção: outra chave
    assert FM.chave(p, c) != k1


def test_chave_do_disco_sem_as_outras_combinacoes(tmp_path):
    p, cs = _projeto(tmp_path, "a")
    CD.ativar(p, tmp_path / "cache")
    k = CD.chave_rodada(p, cs[0], "flamb", "interno")
    p.sap.combos["OUTRA"] = {"tipo": "Linear Add", "aco": None, "casos": [["DEAD", 2.0]]}
    assert k and CD.chave_rodada(p, cs[0], "flamb", "interno") == k
    assert CD.chave_rodada(p, cs[1], "flamb", "interno") != k


def test_teto_de_itens(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_FLAMB_SERIAL", "1")
    monkeypatch.setattr(FM, "MAX_ITENS", 2)
    p, cs = _projeto(tmp_path, "a")
    p.rodar_varias(cs, "flamb", "interno")
    assert FM.estado()["itens"] == 2 and FM.estado()["mb"] > 0


def test_trabalhador_guarda_k_e_lu_bit_a_bit(tmp_path):
    p, cs = _projeto(tmp_path, "a", 4, 10)
    from nucleo import flambagem_esparsa as FE
    from nucleo import solver as S
    p.rodar_varias(cs, "1a", "interno")
    probs = []
    for c in cs[:2]:
        mod = p.malha(c)[0]
        N = FE.normais(p.rodadas[(c, "1a")].final.esforcos)
        K, KG, livre = FE.matrizes(mod, N)
        probs.append((K, KG, livre))
    assert probs[0][0] is probs[1][0]                       # a mesma K (Estrutura guardada) nas duas combinações
    assert int(probs[0][2].sum()) > S.GDL_ESPARSO           # caminho esparso (LU simétrica)
    ref = [FE.autovalores(K, KG, lv, 5, S.GDL_ESPARSO, _local=True) for K, KG, lv in probs]
    try:
        FPR._K_TRAB.clear()
        assert FPR._tarefa(None, probs[0][1], probs[0][2], 5, S.GDL_ESPARSO, 7) == FPR.SEM_K
        u0 = FF.usos_trabalhador()
        r0 = FPR._tarefa(probs[0][0], probs[0][1], probs[0][2], 5, S.GDL_ESPARSO, 7)
        r1 = FPR._tarefa(None, probs[1][1], probs[1][2], 5, S.GDL_ESPARSO, 7)   # só a KG: K e LU guardadas
        assert FF.usos_trabalhador() == u0 + 1
        assert FPR._tarefa(None, probs[1][1], probs[1][2], 5, S.GDL_ESPARSO, 8) == FPR.SEM_K   # outra chave
    finally:
        FPR._K_TRAB.clear()
        FF._trab.clear()
    for (lam, modos), r in zip(ref, (r0, r1)):
        assert lam.tobytes() == r[0].tobytes() and modos.tobytes() == r[1].tobytes()


def test_chave_k_do_lote_nunca_reaproveitada():
    a, b = np.zeros(3), np.zeros(3)
    try:
        ka, kb = FPR._chave_k(a), FPR._chave_k(b)
        assert ka != kb and FPR._chave_k(a) == ka
        for _ in range(FPR.MAX_KS + 1):
            FPR._chave_k(np.zeros(1))
        assert FPR._chave_k(a) not in (ka, kb)              # esquecida: chave nova (nº de ordem, não o id)
    finally:
        FPR._ks.clear()


def test_relatorio_por_normas_de_novo_nao_refaz_a_flambagem(tmp_path, monkeypatch):
    """modelo_intacto devolve as rodadas ao que eram: o 2º Comparar normas (ou relatório por normas) refazia todas as
    flambagens das combinações geradas; agora vêm da memória, com as mesmas razões."""
    from nucleo.comparacao import modelo_intacto, verificar_normas
    p, _ = _projeto(tmp_path, "a")
    p.sap.verificacao = {"Norma": "NBR 8800:2008", "KLGlobal": "Yes"}
    p.atualizar()
    normas = ["NBR 8800:2008", "AISC 360-16"]

    def razoes():
        with modelo_intacto(p):
            res = verificar_normas(p, normas, "1a", "interno")
        return {n: {f: (r["razao"], r["combo"]) for f, r in v["barras"].items()} for n, v in res["normas"].items()}
    r1 = razoes()
    assert FM.estado()["itens"] > 0
    chamadas = []
    from nucleo import projeto_motores as PM
    orig = PM._flambagem_interna
    monkeypatch.setattr(PM, "_flambagem_interna", lambda mod: (chamadas.append(1), orig(mod))[1])
    assert razoes() == r1 and not chamadas


def test_primeira_ordem_nao_calcula_a_base(tmp_path, monkeypatch):
    """A base (hash do modelo, ~0,4 s no andaime de 11 mil barras) só quando a flambagem pede — o F5 não paga."""
    p, cs = _projeto(tmp_path, "a")
    bases = []
    orig = FM.hash_conteudo
    monkeypatch.setattr(FM, "hash_conteudo", lambda *a: (bases.append(a[0]), orig(*a))[1])
    p.rodar_varias(cs, "1a", "interno")
    assert "flamb-base" not in bases
    monkeypatch.setenv("OPENFRIM_FLAMB_SERIAL", "1")
    p.rodar_varias(cs, "flamb", "interno")
    assert bases.count("flamb-base") == 1                   # uma vez no lote (congelada)
