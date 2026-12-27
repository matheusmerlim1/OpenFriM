"""Guardados da montagem esparsa do solver interno (modelos com casca — os que não vão ao lote de solver_lote):
a parte das cascas da rigidez (CSR) e a fatoração da rigidez livre (rodada 5 de tempo, 23/dez). Antes cada
combinação montava as 3 600 cascas da laje de novo e refatorava a mesma matriz (~0,2 s cada); agora a 1ª combinação
fatora e as demais só resolvem — uma fatoração, vários lados direitos.

Chaves pelo CONTEÚDO (bytes): rigidez das cascas por coordenadas dos nós, conectividade e propriedades; fatoração
pelos bytes da matriz livre (dados, índices, ponteiros). Mesma entrada → o mesmo resultado, bit a bit; qualquer
mudança (outra malha, outro apoio, cabo frouxo) é outra chave."""
from __future__ import annotations

import hashlib
import threading
import weakref
from collections import OrderedDict

import numpy as np

MAX = 2                           # entradas de cada guardado (uma fatoração de laje grande: dezenas de MB)
_cascas: OrderedDict = OrderedDict()
_lus: OrderedDict = OrderedDict()
_sistemas: OrderedDict = OrderedDict()     # r53: sistema da 1ª ordem por molde de cascas (sistema())
_trava = threading.Lock()
_fazendo: dict = {}             # chave → trava da fatoração em andamento
_formas: dict = {}              # r54: (forma, nnz) → trava da fatoração de matriz nova em andamento


def limpar() -> None:
    with _trava:
        _cascas.clear()
        _lus.clear()
        _sistemas.clear()
        _fazendo.clear()
        _formas.clear()


def soltar_fatoradas() -> None:
    """Solta as fatorações guardadas (fatorada) — casca-3: a 2ª ordem/flambagem em cascas não usa a da 1ª ordem e
    no galpão ela segura centenas de MB."""
    with _trava:
        _lus.clear()


def aparar(n: int = 1) -> None:
    """Só as n entradas usadas por último de cada guardado (chaves por conteúdo; solver_lote.aparar)."""
    with _trava:
        for d in (_cascas, _lus, _sistemas):
            while len(d) > n:
                d.popitem(last=False)


def _guardar(d: OrderedDict, ch, v):
    d[ch] = v
    while len(d) > MAX:
        d.popitem(last=False)
    return v


def _hash(*arrs) -> str:
    """blake2b dos bytes + forma/tipo de cada array. r53: os bytes vão direto da memória do array (antes tobytes()
    e a soma com o texto faziam 2 cópias — ~160 MB transitórios na matriz livre do galpão em cascas); o hash é o
    mesmo (blake2b em partes = blake2b da concatenação)."""
    h = hashlib.blake2b(digest_size=20)
    for a in arrs:
        a = np.ascontiguousarray(a)
        h.update(memoryview(a).cast("B") if a.size else b"")
        h.update(str((a.shape, a.dtype.str)).encode())
    return h.hexdigest()


class Chave:
    """Chave de um sistema guardado (sistema()): quando o dono (o molde) a solta, o sistema sai do guardado."""

    def __init__(self):
        weakref.finalize(self, _soltar, id(self))


def _soltar(i: int) -> None:
    with _trava:
        _sistemas.pop(i, None)


def sistema(chave: Chave) -> dict:
    """Guardado do sistema da 1ª ordem de uma malha de cascas (solver_montagem.resolver_1a, sistema=): K, GDL
    livres e fatoração, por molde (chave = Chave guardada no molde). Só o último (cada um segura uma fatoração;
    sai também quando o molde morre)."""
    i = id(chave)
    with _trava:
        if i not in _sistemas:
            _sistemas.clear()
            _sistemas[i] = {}
        return _sistemas[i]


def _tipo_indice(ndof: int, nnz: int):
    """Tipo dos índices que a coo_matrix usaria (int32 enquanto cabe): I/J já nele, a coo não faz a cópia
    (r53: galpão em cascas, 26 M triplas — I e J em int64 eram 2 × 209 MB, mais 2 × 104 MB da conversão)."""
    return np.int32 if max(ndof, nnz) < np.iinfo(np.int32).max else np.int64


def cascas_esparsa(mod, ndof: int):
    """K (CSR, ndof × ndof) só das cascas de mod — a mesma k de areas.k_casca (em lote, areas_lote); None sem
    casca."""
    cascas = getattr(mod, "cascas", None) or []
    if not cascas:
        return None
    nos = sorted({n for c in cascas for n in c["nos"]})
    xyz = np.array([[mod.no(n).x, mod.no(n).y, mod.no(n).z] for n in nos], float)
    con = np.array([n for c in cascas for n in c["nos"]], np.int64)
    ncon = np.array([len(c["nos"]) for c in cascas], np.int64)
    props = np.array([[float(c["E"]), float(c["nu"]), float(c["t"])] for c in cascas], float)
    tipos = "|".join(c["tipo"] + (f"/f{c.get('fina', '')}/e{c.get('exc', '')}/g{c.get('giro', '')}"
                                  if c.get("fina") or c.get("exc") or c.get("giro") else "")
                     for c in cascas).encode()     # Fina/deslocada/giro relativo (casca_formulacao)
    ch = _hash(np.array(nos, np.int64), xyz, con, ncon, props, np.frombuffer(tipos, np.uint8), np.array([ndof]))
    with _trava:
        if ch in _cascas:
            _cascas.move_to_end(ch)
            return _cascas[ch]
    from scipy.sparse import coo_matrix
    from .areas_lote import k_cascas_modelo
    ks = k_cascas_modelo(mod, cascas)
    if (ncon == 4).all():                # r52: as mesmas triplas, na mesma ordem, sem 3 listas de 1 array por casca
        d = (6 * (con.reshape(-1, 4) - 1))[:, :, None] + np.arange(6)
        d = d.reshape(len(cascas), 24).astype(_tipo_indice(ndof, len(cascas) * 576))   # r53: int32 = o da coo
        I = np.repeat(d, 24, axis=1).ravel()
        J = np.tile(d, (1, 24)).ravel()
        V = np.empty(len(cascas) * 576)
        for e, k in enumerate(ks):
            V[576 * e:576 * (e + 1)] = k.ravel()
            ks[e] = None                 # cada k sai da memória ao ir para V
        del d
    else:
        I, J, V = [], [], []
        for c, k in zip(cascas, ks):
            d = np.array([6 * (n - 1) + g for n in c["nos"] for g in range(6)])
            I.append(np.repeat(d, len(d)))
            J.append(np.tile(d, len(d)))
            V.append(k.ravel())
        I, J, V = np.concatenate(I), np.concatenate(J), np.concatenate(V)
    del ks
    K = coo_matrix((V, (I, J)), shape=(ndof, ndof)).tocsr()
    with _trava:
        return _guardar(_cascas, ch, K)


def fatorada(A, refazer=None, produto=None, nos=None):
    """b → A⁻¹·b (solver_rapido.lu_simetrica) guardada pelos bytes de A (CSC): a mesma matriz não é refatorada.
    refazer/produto: os de lu_simetrica (a fatoração não segura a cópia de A). r54: chave (forma, nnz, hash); sem
    nenhuma guardada nem em andamento com a mesma forma e nnz a matriz é nova com certeza — o hash (~0,2 s na matriz
    livre do galpão em cascas) é feito numa thread enquanto o SuperLU fatora (os dois soltam o GIL). nos = nó de
    cada coluna de A (casca-3): ordem de eliminação MMD no grafo dos nós (ordem_nos)."""
    from .solver_rapido import lu_simetrica
    A.sort_indices()
    forma = (A.shape, A.nnz)
    with _trava:
        nova = forma not in _formas and not any(isinstance(k, tuple) and k[0] == forma for k in _lus)
        if nova:
            _formas[forma] = vez_forma = threading.Lock()
            vez_forma.acquire()
        else:
            vez_forma = _formas.get(forma)
    if nova:
        try:
            return _fatorar_nova(A, forma, refazer, produto, nos)
        finally:
            with _trava:
                _formas.pop(forma, None)
            vez_forma.release()
    if vez_forma is not None:                        # a mesma forma sendo fatorada por outra thread: espera
        with vez_forma:
            pass
    ch = (forma, _hash(A.data, A.indices, A.indptr, np.array(A.shape)))
    with _trava:
        if ch in _lus:
            _lus.move_to_end(ch)
            return _lus[ch]
        vez = _fazendo.setdefault(ch, threading.Lock())
    with vez:                                        # threads com a mesma matriz (1ª ordem em paralelo, rodada
        with _trava:                                 # 10): a 1ª fatora, as outras esperam e usam a dela
            if ch in _lus:
                return _lus[ch]
        resolve = _seguro(lu_simetrica(A, fator=_fator(A, nos), refazer=refazer, produto=produto))
        with _trava:
            _fazendo.pop(ch, None)
            return _guardar(_lus, ch, resolve)


def guardada(A):
    """A fatorada de A já guardada (fatorada) ou None — sem fatorar (casca-3: flambagem com a LU da 1ª ordem)."""
    A.sort_indices()
    ch = ((A.shape, A.nnz), _hash(A.data, A.indices, A.indptr, np.array(A.shape)))
    with _trava:
        r = _lus.get(ch)
        if r is not None:
            _lus.move_to_end(ch)
        return r


def _fator(A, nos):
    """fator_simetrico com a ordem pelos nós (None sem nos: lu_simetrica faz a de sempre)."""
    if nos is None:
        return None
    from .solver_rapido import fator_simetrico
    return fator_simetrico(A, nos)


def _fatorar_nova(A, forma, refazer, produto, nos=None):
    from .solver_rapido import lu_simetrica
    saida: dict = {}

    def calcular():
        try:
            saida["h"] = _hash(A.data, A.indices, A.indptr, np.array(A.shape))
        except BaseException as e:  # noqa: BLE001 — sobe na thread de quem chamou
            saida["e"] = e
    t = threading.Thread(target=calcular, name="openfrim-hash-lu", daemon=True)
    t.start()
    try:
        resolve = _seguro(lu_simetrica(A, fator=_fator(A, nos), refazer=refazer, produto=produto))
    finally:
        t.join()
    if "e" in saida:
        raise saida["e"]
    with _trava:
        return _guardar(_lus, (forma, saida["h"]), resolve)


def _seguro(resolve):
    trava = threading.Lock()

    def seguro(b):
        with trava:                                  # SuperLU.solve não é garantidamente reentrante
            return resolve(b)
    return seguro
