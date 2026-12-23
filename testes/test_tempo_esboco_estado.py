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


def test_assinatura_sem_reduce_do_numpy(monkeypatch):
    """Rodada 7: os vetores entram na assinatura como (tipo, forma, bytes), sem o __reduce_ex__ do numpy (um import
    por vetor, caro com o PySide6 carregado). A assinatura continua exata: muda com 1 bit de qualquer coordenada,
    com o tipo ou a forma, e é a mesma para cópias iguais."""
    import copy
    import pickle
    m, _ = _modelo()
    a = E.assinatura(m)
    assert E.assinatura(copy.deepcopy(m)) == a
    chamadas = []
    orig = np.ndarray.__reduce_ex__
    monkeypatch.setattr(pickle, "dumps", lambda *x, **k: chamadas.append(1) or orig)   # não usa pickle.dumps
    assert E.assinatura(m) == a and not chamadas
    monkeypatch.undo()
    ln = m.esboco["linhas"][1]
    ln["b"] = np.nextafter(ln["b"], np.inf)                           # 1 bit
    assert E.assinatura(m) != a
    m2, _ = _modelo()
    m2.esboco["linhas"][1]["b"] = m2.esboco["linhas"][1]["b"].astype(np.float32)   # mesmo valor, outro tipo
    assert E.assinatura(m2) != a
    m3, _ = _modelo()
    m3.esboco["linhas"][1]["b"] = m3.esboco["linhas"][1]["b"].reshape(1, 3)        # outra forma
    assert E.assinatura(m3) != a
    v = pickle.loads(E.assinatura(m))                                 # e volta (o pickle continua válido)
    assert np.array_equal(v[0][1]["b"], ln["b"])
