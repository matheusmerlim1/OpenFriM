"""Rodada 10 de tempo: cabos e barras só de tração lembrados enquanto o modelo está congelado (nucleo/
varredura_congelada) — mesmo resultado que a varredura, cópia a cada chamada, nada guardado fora do bloco."""
import threading

from nucleo import cabos as CB, so_tracao as ST
from nucleo import varredura_congelada as VC
from testes import modelos_grandes as MG


def _modelo():
    return MG.andaime_grande(3, 1, 2, 3, cabos=True)


def _varrer(m):
    return [f for f, b in m.barras.items() if b.get("cabo")]


def test_mesmo_resultado_e_copia():
    m = _modelo()
    antes_cabos, antes_tr = _varrer(m), sorted(set(_varrer(m)) | set(ST.lingas(m)))
    assert antes_cabos                           # o modelo de teste tem cabos
    with VC.congelado(m):
        a = CB.cabos(m)
        assert a == antes_cabos and ST.barras(m) == antes_tr
        a.append(-1)                              # quem recebe pode mexer na lista
        assert CB.cabos(m) == antes_cabos
        f = next(iter(m.barras))
        m.barras[f]["cabo"] = not m.barras[f].get("cabo")     # (não acontece no bloco: só para ver que é lembrado)
        assert CB.cabos(m) == antes_cabos
    assert CB.cabos(m) == _varrer(m) != antes_cabos           # fora do bloco: varredura de novo
    assert not VC._guardados


def test_aninhado_e_threads():
    m = _modelo()
    with VC.congelado(m):
        with VC.congelado(m):
            CB.cabos(m)
        assert id(m) in VC._guardados             # o bloco de fora ainda está aberto
        erros = []

        def ler():
            try:
                for _ in range(50):
                    assert CB.cabos(m) == _varrer(m)
            except AssertionError as e:
                erros.append(e)
        ts = [threading.Thread(target=ler) for _ in range(4)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        assert not erros
    assert not VC._guardados


def test_rodar_varias_congela(monkeypatch):
    """rodar_varias abre o bloco no modelo do projeto (e fecha no fim)."""
    from nucleo import projeto_rodadas as PR
    vistos = []

    def falso(proj, combos, analise, motor, progresso):
        vistos.append(id(proj.sap) in VC._guardados)
        return [None] * len(combos)
    monkeypatch.setattr(PR, "_rodar_varias", falso)

    class _P:
        sap = _modelo()
        rodadas: dict = {}                     # projeto_rodadas.ordenar no fim (rodada 13)
    monkeypatch.setattr("nucleo.cache_disco.separar_guardadas", lambda proj, cs, a, mo: ({}, list(cs)))
    assert PR.rodar_varias(_P(), ["A"], "1a", "interno") == [None]
    assert vistos == [True] and not VC._guardados
