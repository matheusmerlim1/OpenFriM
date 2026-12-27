"""Casca-3 (1): corpo rígido / diafragma / rótulas da análise em CASCAS por eliminação mestre-escravo
(nucleo/restricoes_mestre) no lugar da penalidade, e a conferência de equilíbrio absoluta na carga
(nucleo/equilibrio.exato).

Antes: no galpão em cascas a soma das reações dava 24 168 para 24 420 de carga (1 %) e outra ordem de eliminação da
LU dava 25 345; agora fecha a ~1e-11 e a ordem só mexe no arredondamento (7e-8)."""
import numpy as np
import pytest


def _proj(m, tmp, nome):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    return Projeto.abrir(escrever_s2k(m, tmp / f"{nome}.$2k"), tmp / f"calc_{nome}")


def _portico_cascas(tmp, rotula=False):
    from nucleo import casca_config as CC
    from testes.test_casca_esforcos_norma import _portico
    m, fs = _portico()
    if rotula:
        m.barras[fs[2]]["rel_i"] = ["M3I", "M2I"]                     # viga rotulada na ponta I
    CC.definir_modelo(m, "cascas")
    return _proj(m, tmp, "pr" if rotula else "p")


def _modelo_corpo():
    """Viga em balanço (barra) com um corpo rígido de 3 nós na ponta e a carga num nó escravo."""
    from nucleo.areas import equacoes
    from nucleo.modelo import Barra, Material, Modelo, No, Secao
    mod = Modelo()
    mod.nos = [No(1, 0, 0, 0, restricao=(True,) * 6), No(2, 2000, 0, 0), No(3, 2000, 300, 0), No(4, 2000, 0, 400)]
    mod.nos[2].carga = (0.0, 0.0, -1000.0, 0.0, 0.0, 0.0)
    mod.secoes = [Secao(1, "S", 3000.0, 2e7, 1e7, 1e5, 0.0, 2e5, 1e5)]
    mod.materiais = [Material(1, "A", 200000.0, 0.3, 250.0)]
    mod.barras = [Barra(1, 1, 2, 1, 1)]
    pts = np.array([[n.x, n.y, n.z] for n in mod.nos[1:]])
    mod.restricoes_lin = [([2, 3, 4], equacoes(pts, "corpo"))]
    return mod


def test_corpo_rigido_exato_e_equilibrio():
    from nucleo import solver_montagem as SM
    mod = _modelo_corpo()
    r = SM.resolver_1a(mod)
    d = r.desloc
    for j in (2, 3):                                     # u_j = u_m + r_m × Δx, r_j = r_m — exato (sem 1/fator)
        dx = np.array([mod.nos[j].x - mod.nos[1].x, mod.nos[j].y - mod.nos[1].y, mod.nos[j].z - mod.nos[1].z])
        assert np.allclose(d[j, :3], d[1, :3] + np.cross(d[1, 3:], dx), rtol=0, atol=1e-12 * np.abs(d).max())
        assert np.allclose(d[j, 3:], d[1, 3:], rtol=0, atol=1e-15)
    R = r.reacoes
    assert abs(R[:, 2].sum() - 1000.0) <= 1e-9 * 1000.0
    assert abs(R[0, 3] - (-1000.0 * 300.0)) <= 1e-6 * 3e5 or abs(R[0, 3] - 1000.0 * 300.0) <= 1e-6 * 3e5
    assert r.conferir_exato


def test_eliminacao_corpo_vai_pelo_caminho_direto_e_apoio_nunca_e_escravo():
    from nucleo.restricoes_mestre import preparar
    mod = _modelo_corpo()
    restr = np.array([r for n in mod.nos for r in n.restricao])
    el = preparar(mod, restr)
    assert el.escravo.sum() == 12 and not (el.escravo & restr).any()
    assert el.escravo[12:24].all() and not el.escravo[6:12].any()     # nós 3 e 4 escravos, mestre o nó 2
    assert el.restantes == []
    mod.nos[2].restricao = (True,) * 6                               # escravo com apoio: vira mestre (geral)
    restr = np.array([r for n in mod.nos for r in n.restricao])
    el = preparar(mod, restr)
    assert not (el.escravo & restr).any() and el.escravo.sum() == 12


def test_portico_em_cascas_equilibrio_absoluto(tmp_path):
    from nucleo import equilibrio as EQ
    for rot in (False, True):
        pj = _portico_cascas(tmp_path, rot)
        rod = pj.rodar("DEAD", "1a", "interno")
        mod, _ = pj._entrada("DEAD")
        assert EQ.exato(mod, rod.final) <= 1e-9, rot
        assert not [a for a in rod.avisos if str(a).startswith(EQ.PREFIXO)]


def test_ordem_de_eliminacao_nao_muda_o_resultado(tmp_path, monkeypatch):
    """A LU com outra ordem (COLAMD) dá o mesmo resultado a menos do arredondamento (antes: 3,7 % no galpão)."""
    from nucleo import solver_casca_cache as CC, solver_montagem as SM, superlu_dono as SD
    pj = _portico_cascas(tmp_path, True)
    pj.rodar("DEAD", "1a", "interno")
    mod = pj._entrada("DEAD")[0].modelo()
    CC.limpar()
    a = SM.resolver_1a(mod)
    orig = SD.splu
    monkeypatch.setattr(SD, "splu", lambda A, **kw: orig(A, permc_spec="COLAMD") if kw.get("permc_spec") else
                        orig(A, **kw))
    monkeypatch.setattr("nucleo.solver_rapido.ORDEM_NOS", False)
    CC.limpar()
    b = SM.resolver_1a(mod)
    CC.limpar()
    assert np.abs(a.desloc - b.desloc).max() <= 1e-8 * np.abs(a.desloc).max()
    assert np.abs(a.reacoes - b.reacoes).max() <= 1e-8 * np.abs(a.reacoes).max()


def test_aviso_de_equilibrio_exato_en_es():
    from types import SimpleNamespace
    from nucleo import equilibrio as EQ, idioma as I
    from nucleo.modelo import Modelo, No
    mod = Modelo()
    mod.nos = [No(1, 0, 0, 0, restricao=(True,) * 6), No(2, 1000, 0, 0)]
    mod.nos[1].carga = (0.0, -1000.0, 0.0, 0.0, 0.0, 0.0)
    mod.barras = []
    R = np.zeros((2, 6))
    R[0, 1] = 1000.0 * (1 - 1e-5)                                    # 1e-5 da carga perdida (passa no 1e-3)
    res = SimpleNamespace(reacoes=R, desloc=np.zeros((2, 6)), conferir_exato=True)
    av = EQ.avisos(mod, [res], "1a", "C1")
    assert len(av) == 1 and "1.0e-05" in av[0]
    res.conferir_exato = False
    assert EQ.avisos(mod, [res], "1a", "C1") == []
    res.conferir_exato = True
    R[0, 1] = 1000.0
    assert EQ.avisos(mod, [res], "1a", "C1") == []
    R[0, 1] = 1000.0 * (1 - 1e-5)
    for cod, palavra in (("en", "differs"), ("es", "difiere")):
        I.definir(cod)
        try:
            assert palavra in I.t(av[0])
        finally:
            I.definir("pt")


@pytest.mark.parametrize("arq", ["galpao"])
def test_galpao_em_cascas_fecha_o_equilibrio(tmp_path, arq):
    from pathlib import Path
    from nucleo import casca_config as CC, equilibrio as EQ
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(Path(__file__).parent / "usuarios" / "modelos" / f"{arq}.$2k", tmp_path / "c")
    CC.definir_modelo(pj.sap, "cascas")
    pj.atualizar()
    c0 = pj.combos[0]
    rod = pj.rodar(c0, "1a", "interno")
    mod, _ = pj._entrada(c0)
    assert EQ.exato(mod, rod.final) <= 1e-6                          # era 1,03e-2
    assert not [a for a in rod.avisos if str(a).startswith(EQ.PREFIXO)]
