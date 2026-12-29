"""Solver interno em lote (vetorizado com numpy) — a mesma conta do solver.py, barra a barra, feita para todas as
barras de uma vez, e a rigidez da estrutura montada e FATORADA UMA VEZ por estrutura (16/dez: andaime de ~6 600 barras
e ~25 combinações levava ~10 s por combinação, metade na fatoração refeita em cada uma).

A estrutura (nós, apoios, barras, seções, materiais, rótulas, vínculos) vira uma chave (hash); combinações com a mesma
malha reaproveitam a rigidez, a fatoração e os dados de cada barra — só a carga muda. Vale também para as iterações
dos cabos/cintas (só tração) e do atrito: estados repetidos não refatoram.

Também aqui: a 2ª ordem e a flambagem com a rigidez geométrica ESPARSA (a densa pedia 46 GiB num andaime real) e a
referência LOCAL dos GDL sem rigidez (sem_rigidez): com a referência global, um link rígido (rigidez ~1e16) fazia o
solver travar a translação transversal dos nós internos dos tubos (~4e3) — deslocamento 0,6 mm contra 19,9 mm do
OpenSees num andaime real; 0,002 mm contra 12,9 mm na grade de teste."""
from __future__ import annotations

import hashlib
import math
import threading
from collections import OrderedDict

import numpy as np

from .modelo import Modelo
from .solver_lote_elem import (acoplamento_sap, centro_cisalhamento, eixos, girar, k_local, kg_local,
                               kg_timoshenko)
from .solver_lote_giro import para_global, para_local, transposta
from .solver_lote_plano import carga_fora_do_plano, plano, plano_geometrico, pode

__all__ = ["para_global", "para_local", "transposta", "carga_fora_do_plano", "plano", "plano_geometrico",
           "pode", "acoplamento_sap", "centro_cisalhamento", "eixos", "girar", "k_local", "kg_local",
           "kg_timoshenko"]   # reexportados (giro, pórtico plano e matrizes de cada barra — solver_lote_elem, r48)

GDL_ESPARSO = 600              # igual a solver.GDL_ESPARSO (lá é a referência; repetido para não importar em ciclo)
MAX_CACHE = 2                  # estruturas fatoradas guardadas (cada uma pode ter centenas de MB num andaime grande)
_cache: OrderedDict = OrderedDict()
_trava = threading.Lock()
_INF = math.inf


def limpar():
    with _trava:
        _cache.clear()
    from . import molde_esparso, ordem_nos_cache, solver_casca_cache
    solver_casca_cache.limpar()
    ordem_nos_cache.limpar()                     # r55: moldes da 2ª ordem (ordem dos nós, submatriz dos livres)
    molde_esparso.limpar()


def aparar(n: int = 1):
    """Depois de editar o modelo (Projeto.atualizar, r28): fica só a estrutura usada por último (e o mesmo nas
    cascas). As chaves são pelo CONTEÚDO: mudou só carga/combinação, a mesma estrutura volta com a rigidez e a
    fatoração prontas (andaime de 9 mil barras: ~1 s a menos por análise); mudou a estrutura, a nova entra e a velha
    sai na seguinte — no máximo uma velha guardada (antes: limpar tudo)."""
    with _trava:
        while len(_cache) > n:
            _cache.popitem(last=False)
    from . import solver_casca_cache
    solver_casca_cache.aparar(n)


def _liberados(mod: Modelo, molas: bool = False) -> list[tuple]:
    """GDL locais liberados (rótula) de cada barra. Ligação semirrígida (k finito): erro no solver interno; com
    molas=True entra como (GDL, k) — só para a chave da malha (OpenSees, que tem a mola)."""
    out = []
    for b in mod.barras:
        rel = []
        for base, lig in ((0, b.lig_i), (6, b.lig_j)):
            if lig.kz == _INF and lig.ky == _INF and not lig.soltos:   # rígida (quase todas): sem o laço (rodada 9)
                continue
            for gdl, k in ((5, lig.kz), (4, lig.ky)):
                if k == 0:
                    rel.append(base + gdl)
                elif math.isfinite(k) and molas:
                    rel.append((base + gdl, float(k)))
                elif math.isfinite(k):              # math: sem o custo de chamada do numpy (25 mil barras)
                    raise NotImplementedError(f"barra {b.id}: ligação semirrígida (mola k={k:g}) não suportada "
                                              "pelo solver interno — troque o motor para OpenSees (Analisar → Motor), "
                                              "que tem a mola")
            rel += [base + g for g in lig.soltos]       # P/V2/V3/T liberados (erros-21)
        out.append(tuple(rel))
    return out


class Estrutura:
    """Dados de todas as barras (lote) e a rigidez elástica da estrutura; a fatoração é feita na 1ª resolução."""

    def __init__(self, mod: Modelo, rel: list[tuple]):
        n, m = len(mod.nos), len(mod.barras)
        self.n, self.ndof = n, 6 * n
        xyz = np.array([[no.x, no.y, no.z] for no in mod.nos], float).reshape(n, 3)
        con = np.array([[b.ni, b.nj, b.secao, b.material] for b in mod.barras], int).reshape(m, 4)
        sec = np.array([[s.A, s.Izz, s.Iyy, s.J, s.Ayy, s.Azz, s.ysc, s.zsc, s.acop] for s in mod.secoes],
                       float).reshape(-1, 9)[con[:, 2] - 1]
        mat = np.array([[mt.E, mt.G] for mt in mod.materiais], float).reshape(-1, 2)[con[:, 3] - 1]
        self.E, self.A, self.Iz, self.Iy = mat[:, 0], sec[:, 0], sec[:, 1], sec[:, 2]
        xi, xj = xyz[con[:, 0] - 1], xyz[con[:, 1] - 1]
        self.L = np.linalg.norm(xj - xi, axis=1)
        self.R = eixos(xi, xj, np.array([b.beta for b in mod.barras], float))
        self.Rt = transposta(self.R)                # (3, 3, m) para T·v / Tᵀ·v (solver_lote_giro)
        from .carga_linear import phi
        self.phy, self.phz = phi(mat[:, 0], mat[:, 1], sec[:, 1], sec[:, 4], self.L), phi(mat[:, 0], mat[:, 1],
                                                                                         sec[:, 2], sec[:, 5], self.L)
        self._k_args = (mat, sec)                  # r51: a kraw das estruturas com rótula é refeita quando pedida
        self._kraw = self._k_local()
        self.grupos = {}                       # rótulas → (barras, c, Mf = kcr·krr⁻¹, Tc da kg)
        por: dict[tuple, list] = {}
        for e, r in enumerate(rel):
            if r:
                por.setdefault(r, []).append(e)
        # r47: sem rótula a k condensada é a própria kraw (nenhuma das duas muda depois): a cópia só com rótulas
        self.k = self.kraw.copy() if por else self.kraw
        for rt, es in por.items():
            es, r = np.array(es), list(rt)
            c = [i for i in range(12) if i not in r]
            kk = self.kraw[es]
            kcc, kcr, krr = kk[:, c][:, :, c], kk[:, c][:, :, r], kk[:, r][:, :, r]
            krr_inv = np.linalg.inv(krr)
            novo = np.zeros_like(kk)
            novo[np.ix_(np.arange(len(es)), c, c)] = kcc - kcr @ krr_inv @ np.swapaxes(kcr, 1, 2)
            self.k[es] = novo
            Tc = np.zeros((len(es), 12, 12))
            Tc[:, c, c] = 1.0
            Tc[np.ix_(np.arange(len(es)), r, c)] = -np.linalg.solve(krr, kk[:, r][:, :, c])
            self.grupos[rt] = (es, c, kcr @ krr_inv, Tc)
        base = 6 * (con[:, :2] - 1)
        self.dofs = np.concatenate([base[:, :1] + np.arange(6), base[:, 1:] + np.arange(6)], axis=1)
        self.ref = self._referencia(mod)
        if por:                                  # r51 (memória): com rótulas a k é outra matriz; a kraw (só das
            self._kraw = None                    # referências) sai antes da K — 1 152 B por elemento (~80 mil: 94 MB)
        self.K = self._esparsa(girar(self.R, self.k), mod)     # r47: a kgl não fica guardada (só monta a K)
        self.lu = None
        self.trava = threading.Lock()

    def _esparsa(self, kgl: np.ndarray, mod: Modelo | None = None, fator: float = 1e5):
        """K esparsa (CSR) — mesma montagem e mesmos vínculos por penalidade de solver._montar_esparsa. Vínculos e
        molas somados com solver_rapido.soma_com_zeros (r31): o K + P do scipy tirava os zeros explícitos dos blocos
        12×12 de TODA a matriz (uma mola de sapata bastava) e a ordem MMD da LU simétrica preenchia bem mais
        (andaime de 119 mil GDL: 9,3 → 5,8 milhões de termos na LU, 0,63 → 0,33 s); mesmos valores."""
        from scipy.sparse import coo_matrix
        from .solver_rapido import soma_com_zeros
        d = self.dofs
        if self.ndof < 2**31 - 1:                # r51 (memória): índices já no int32 que o scipy usaria (a COO
            d = d.astype(np.int32)               # convertia os int64: 4 cópias de 144 índices por elemento no pico)
        K = justa(coo_matrix((kgl.ravel(), (np.repeat(d, 12, axis=1).ravel(), np.tile(d, (1, 12)).ravel())),
                             shape=(self.ndof, self.ndof)).tocsr())
        if mod is not None and getattr(mod, "vinculos", None):
            dg = np.abs(K.diagonal())
            pi, pj, pv = [], [], []
            for a, b, gdl in mod.vinculos:
                for g, v in enumerate(gdl):
                    if v:
                        ia, ib = 6 * (a - 1) + g, 6 * (b - 1) + g
                        kp = fator * max(dg[ia], dg[ib], 1.0)
                        pi += [ia, ib, ia, ib]
                        pj += [ia, ib, ib, ia]
                        pv += [kp, kp, -kp, -kp]
            K = soma_com_zeros(K, coo_matrix((pv, (pi, pj)), shape=(self.ndof, self.ndof)).tocsr())
        if mod is not None and getattr(mod, "molas_par", None):         # molas entre nós, apoio local (erros-25)
            from .molas_par import triplas as triplas_par
            pi, pj, pv = triplas_par(mod, K.diagonal(), fator)
            K = soma_com_zeros(K, coo_matrix((pv, (pi, pj)), shape=(self.ndof, self.ndof)).tocsr())
        from .sapatas_molas import triplas
        mi, mj, mv = triplas(mod) if mod is not None else ([], [], [])      # molas de apoio (sapatas)
        return soma_com_zeros(K, coo_matrix((mv, (mi, mj)), shape=(self.ndof, self.ndof)).tocsr()) if mv else K

    def _k_local(self) -> np.ndarray:
        mat, sec = self._k_args
        return k_local(mat[:, 0], mat[:, 1], *sec[:, :4].T, self.L, sec[:, 4], sec[:, 5], sec[:, 6], sec[:, 7],
                       sec[:, 8])

    @property
    def kraw(self) -> np.ndarray:
        """(m, 12, 12) rigidez local de cada barra antes das rótulas (sem rótula, a própria k; com, refeita: r51)."""
        return self._kraw if self._kraw is not None else self._k_local()

    @property
    def kgl(self) -> np.ndarray:
        """(m, 12, 12) rigidez de cada barra nos eixos globais — refeita quando pedida (r47: ~17 MB por 15 mil
        elementos que só serviam para montar a K)."""
        return girar(self.R, self.k)

    def _referencia(self, mod: Modelo) -> np.ndarray:
        """Rigidez de referência de cada GDL: o maior termo da diagonal (antes das rótulas) das barras que chegam
        no nó, translações e rotações separadas; 0 = nó sem barra."""
        dg = np.abs(np.einsum("mii->mi", self.kraw))
        tr = np.maximum(dg[:, :3].max(axis=1), dg[:, 6:9].max(axis=1))
        ro = np.maximum(dg[:, 3:6].max(axis=1), dg[:, 9:12].max(axis=1))
        ref = np.zeros((self.n, 2))
        for col, v in ((0, tr), (1, ro)):
            for p in (0, 1):
                np.maximum.at(ref[:, col], self.dofs[:, 6 * p] // 6, v)
        return np.repeat(ref, 3, axis=1).ravel()

    def cargas(self, mod: Modelo) -> tuple[np.ndarray, np.ndarray]:
        """(F global, f de cada barra) da combinação — solver._fef_uniforme + temperatura + condensação, em lote."""
        F = np.array([c for no in mod.nos for c in no.carga], dtype=float)
        w = np.array([b.carga_unif for b in mod.barras], float).reshape(-1, 3)
        from .temperatura_barra import do_modelo
        tmp = do_modelo(mod)                       # α·ΔT (m) ou, com gradiente, (m, 3) (erros-16)
        dw = np.array([b.carga_var for b in mod.barras], float).reshape(-1, 3)
        return self.cargas_arrays(F, w, tmp, dw if dw.any() else None)

    def cargas_arrays(self, F: np.ndarray, w: np.ndarray, tmp: np.ndarray,
                      dw: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
        """cargas() com as cargas já em arrays: F (6·n) nodais globais, w (m, 3) distribuídas locais, tmp (m) = dT·α
        (a malha leve das combinações, nucleo/sap/malha_leve, monta estes arrays sem o Modelo). F é alterado.
        dw (m, 3): carga linear, Δw = w(j) − w(i) de cada barra (nucleo.carga_linear.fef_var); None/zeros = uniforme."""
        L = self.L
        f = np.zeros((len(L), 12))
        f[:, 0] = f[:, 6] = -w[:, 0] * L / 2
        f[:, 1] = f[:, 7] = -w[:, 1] * L / 2
        f[:, 5], f[:, 11] = -w[:, 1] * L ** 2 / 12, w[:, 1] * L ** 2 / 12
        f[:, 2] = f[:, 8] = -w[:, 2] * L / 2
        f[:, 4], f[:, 10] = w[:, 2] * L ** 2 / 12, -w[:, 2] * L ** 2 / 12
        if dw is not None and dw.any():
            from .carga_linear import fef_var
            f += fef_var(dw, L, self.phy, self.phz)
        from .temperatura_barra import somar
        somar(f, self.E, self.A, self.Iz, self.Iy, np.asarray(tmp, float))
        for r, (es, c, Mf, _) in self.grupos.items():
            fe = f[es]
            ff = np.zeros_like(fe)
            ff[:, c] = fe[:, c] - np.einsum("mij,mj->mi", Mf, fe[:, list(r)])
            f[es] = ff
        from .temperatura_barra import d0
        d = d0(np.asarray(tmp, float), L)              # distorção/torção imposta (erros-47): −k_condensada·d₀
        if d is not None:
            f -= np.einsum("mij,mj->mi", self.k, d)
        F -= np.bincount(self.dofs.ravel(), para_global(self.R, f, self.Rt).ravel(), minlength=self.ndof)
        return F, f

    def esforcos(self, d: np.ndarray, f: np.ndarray, kg: np.ndarray | None = None) -> np.ndarray:
        k = self.k if kg is None else self.k + kg
        return np.einsum("mij,mj->mi", k, para_local(self.R, d[self.dofs], self.Rt)) + f

    def kg(self, N: np.ndarray, torcao: bool = True, cortante: bool = True) -> np.ndarray:
        """Rigidez geométrica local de cada barra (condensada pelas rótulas como em solver._kg_condensada);
        cortante=False: sem os termos de Timoshenko (o KG do Code_Aster, aster_leitura)."""
        kg = kg_local(N, self.L, self.A, self.Iz, self.Iy, *((self.phy, self.phz) if cortante else (0.0, 0.0)))
        if not torcao:
            kg[:, [3, 3, 9, 9], [3, 9, 3, 9]] = 0.0
        for es, _, _, Tc in self.grupos.values():
            kg[es] = np.swapaxes(Tc, 1, 2) @ kg[es] @ Tc
        return kg


def justa(K):
    """K (CSR) com data/indices do tamanho exato: o tocsr de uma COO com repetidos soma os repetidos e guarda um
    pedaço (vista) dos arrays do tamanho da COO (r47: 2,26 → 1,64 milhão de termos no galpão de 15 mil elementos,
    ~7 MB). Mesmos valores, na mesma ordem."""
    for nome in ("data", "indices"):
        a = getattr(K, nome)
        if a.base is not None and a.base.nbytes > a.nbytes:
            setattr(K, nome, a.copy())
    return K


def sem_rigidez(diag: np.ndarray, ref: np.ndarray, livre: np.ndarray, pen: np.ndarray) -> np.ndarray:
    """GDL livres sem rigidez: diagonal < 1e-12 × a referência LOCAL do GDL (ver Estrutura._referencia); nó sem
    barra (só casca ou vínculo) usa a referência global de antes (o maior termo da diagonal fora das penalidades)."""
    glob = diag[~pen].max() if (~pen).any() else (diag.max() if len(diag) else 0.0)
    r = np.where(ref > 0, ref, glob)
    return livre & (diag < 1e-12 * np.maximum(r, 1.0))


def referencia(mod: Modelo) -> np.ndarray:
    """Referência local dos GDL (para o caminho denso do solver.py, com cascas). Mola na ponta (erros-16): a
    referência é só a escala da rigidez — a ponta com mola entra como rígida."""
    if not mod.barras:
        return np.zeros(6 * len(mod.nos))
    rel = [tuple(g for g in r if not isinstance(g, tuple)) for r in _liberados(mod, molas=True)]
    return Estrutura(mod, rel).ref


def chave(mod: Modelo, rel: list[tuple]) -> str:
    h = hashlib.blake2b(digest_size=20)
    for a in (np.array([[no.x, no.y, no.z] for no in mod.nos], float),
              np.array([no.restricao for no in mod.nos], bool),
              np.array([[b.ni, b.nj, b.secao, b.material] for b in mod.barras], int),
              np.array([b.beta for b in mod.barras], float),
              np.array([[s.A, s.Izz, s.Iyy, s.J, s.Ayy, s.Azz, s.ysc, s.zsc, s.acop] for s in mod.secoes], float),
              np.array([[mt.E, mt.nu] for mt in mod.materiais], float)):
        h.update(a.tobytes() + str(a.shape).encode())
    h.update(repr((rel, [(a, b, tuple(g)) for a, b, g in getattr(mod, "vinculos", None) or []],
                   getattr(mod, "molas", None) or [], getattr(mod, "molas_par", None) or [])).encode())
    return h.hexdigest()


def estrutura(mod: Modelo, ch: str | None = None) -> Estrutura:
    """Estrutura da malha (do cache se a mesma estrutura já foi montada). ch = chave(mod, _liberados(mod)) já
    calculada (a malha leve guarda a do molde: as combinações não refazem o hash de 30 mil elementos)."""
    rel = _liberados(mod) if ch is None else None
    k = chave(mod, rel) if ch is None else ch
    with _trava:                                 # montada uma vez só, mesmo com várias threads pedindo a mesma
        if k in _cache:
            _cache.move_to_end(k)
            return _cache[k]
        est = _cache[k] = Estrutura(mod, _liberados(mod) if rel is None else rel)
        while len(_cache) > MAX_CACHE:
            _cache.popitem(last=False)
        return est
