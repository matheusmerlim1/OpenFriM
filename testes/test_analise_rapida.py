"""Análise rápida com muitas combinações (16/dez: andaime de ~6 600 barras e ~25 combinações, ~10 s por combinação):
solver interno em lote com a fatoração reaproveitada entre combinações, 2ª ordem e flambagem com rigidez geométrica
esparsa, referência local dos GDL sem rigidez e combinações em paralelo. Resultados iguais (1e-9) aos da montagem
densa de antes em pórtico, grade de andaime, cabos (só tração) e rótulas."""
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo import paralelo as PA
from nucleo import solver as S
from nucleo import solver_lote as SL
from nucleo.projeto import Projeto, motor_disponivel
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG

TOL = 1e-9


def _dif(a, b) -> float:
    """Maior diferença relativa ao maior valor de cada resultado (deslocamento, reação, esforço)."""
    out = 0.0
    for x, y in ((a.desloc, b.desloc), (a.reacoes, b.reacoes), (a.esforcos, b.esforcos)):
        out = max(out, float(np.abs(x - y).max() / max(np.abs(y).max(), 1e-30)))
    return out


MODELOS = {"portico": MG.portico, "grade": lambda: MG.andaime_grande(3, 1, 2, 3),
           "cabos": lambda: MG.andaime_grande(3, 1, 2, 3, cabos=True),
           "rotulas": lambda: MG.andaime_grande(3, 1, 2, 3, rotulas=True)}


@pytest.mark.parametrize("nome", MODELOS)
def test_lote_igual_a_montagem_densa(nome):
    """1ª e 2ª ordem e flambagem: o lote dá o mesmo que a montagem barra a barra (lote=False), combinação a combinação
    (a 2ª combinação já usa a fatoração da 1ª)."""
    SL.limpar()
    m = MODELOS[nome]()
    for c in list(m.combos)[:2]:
        mod, _ = montar_mastan(m, c)
        assert _dif(S.resolver_1a_ordem(mod), S.resolver_1a_ordem(mod, lote=False)) < TOL
        assert _dif(S.resolver_2a_ordem(mod), S.resolver_2a_ordem(mod, lote=False)) < TOL
    lam, _ = S.flambagem_elastica(mod)
    lam0, _ = S.flambagem_elastica(mod, lote=False)
    assert np.allclose(lam, lam0, rtol=TOL)


@pytest.mark.parametrize("nome", ["cabos", "rotulas"])
def test_projeto_com_cabos_e_rotulas_igual_ao_de_antes(nome, tmp_path, monkeypatch):
    """Pelo Projeto (iteração dos cabos só à tração por fora do motor): todas as combinações iguais às da montagem
    densa."""
    SL.limpar()
    m = MODELOS[nome]()
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", m)
    novos = {c: p.rodar(c, "1a", "interno") for c in p.combos}
    from nucleo import projeto_motores as PM          # a execução da malha saiu de nucleo/projeto (tempo r42)
    monkeypatch.setattr(PM, "resolver_1a_ordem", lambda mod: S.resolver_1a_ordem(mod, lote=False))
    p2 = Projeto(tmp_path / "m.$2k", tmp_path / "trab", m)
    for c in p.combos:
        ref = p2.rodar(c, "1a", "interno")
        assert _dif(novos[c].final, ref.final) < TOL
        assert novos[c].avisos == ref.avisos             # mesmos cabos frouxos, mesmas iterações


def test_combinacoes_reaproveitam_a_fatoracao(tmp_path):
    """Combinações com a mesma malha: uma estrutura e uma fatoração só; cargas diferentes, resultados diferentes."""
    SL.limpar()
    m = MG.andaime_grande(4, 1, 3, 4)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", m)
    rods = [p.rodar(c, "1a", "interno") for c in p.combos]
    assert len(SL._cache) == 1
    est = next(iter(SL._cache.values()))
    assert len(est.lu) == 1
    assert not np.allclose(rods[0].final.desloc, rods[1].final.desloc)
    p.atualizar()                       # modelo editado: fica só a última (chave por conteúdo, r28 solver_lote.aparar)
    assert list(SL._cache.values()) == [est]


def test_estrutura_diferente_nao_usa_a_fatoracao_velha(tmp_path):
    m = MG.portico()
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", m)
    d1 = p.rodar(p.combos[0], "1a", "interno").final.desloc.copy()
    m.secoes["W"]["I33"] *= 2                           # mesma malha, seção mais rígida
    m.secoes["W"]["I22"] *= 2
    p._malhas.clear()                                   # sem p.atualizar(): a chave da estrutura muda sozinha
    d2 = p.rodar(p.combos[0], "1a", "interno").final.desloc
    assert np.abs(d2).max() < 0.9 * np.abs(d1).max()


def _grade_com_link(link: bool, secao_grande: bool):
    m = MG.andaime_grande(4, 2, 3, 1)
    if secao_grande:                                    # a maior seção do modelo define a rigidez do link
        m.secoes["GRANDE"] = M.secao_parametrica("GRANDE", "I", "A36", 1000.0, bf=400.0, tf=40.0, tw=20.0)
    if link:
        topo = max(m.juntas, key=lambda j: tuple(m.juntas[j][::-1]))
        p = m.juntas[topo]
        M.adicionar_link(m, topo, M.adicionar_no(m, p[0] + 100, p[1], p[2]), M.prop_link_para(m, [True] * 6))
    return m


def test_link_rigido_nao_trava_os_nos_dos_tubos(tmp_path):
    """Regressão (16/dez, andaime real: interno 0,61 mm × OpenSees 19,9 mm): a referência dos GDL sem rigidez era o
    maior termo da diagonal da matriz toda; com um link rígido (~1e16) a translação transversal dos nós internos dos
    tubos (~4e3) era travada. Um link solto num canto não pode mudar o deslocamento da grade."""
    SL.limpar()
    base = Projeto(tmp_path / "a.$2k", tmp_path / "ta", _grade_com_link(False, False))
    d0 = np.abs(base.rodar(base.combos[0], "1a", "interno").final.desloc[:, :3]).max()
    p = Projeto(tmp_path / "b.$2k", tmp_path / "tb", _grade_com_link(True, True))
    r = p.rodar(p.combos[0], "1a", "interno")
    d = np.abs(r.final.desloc[:, :3]).max()
    assert d == pytest.approx(d0, rel=1e-4) and d0 > 1.0
    r2 = p.rodar(p.combos[0], "2a", "interno")
    assert np.abs(r2.final.desloc[:, :3]).max() > d
    if motor_disponivel("opensees"):
        ro = p.rodar(p.combos[0], "1a", "opensees")
        assert np.abs(ro.final.desloc[:, :3]).max() == pytest.approx(d, rel=1e-4)


def test_segunda_ordem_e_flambagem_sem_matriz_densa(monkeypatch):
    """A KG densa pedia 46 GiB num andaime real: no lote nada de matriz n_gdl × n_gdl (a montagem densa nem é
    chamada) e a memória do Python fica bem abaixo da que a matriz cheia pediria."""
    from nucleo import solver_montagem
    m = MG.andaime_grande(6, 2, 4, 1)
    mod, _ = montar_mastan(m, "C1")
    n = 6 * len(mod.nos)
    assert n > 8000                                     # cheia: n² × 8 B > 500 MB por matriz

    def proibida(*a, **k):
        raise AssertionError("montagem densa chamada")
    monkeypatch.setattr(solver_montagem, "_montar", proibida)
    monkeypatch.setattr(solver_montagem, "resolver_1a", proibida)
    SL.limpar()
    tracemalloc.start()
    try:
        r2 = S.resolver_2a_ordem(mod)
        lam, _ = S.flambagem_elastica(mod)
        pico = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert pico < 0.25 * n * n * 8
    assert np.isfinite(r2.desloc).all() and len(lam) and lam[0] > 0


def test_rodar_varias_em_paralelo_igual_a_uma_por_vez(tmp_path, monkeypatch):
    """2ª ordem do interno em 3 threads: mesmos resultados da rodada uma a uma; o erro de uma combinação volta no
    lugar dela, sem parar as outras."""
    SL.limpar()
    m = MG.andaime_grande(3, 1, 3, 5)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", m)
    ref = {c: p.rodar(c, "2a", "interno").final for c in p.combos}
    p.rodadas.clear()
    monkeypatch.setattr(PA, "trabalhadores", lambda n, mb: 3)
    vistos = []
    rods = p.rodar_varias(p.combos, "2a", "interno", progresso=lambda k, n, c: vistos.append((k, n)))
    assert [r.combo for r in rods] == p.combos and len(vistos) == len(p.combos) and vistos[-1] == (5, 5)
    for r in rods:
        assert _dif(r.final, ref[r.combo]) < TOL
    erros = p.rodar_varias(p.combos[:2], "inel2", "interno")
    assert all(isinstance(e, ValueError) for e in erros)


def test_trabalhadores_respeitam_um_sexto_da_ram(monkeypatch):
    monkeypatch.setattr(PA, "ram_livre_mb", lambda: 6000.0)
    monkeypatch.setattr(PA, "job_livre_mb", lambda: None)               # fora do Job Object (limitador)
    assert PA.trabalhadores(10, 1000.0) == 1             # 1/6 de 6 GB = 1 GB: uma rodada de 1 GB
    assert PA.trabalhadores(10, 300.0) == min(3, PA.os.cpu_count() - 1)
    assert PA.trabalhadores(1, 1.0) == 1
    monkeypatch.setattr(PA.sys, "platform", "emscripten")    # navegador: sem threads
    assert PA.trabalhadores(10, 1.0) == 1
    assert PA.mb_por_rodada(90000, "interno") > 440      # fatoração medida no andaime de 90 mil GDL


def test_muitas_combinacoes_rapidas(tmp_path):
    """Tempo (limite folgado): 10 combinações da grade de andaime (~9 mil GDL) no lote custam menos que 3 rodadas
    da montagem densa de antes — a fatoração é feita uma vez só."""
    SL.limpar()
    m = MG.andaime_grande(6, 2, 4, 10)
    mods = [montar_mastan(m, c)[0] for c in m.combos]
    t = time.perf_counter()
    S.resolver_1a_ordem(mods[0], lote=False)
    t_ref = time.perf_counter() - t
    t = time.perf_counter()
    for md in mods:
        S.resolver_1a_ordem(md)
    t_lote = time.perf_counter() - t
    assert t_lote < 3 * t_ref, (t_lote, t_ref)
    p = Projeto(Path(tmp_path) / "m.$2k", Path(tmp_path) / "trab", m)
    t = time.perf_counter()
    assert len(p.verificar_aisc("1a", True, "interno")) == len(m.barras)
    assert time.perf_counter() - t < 120


def test_opensees_em_paralelo_igual_a_um_por_vez(tmp_path, monkeypatch):
    """Motor externo em 3 threads (um OpenSees.exe por combinação, arquivos de trabalho por nome): iguais."""
    if not motor_disponivel("opensees"):
        pytest.skip("OpenSees não instalado")
    m = MG.andaime_grande(2, 1, 2, 4)
    p = Projeto(tmp_path / "m.$2k", tmp_path / "trab", m)
    ref = {c: p.rodar(c, "1a", "opensees").final for c in p.combos}
    p.rodadas.clear()
    monkeypatch.setattr(PA, "trabalhadores", lambda n, mb: 3)
    for r in p.rodar_varias(p.combos, "1a", "opensees"):
        assert _dif(r.final, ref[r.combo]) < TOL
