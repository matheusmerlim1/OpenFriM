"""Estado de definição do esboço guardado (rodada 6 de tempo, 18/dez): a árvore e a vista do esboço calculavam o
mesmo estado a cada desenho (abrir, Ctrl+Z, ✓ de feature — ~0,2–0,4 s cada no modelo grande). estado_guardado
devolve o já calculado só se NADA de que ele depende mudou (assinatura exata por pickle)."""
import numpy as np

from nucleo import esboco as S
from nucleo import modelador as M
from nucleo.relacoes import estado as E
from nucleo.relacoes.operacoes import adicionar_cota, adicionar_relacao


def _modelo():
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    pl = next(p for p in S.planos_do_modelo(m) if p.nome == "Plano XY (Z = 0)")
    k = S.adicionar_linha(m, np.array([0.0, 0.0, 0.0]), np.array([1000.0, 300.0, 0.0]), pl.nome)
    S.adicionar_linha(m, np.array([1000.0, 300.0, 0.0]), np.array([1000.0, 900.0, 0.0]), pl.nome)
    return m, f"L{e['linhas'][k]['id']}"


def test_igual_ao_estado_e_refaz_quando_muda(monkeypatch):
    m, ref = _modelo()
    n = []
    orig = E.estado
    monkeypatch.setattr(E, "estado", lambda mm: (n.append(1), orig(mm))[1])
    a = E.estado_guardado(m)
    assert a == orig(m) and E.estado_guardado(m) is a and len(n) == 1
    adicionar_relacao(m, "horizontal", [ref])                       # relação nova
    b = E.estado_guardado(m)
    assert b == orig(m) and len(n) == 2 and b["gl"] != a["gl"]
    adicionar_cota(m, "comprimento", [ref], 1270)                   # cota nova
    c = E.estado_guardado(m)
    assert c == orig(m) and len(n) == 3
    m.esboco["cotas"][-1]["valor"] = 1270.0000001                   # só o valor da cota
    E.estado_guardado(m)
    m.esboco["linhas"][1]["b"] = np.array([1000.0, 900.0, 1e-9])    # coordenada mínima
    E.estado_guardado(m)
    M.adicionar_no(m, 1000.0, 900.0, 0.0)                           # nó do modelo (ponto fixo)
    d = E.estado_guardado(m)
    assert len(n) == 6 and d == orig(m)
    assert E.estado_guardado(m) is d and len(n) == 6
