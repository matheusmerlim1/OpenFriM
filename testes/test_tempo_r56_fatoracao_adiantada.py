"""Tempo r56 (4): no F5 a estrutura e a LU do molde são montadas numa thread enquanto as outras combinações e os
padrões montam a malha leve (superposicao.adiantar). A mesma conta nos mesmos lugares guardados: resultados bit a
bit iguais aos sem adiantar, uma fatoração só, e a thread termina dentro de rodar (nada fica rodando)."""
import threading

from nucleo import solver_lote as SL, solver_rapido as SR, superposicao as SP
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG


def _f5(tmp_path, nome, monkeypatch, adiantar):
    monkeypatch.setattr(SP, "ADIANTAR", adiantar)
    SL.limpar()
    p = Projeto(tmp_path / f"{nome}.$2k", tmp_path / nome, MG.andaime_grande(3, 1, 2, 8))
    return p.rodar_varias(p.combos, "1a", "interno")


def _bytes(rods):
    return [(r.combo, r.log, r.final.desloc.tobytes(), r.final.reacoes.tobytes(), r.final.esforcos.tobytes())
            for r in rods]


def test_adiantada_igual_bit_a_bit(tmp_path, monkeypatch):
    ref = _f5(tmp_path, "ref", monkeypatch, False)
    novo = _f5(tmp_path, "novo", monkeypatch, True)
    assert all(r.log.startswith("Superposição") for r in novo)
    assert _bytes(novo) == _bytes(ref)


def test_uma_fatoracao_e_thread_encerrada(tmp_path, monkeypatch):
    chamadas, threads = [], []
    orig_f, orig_a = SR.fatorar, SP.adiantar
    monkeypatch.setattr(SR, "fatorar", lambda *a, **k: chamadas.append(1) or orig_f(*a, **k))

    def espia(leve, motor):
        th = orig_a(leve, motor)
        threads.append(th)
        return th
    monkeypatch.setattr(SP, "adiantar", espia)
    _f5(tmp_path, "um", monkeypatch, True)
    assert len(threads) == 1 and isinstance(threads[0], threading.Thread)
    assert not threads[0].is_alive()
    assert len(chamadas) == 1
    assert not any(t.name == "openfrim-fatoracao-molde" for t in threading.enumerate())


def test_opensees_e_desligada_nao_adiantam(monkeypatch):
    monkeypatch.setattr(SP, "ADIANTAR", True)
    assert SP.adiantar(object(), "opensees") is None
    monkeypatch.setattr(SP, "ADIANTAR", False)
    assert SP.adiantar(object(), "interno") is None
