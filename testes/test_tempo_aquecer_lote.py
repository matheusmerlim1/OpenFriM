"""Rodada 32 de tempo — o lote da flambagem em processos não espera o aquecimento ao abrir: os processos carregam o
scipy enquanto as threads montam K e KG, e o 1º resolver() espera (flambagem_processos._aquecido). Galpão de 278
barras (11 460 GDL, 7 combinações): 941 → 867 ms (mediana de 4); de 28 mil GDL: 1 483 → 1 383 ms. Processo que não
abre continua levando o lote para a série."""
from concurrent.futures import Future

from nucleo import flambagem_processos as FPR


class _Ex:
    """Executor falso: aquecimento com os futuros dados; submit devolve o resultado da conta."""
    def __init__(self, aquec):
        self.aquecimento, self.chamadas = aquec, 0

    def submit(self, *a, **k):
        self.chamadas += 1
        f = Future()
        f.set_result(("lam", "modos", 1.0, []))      # (λ, modos, pico, GDL de mecanismo)
        return f


def _feito(valor=None, erro=None):
    f = Future()
    f.set_exception(erro) if erro else f.set_result(valor)
    return f


def test_resolver_espera_o_aquecimento_e_segue(monkeypatch):
    ex = _Ex([_feito((1, "1")), _feito((2, "1"))])
    monkeypatch.setattr(FPR, "_ativo", {"ex": ex, "falhou": False})
    assert FPR.resolver(None, None, None, 5, 600) == ("lam", "modos")
    assert ex.aquecimento is None and ex.chamadas == 1          # esperado uma vez só
    assert FPR.resolver(None, None, None, 5, 600) == ("lam", "modos") and FPR._ativo["falhou"] is False


def test_processo_que_nao_aquece_leva_o_lote_para_a_serie(monkeypatch):
    ex = _Ex([_feito((1, "1")), _feito(erro=OSError("não abriu"))])
    monkeypatch.setattr(FPR, "_ativo", {"ex": ex, "falhou": False})
    assert FPR.resolver(None, None, None, 5, 600) is None
    assert FPR._ativo["falhou"] is True and ex.chamadas == 0


def test_aquecimento_que_demora_demais(monkeypatch):
    ex = _Ex([Future()])                                         # nunca termina
    monkeypatch.setattr(FPR, "AQUECER_S", 0.05)
    monkeypatch.setattr(FPR, "_ativo", {"ex": ex, "falhou": False})
    assert FPR.resolver(None, None, None, 5, 600) is None and FPR._ativo["falhou"] is True


def test_abrir_nao_espera_o_aquecimento(monkeypatch):
    esperas = []
    monkeypatch.setattr(FPR, "_aquecido", lambda ex: esperas.append(ex) or True)
    ex = FPR._abrir(2)
    assert ex is not None
    try:
        assert esperas == [] and len(ex.aquecimento) == 2
        assert all(f.result(timeout=120)[1] == "1" for f in ex.aquecimento)
    finally:
        ex.shutdown()
