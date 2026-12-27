"""Rodada 10 de tempo: 1ª ordem do solver interno em threads (projeto_rodadas.em_paralelo) — os mesmos números, BIT A
BIT, da rodada em sequência, com cabos que afrouxam (estrutura e fatoração novas no meio) e rótulas."""
import threading
import time

import pytest

from nucleo import paralelo as PA
from nucleo import projeto_rodadas as PR
from nucleo import solver_lote as SL
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG


def _bits(rods):
    out = []
    for r in rods:
        assert not isinstance(r, Exception), r
        f = r.final
        out.append((r.combo, f.desloc.tobytes(), f.reacoes.tobytes(), f.esforcos.tobytes(), tuple(r.avisos)))
    return out


def test_interno_1a_em_paralelo():
    assert PR.em_paralelo("interno", "1a") and PR.em_paralelo("interno", "2a")
    assert not PR.em_paralelo("pynite", "1a")


@pytest.mark.parametrize("fab", [lambda: MG.andaime_grande(3, 1, 2, 6, cabos=True),
                                 lambda: MG.andaime_grande(3, 1, 2, 5, rotulas=True)])
def test_threads_iguais_a_sequencia(fab, tmp_path, monkeypatch):
    m = fab()
    monkeypatch.setenv("OPENFRIM_SEM_SUPERPOSICAO", "1")      # todas as combinações pelo motor (sem superpor)
    SL.limpar()
    seq = Projeto(tmp_path / "a.$2k", tmp_path / "ta", m)
    monkeypatch.setattr(PA, "trabalhadores", lambda n, mb: 1)
    ref = _bits(seq.rodar_varias(seq.combos, "1a", "interno"))
    SL.limpar()
    par = Projeto(tmp_path / "b.$2k", tmp_path / "tb", m)
    monkeypatch.setattr(PA, "trabalhadores", lambda n, mb: 3)
    nomes = set()
    orig = Projeto.rodar

    def rodar(self, *a, **k):
        nomes.add(threading.current_thread().name)
        return orig(self, *a, **k)
    monkeypatch.setattr(Projeto, "rodar", rodar)
    assert _bits(par.rodar_varias(par.combos, "1a", "interno")) == ref
    assert len(nomes) > 1                         # rodou mesmo em várias threads


def test_memoria_por_thread_da_1a_ordem(monkeypatch):
    """A fatoração é uma só: cada thread da 1ª ordem conta ~2 kB/GDL (medido ~0,9), não os 8 kB/GDL da 2ª ordem."""
    gdl = 112519
    assert 2 * 0.0009 * gdl < PA.mb_por_rodada(gdl, "interno", "1a") < PA.mb_por_rodada(gdl, "interno", "2a") / 3
    monkeypatch.setattr(PA, "ram_livre_mb", lambda: 8400.0)          # 8,4 GB livres: 1/6 = 1,4 GB
    monkeypatch.setattr(PA, "job_livre_mb", lambda: None)            # fora do Job Object (limitador)
    assert PA.trabalhadores(132, PA.mb_por_rodada(gdl, "interno", "1a")) >= 3
    assert PA.trabalhadores(132, PA.mb_por_rodada(gdl, "interno", "2a")) == 1


def test_casca_em_threads_fatora_uma_vez(tmp_path, monkeypatch):
    """Modelo com casca (solver_casca_cache) em 3 threads: a mesma matriz é fatorada uma vez só (as outras threads
    esperam a 1ª) e os resultados são os da sequência."""
    from nucleo import solver_casca_cache as CC
    from nucleo import solver_rapido as SR
    from testes.test_tempo_casca_fatoracao import _laje_combos
    m = _laje_combos()
    combos = ["C1", "K0", "K1", "K2"]
    monkeypatch.setattr(PA, "trabalhadores", lambda n, mb: 1)
    CC.limpar()
    ref = _bits(Projeto(tmp_path / "a.$2k", tmp_path / "ta", m).rodar_varias(combos, "1a", "interno"))
    feitas = []
    orig = SR.lu_simetrica

    def lenta(A, **k):                            # devagar: as threads chegam juntas na mesma matriz
        feitas.append(1)
        time.sleep(0.3)
        return orig(A, **k)
    monkeypatch.setattr(SR, "lu_simetrica", lenta)
    monkeypatch.setattr(PA, "trabalhadores", lambda n, mb: 3)
    CC.limpar()
    assert _bits(Projeto(tmp_path / "b.$2k", tmp_path / "tb", m).rodar_varias(combos, "1a", "interno")) == ref
    assert len(feitas) == 1
