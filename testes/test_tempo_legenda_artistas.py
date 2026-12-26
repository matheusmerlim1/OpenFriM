"""Rodada 38 de tempo: escala de cores em PNG (nucleo/pptx_analises._desenhar_legenda) com os artistas reaproveitados.

A figura e os eixos já eram criados uma vez por tamanho (r34). Agora (a) a figura tem o canvas Agg próprio — o savefig
não troca de canvas e o renderizador fica (com o cache de medidas de texto dele) — e (b) os artistas ficam: com a
mesma forma (fator > 1, nº de faixas, nº de valores) da escala anterior só textos, cores e a altura dos valores
mudam; outra forma refaz os artistas na ordem de antes. O PNG tem de ser o mesmo, byte a byte, da receita antiga
(figura nova do pyplot), em português e traduzido, com formas alternadas e repetidas; e as cores do mapa saem 1× por
mapa e nº de cores."""
from __future__ import annotations

import time

import pytest

from nucleo import pptx_analises as PA
from testes.test_tempo_legenda_figura import _antiga


def _leg(k: int, n: int = 12, acima: bool = False, notas: int = 4) -> dict:
    lo, hi = -1.5 - 0.3 * k, 2.0 + 0.7 * k
    vs = [lo + (hi - lo) * i / max(notas - 1, 1) for i in range(notas)]
    nts = {v: f"{v:.3g}" for v in vs}
    nts[hi + 9] = "fora"                                     # fora da faixa: não entra
    return {"titulo": f"Deslocamento U{k % 3 + 1} (mm)\nELU-{k:02d}", "mapa": ("jet", "viridis", "coolwarm")[k % 3],
            "n_cores": n, "lo": lo, "hi": hi, "acima": acima, "notas": nts,
            "maxmin_txt": f"Máx.: {hi:.3f}\nMín.: {lo:.3f}"}


def _png(leg: dict, alt: int = 520) -> bytes:
    n = min(int(leg.get("n_cores") or 0) or 16, 24)
    with PA._TRAVA:
        return PA._desenhar_legenda(leg, alt, 100, n, PA._cores(leg["mapa"], n), leg["lo"], leg["hi"])


SEQUENCIA = [dict(), dict(), dict(acima=True), dict(acima=True), dict(n=16), dict(n=16), dict(notas=6), dict(),
             dict(n=24, acima=True, notas=2), dict(n=24, acima=True, notas=2), dict(notas=1)]


@pytest.mark.parametrize("idioma", [None, "en"])
def test_png_igual_ao_de_antes_com_formas_repetidas_e_trocadas(idioma):
    from nucleo import idioma as I
    I.definir(idioma)
    try:
        PA._EIXOS.clear()
        for k, kw in enumerate(SEQUENCIA):
            leg = _leg(k, **kw)
            assert _png(leg) == _antiga(leg), (k, kw, idioma)
        assert _png(_leg(50), 400) == _antiga(_leg(50), 400)   # outro tamanho: outra figura
    finally:
        I.definir(None)


def test_artistas_reaproveitados_na_mesma_forma():
    PA._EIXOS.clear()
    _png(_leg(1))
    _, ax, guard = PA._EIXOS[(520, 100)]
    antes = [id(a) for a in [*ax.texts, *ax.patches]]
    _png(_leg(2))                                            # mesma forma
    assert [id(a) for a in [*ax.texts, *ax.patches]] == antes
    _png(_leg(3, acima=True))                                # outra forma: refeitos
    assert len(ax.patches) == 1 + 12 and guard["forma"] == (True, 12, 4)


def test_cores_uma_vez_por_mapa():
    PA._cores_mapa.cache_clear()
    a = PA._cores("jet", 16)
    b = PA._cores("jet", 16)
    assert a == b and a is not b and PA._cores_mapa.cache_info().hits == 1
    import matplotlib
    cm = matplotlib.colormaps["jet"]
    assert a == [tuple(int(round(255 * c)) for c in cm((k + 0.5) / 16)[:3]) for k in range(16)]


def test_mais_rapido_que_refazer_os_artistas():
    legs = [_leg(k) for k in range(30)]

    def refazendo():
        t = time.perf_counter()
        for leg in legs:
            PA._EIXOS[(520, 100)][2].clear()                 # forma esquecida: artistas refeitos (como antes)
            _png(leg)
        return time.perf_counter() - t

    def reaproveitando():
        t = time.perf_counter()
        for leg in legs:
            _png(leg)
        return time.perf_counter() - t
    _png(legs[0])
    lenta, rap = min(refazendo() for _ in range(3)), min(reaproveitando() for _ in range(3))
    assert rap < 0.95 * lenta, (rap, lenta)
