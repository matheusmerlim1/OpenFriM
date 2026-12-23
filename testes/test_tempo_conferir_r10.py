"""Rodada 10 de tempo: Conferir entradas com o comprimento das barras numa conta só (nucleo.sap.nos_meio_lote.
comprimentos_barras, o mesmo float do np.linalg.norm) nas cargas distribuídas e concentradas — os mesmos itens (texto,
ordem) do laço de antes (testes/test_tempo_conferir._cargas_antigo)."""
import numpy as np

from nucleo import conferir_entradas as CE
from nucleo import modelador as M
from nucleo.sap.modelo_sap import CargaBarra, CargaPonto
from testes.test_tempo_conferir import _cargas_antigo


def _modelo():
    m = M.novo_modelo()
    m.secoes["S"] = M.secao_catalogo("W150X29.8", "A36")
    rng = np.random.default_rng(7)
    n = [M.adicionar_no(m, *(rng.normal(size=3) * 3000.0)) for _ in range(40)]
    fs = [M.adicionar_barra(m, a, b, "S") for a, b in zip(n[:-1], n[1:])]
    M.definir_apoio(m, n[0], M.APOIOS["Engaste"])
    d = np.array([0.0, 0.0, -1.0])
    for nome in ("A", "B"):
        p = m.padroes[nome] = M.Padrao(nome, 0.0)
        for k, f in enumerate(fs):
            b = m.barras[f]
            L = float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))
            casos = [(0.0, L, 1.0, 1.0), (0.0, L, 0.0, 0.0), (0.0, L + 0.999999, 2.0, 2.0),
                     (0.0, L + 1.000001, 2.0, 2.0),
                     (-1.5, L / 2, 1e9, 1e9), (L / 2, L / 2, 1e-9, 1e-9)]
            p.barras.append(CargaBarra(f, d, [casos[(k + len(nome)) % len(casos)]]))
            p.pontos.append(CargaPonto(f, d, [L, L + 1.0, L + 1.0000001, -1.0, L / 3][k % 5], [0.0, 5e3, 1e12][k % 3]))
        p.barras.append(CargaBarra(99999, d, [(0.0, 1.0, 1.0, 1.0)]))       # barra que não existe
    return m


def test_cargas_em_barra_iguais_ao_laco_antigo():
    m = _modelo()
    novo, ref = CE._cargas(m, set()), _cargas_antigo(m, set())
    assert novo == ref
    textos = " ".join(x["texto"] for x in ref)
    assert "fora da barra" in textos and "ZERO" in textos and "muito alto" in textos and "concentrada a" in textos


def test_sem_carga_em_barra_nao_calcula_comprimentos(monkeypatch):
    m = _modelo()
    for p in m.padroes.values():
        p.barras, p.pontos = [], []
    monkeypatch.setattr("nucleo.sap.nos_meio_lote.comprimentos_barras", lambda *a: 1 / 0)
    assert CE._cargas(m, set()) == _cargas_antigo(m, set())
