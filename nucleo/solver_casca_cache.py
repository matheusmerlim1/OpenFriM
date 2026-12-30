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
    no galpão ela segura centenas de MB. Tempo r65: também o sistema da 1ª ordem por molde (sistema(): K, GDL livres
    e a MESMA fatoração) — só _lus saía e a LU da 1ª ordem continuava viva no sistema durante a LU da 2ª ordem
    (~1 GB de memória reservada pelo SuperLU a mais; a 2ª ordem do galpão em cascas não cabia). A 1ª ordem seguinte
    monta e fatora de novo: as mesmas matrizes, o mesmo resultado."""
    with _trava:
        _lus.clear()
        _sistemas.clear()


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


# campos da casca que mudam a k (casca_formulacao.k_elemento). Casca-4: dkq (Shell-Thin/Plate-Thin), mod e modf
# (modificadores) faltavam na chave — Shell-Thin depois de Shell-Thick na mesma malha reusava a K da outra
ESPECIAIS = ("fina", "exc", "giro", "dkq", "mod", "modf")


def cascas_esparsa(mod, ndof: int, guardar: bool | None = True):
    """K (CSR, ndof × ndof) só das cascas de mod — a mesma k de areas.k_casca (em lote, areas_lote); None sem
    casca. guardar=None (r56: 1ª ordem com o sistema guardado no molde, que já segura K e a fatoração): só fica no
    guardado se for pequena (≤ FRACAO_GUARDAR do orçamento de memória) — no galpão em cascas eram ~500 MB a mais
    durante a fatoração."""
    cascas = getattr(mod, "cascas", None) or []
    if not cascas:
        return None
    nos = sorted({n for c in cascas for n in c["nos"]})
    xyz = np.array([[mod.no(n).x, mod.no(n).y, mod.no(n).z] for n in nos], float)
    con = np.array([n for c in cascas for n in c["nos"]], np.int64)
    ncon = np.array([len(c["nos"]) for c in cascas], np.int64)
    props = np.array([[float(c["E"]), float(c["nu"]), float(c["t"])] for c in cascas], float)
    tipos = "|".join(c["tipo"] + ("/" + "/".join(f"{x}{c.get(x, '')}" for x in ESPECIAIS)
                                  if any(c.get(x) for x in ESPECIAIS) else "")
                     for c in cascas).encode()     # tudo o que muda a k (casca_formulacao.k_elemento)
    ch = _hash(np.array(nos, np.int64), xyz, con, ncon, props, np.frombuffer(tipos, np.uint8), np.array([ndof]))
    with _trava:
        if ch in _cascas:
            _cascas.move_to_end(ch)
            return _cascas[ch]
    if (ncon == 4).all():                # r56: a CSR direto, sem as triplas I, J, V (bit a bit a coo → csr)
        K = _csr_quads(mod, cascas, con.reshape(-1, 4), ndof)
    else:
        from scipy.sparse import coo_matrix
        from .areas_lote import k_cascas_modelo
        I, J, V = [], [], []
        for c, k in zip(cascas, k_cascas_modelo(mod, cascas)):
            d = np.array([6 * (n - 1) + g for n in c["nos"] for g in range(6)])
            I.append(np.repeat(d, len(d)))
            J.append(np.tile(d, len(d)))
            V.append(k.ravel())
        I, J, V = np.concatenate(I), np.concatenate(J), np.concatenate(V)
        K = _justa(coo_matrix((V, (I, J)), shape=(ndof, ndof)).tocsr())
    if guardar is None and _mb(K) > FRACAO_GUARDAR * _orcamento():
        return K
    with _trava:
        return _guardar(_cascas, ch, K)


FRACAO_GUARDAR = 0.1


def _mb(K) -> float:
    return (K.data.nbytes + K.indices.nbytes + K.indptr.nbytes) / 2 ** 20


def _orcamento() -> float:
    from .paralelo import orcamento_mb
    return orcamento_mb()


BLOCO_K = 32000                 # cascas por vez em _csr_quads (k, posições: ~450 MB; cada bloco relê os nós)


def _csr_quads(mod, cascas: list, con: np.ndarray, ndof: int):
    """K das cascas de 4 nós (CSR) = coo_matrix((V, (I, J))).tocsr() das triplas de sempre (k de cada casca, linha
    a linha: I = repeat(d, 24), J = tile(d, 24)), bit a bit, sem montar I, J e V (r56: no galpão em cascas de 129
    mil cascas eram 3 × ~600 MB ao lado da CSR e das 129 mil k guardadas ao mesmo tempo). Os termos vão direto à
    posição que o coo_tocsr do SciPy daria (em cada linha, na ordem das triplas: casca a casca, coluna a coluna) e a
    soma dos repetidos é a mesma (sum_duplicates). As k saem em blocos de BLOCO_K cascas."""
    from scipy.sparse import csr_matrix
    from .areas_lote import k_cascas_modelo
    m = len(cascas)
    nos = con - 1                                                   # (m, 4) 0-based
    it = _tipo_indice(ndof, m * 576)
    flat = nos.ravel()
    ordem = np.argsort(flat, kind="stable")                         # ocorrências de cada nó, na ordem das cascas
    cont = np.bincount(flat, minlength=ndof // 6)
    ini = np.zeros(len(cont) + 1, np.int64)
    np.cumsum(cont, out=ini[1:])
    rank = np.empty(len(flat), np.int64)
    rank[ordem] = np.arange(len(flat)) - ini[flat[ordem]]           # quantas cascas antes desta tocam o nó
    del ordem, ini
    indptr = np.zeros(ndof + 1, it)
    np.cumsum(np.repeat(24 * cont, 6), out=indptr[1:])
    del cont
    indices = np.empty(m * 576, it)
    data = np.empty(m * 576)
    rank = np.repeat(rank.reshape(m, 4), 6, axis=1)                 # (m, 24): a da linha 6·nó + g
    for e0 in range(0, m, BLOCO_K):
        e1 = min(m, e0 + BLOCO_K)
        d = (6 * nos[e0:e1])[:, :, None] + np.arange(6)
        d = d.reshape(e1 - e0, 24)
        pos = (indptr[d].astype(np.int64) + 24 * rank[e0:e1])[:, :, None] + np.arange(24)
        indices[pos] = np.broadcast_to(d[:, None, :], pos.shape)
        ks = k_cascas_modelo(mod, cascas[e0:e1])
        data[pos] = np.stack(ks)
        del ks, pos, d
    K = csr_matrix((data, indices, indptr), shape=(ndof, ndof))
    del indices, data
    K.sum_duplicates()
    return _justa(K)


def _justa(K):
    """K com data/indices do tamanho exato: o sum_duplicates do SciPy deixa vistas do vetor das triplas quando sobra
    mais da metade (galpão em cascas: 74 M triplas → 42 M termos, ~380 MB a mais guardados no cache). Os mesmos
    valores, só cópias justas."""
    for nome in ("data", "indices"):
        a = getattr(K, nome)
        if a.base is not None and a.base.size > a.size:
            setattr(K, nome, a.copy())
    return K


def fatorada(A, refazer=None, produto=None, nos=None):
    """b → A⁻¹·b (solver_rapido.lu_simetrica) guardada pelos bytes de A (CSC): a mesma matriz não é refatorada.
    refazer/produto: os de lu_simetrica (a fatoração não segura a cópia de A). r54: chave (forma, nnz, hash); sem
    nenhuma guardada nem em andamento com a mesma forma e nnz a matriz é nova com certeza — o hash (~0,2 s na matriz
    livre do galpão em cascas) é feito numa thread enquanto o SuperLU fatora (os dois soltam o GIL). nos = nó de
    cada coluna de A (casca-3): ordem de eliminação MMD no grafo dos nós (ordem_nos)."""
    from .ordem_nos import Caixa
    from .solver_rapido import lu_simetrica
    X = A                                            # tempo-57: Caixa = A solta antes da LU (ordem_nos.Caixa)
    del A
    if isinstance(X, Caixa) and (refazer is None or produto is None or nos is None):
        X = X.A                                      # sem refazer/produto a fatoração segura A: não solta
    M = X.A if isinstance(X, Caixa) else X
    M.sort_indices()
    forma = (M.shape, M.nnz)
    del M
    with _trava:
        nova = forma not in _formas and not any(isinstance(k, tuple) and k[0] == forma for k in _lus)
        if nova:
            _formas[forma] = vez_forma = threading.Lock()
            vez_forma.acquire()
        else:
            vez_forma = _formas.get(forma)
    if nova:
        try:
            return _fatorar_nova(X, forma, refazer, produto, nos)
        finally:
            with _trava:
                _formas.pop(forma, None)
            vez_forma.release()
    if vez_forma is not None:                        # a mesma forma sendo fatorada por outra thread: espera
        with vez_forma:
            pass
    ch = (forma, _hash_matriz(X))
    with _trava:
        if ch in _lus:
            _lus.move_to_end(ch)
            return _lus[ch]
        vez = _fazendo.setdefault(ch, threading.Lock())
    with vez:                                        # threads com a mesma matriz (1ª ordem em paralelo, rodada
        with _trava:                                 # 10): a 1ª fatora, as outras esperam e usam a dela
            if ch in _lus:
                return _lus[ch]
        resolve = _seguro(lu_simetrica(X, fator=_fator(X, nos), refazer=refazer, produto=produto))
        with _trava:
            _fazendo.pop(ch, None)
            return _guardar(_lus, ch, resolve)


def _hash_matriz(X) -> str:
    """_hash dos bytes da matriz (X: a matriz ou a Caixa com ela)."""
    from .ordem_nos import Caixa
    M = X.A if isinstance(X, Caixa) else X
    return _hash(M.data, M.indices, M.indptr, np.array(M.shape))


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


def _fatorar_nova(X, forma, refazer, produto, nos=None):
    from .ordem_nos import Caixa
    from .solver_rapido import lu_simetrica
    saida: dict = {}

    def calcular():
        try:
            saida["h"] = _hash_matriz(X)
        except BaseException as e:  # noqa: BLE001 — sobe na thread de quem chamou
            saida["e"] = e
    t = threading.Thread(target=calcular, name="openfrim-hash-lu", daemon=True)
    if isinstance(X, Caixa):
        X.esperar(t)                                 # a caixa só solta A depois do hash
    t.start()
    try:
        resolve = _seguro(lu_simetrica(X, fator=_fator(X, nos), refazer=refazer, produto=produto))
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
