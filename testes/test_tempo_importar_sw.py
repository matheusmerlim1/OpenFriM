"""Importar peça soldada do SOLIDWORKS mais rápido (18/dez): treliça caixão de 4 cantoneiras de 1500 mm levava ~27 s
e a de 3000 mm ~40 s (quase tudo no encaixe do perfil no corte de cada barra) → ~1,5 s e ~1–2 s, modelo bit a bit
igual (conferido com a versão anterior em 47 modelos e 327 encaixes dos testes de SOLIDWORKS):
- encaixe (nucleo.sw_encaixe): grade âncora × ângulo podada por limites exatos e erros reaproveitados entre cortes
  quase iguais (Hausdorff) — só as células que podem ser o mínimo têm a conta exata de antes;
- treliça: fundir só compara segmentos paralelos e perto; vizinhos com as direções dos banzos de uma vez; giro
  automático só na amostra; pontas das barras montadas uma vez.
Cada troca confere com a conta antiga (copiada aqui)."""
import time

import numpy as np
import pytest

from nucleo import leitor_sw as LS
from nucleo import leitor_sw_encaixe as LE
from nucleo import sw_encaixe as E
from nucleo import trelica_orientar as TO
from nucleo import trelica_reconhecer as R
from testes.sw_simulado import dados_sw
from testes.test_trelica_combinar import CASO_A, CASO_B, trelica


# ------------------------------------------------------------------ contas antigas (copiadas)

def _na_linha_antigo(contorno, pc, S, tam, girar):
    """leitor_sw._encaixe_na_linha até 18/dez: todas as células da grade, uma consulta por célula."""
    import math
    from scipy.spatial import cKDTree
    arv = cKDTree(S)
    pontos = LS.pontos_cardinais(contorno)

    def erro(pk, teta):
        return float(arv.query(LS._girar(pc - pk, teta))[0].mean())

    grade = np.radians(np.arange(0, 360, 3.0)) if girar else np.zeros(1)
    limite = max(0.003 * tam, 0.6)

    def buscar(ancoras):
        melhor = None
        for pk in ancoras:
            e = np.array([erro(pk, t) for t in grade])
            i = int(np.argmin(e))
            if melhor is None or e[i] < melhor[0] - 1e-6:
                melhor = (float(e[i]), pk, float(grade[i]))
        e0, pk, t0 = melhor
        for h in ((np.radians(1.0), np.radians(0.2), np.radians(0.05)) if girar else ()):
            cand = [t0 + j * h for j in range(-3, 4)]
            ec = [erro(pk, t) for t in cand]
            t0, e0 = cand[int(np.argmin(ec))], min(ec)
        return e0, pk, t0

    e0, pk, t0 = buscar([pontos[10]] + [pontos[c] for c in pontos if c != 10])
    vert = LS._vertices(contorno) if e0 > limite else []
    if vert:
        e1, pk1, t1 = buscar(vert)
        if e1 < e0:
            e0, pk, t0 = e1, pk1, t1
    if e0 > limite:
        return None
    ang = round(math.degrees(t0) % 360.0, 2)
    for alvo in (0.0, 90.0, 180.0, 270.0, 360.0):
        if abs(ang - alvo) < 0.15:
            ang = alvo % 360.0
    return {"ang": ang, "erro": e0, "linha": np.array(pk, float)}


def _fundir_antigo(segs, tol=R.TOL):
    A = np.array([s[0] for s in segs], float).reshape(-1, 3)
    B = np.array([s[1] for s in segs], float).reshape(-1, 3)
    n = len(A)
    D = np.array([R._canon(R._un(b - a)) for a, b in zip(A, B)])
    pai = list(range(n))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    Lk = np.linalg.norm(B - A, axis=1)
    for i in range(n):
        u = D[i]
        par = np.linalg.norm(np.cross(D, u), axis=1) < np.maximum(R.PARALELO, 2 * tol / np.minimum(Lk, Lk[i]))
        par[: i + 1] = False
        if not par.any():
            continue
        ks = np.where(par)[0]
        da, db = A[ks] - A[i], B[ks] - A[i]
        perp = np.maximum(np.linalg.norm(da - np.outer(da @ u, u), axis=1),
                          np.linalg.norm(db - np.outer(db @ u, u), axis=1))
        for P in (A, B):
            w = P[i] - A[ks]
            perp = np.maximum(perp, np.linalg.norm(w - (w * D[ks]).sum(axis=1)[:, None] * D[ks], axis=1))
        s0i, s1i = sorted((0.0, float((B[i] - A[i]) @ u)))
        lo, hi = np.minimum(da @ u, db @ u), np.maximum(da @ u, db @ u)
        junta = (perp <= tol) & (lo <= s1i + tol) & (hi >= s0i - tol)
        for k in ks[junta]:
            pai[raiz(int(k))] = raiz(i)
    grupos: dict = {}
    for i in range(n):
        grupos.setdefault(raiz(i), []).append(i)
    return list(grupos.values())


def _vizinhos_antigo(geo, f, xi, xj):
    x1 = TO._un(xj - xi)
    M = (xi + xj) / 2
    cand = []
    for g, a, b in geo.banzos:
        if g == f or abs(float(TO._un(b - a) @ x1)) < 0.98:
            continue
        for q in (a, b):
            v = TO._perp(q - M, x1)
            dist = float(np.linalg.norm(v))
            if dist > 1.0:
                cand.append((dist, v / dist))
    cand.sort(key=lambda c: c[0])
    if not cand:
        return None, None
    d1 = cand[0][1]
    d2 = next((v for _, v in cand if abs(float(v @ d1)) < 0.9), None)
    if d2 is None and geo.N is not None:
        d2 = geo.N
    return d1, d2


# ------------------------------------------------------------------ iguais à conta antiga

def _cortes(caso, n_por_membro=1):
    """(contorno, corte 2D) de algumas barras de cada membro da treliça simulada (e o contorno espelhado)."""
    from nucleo import perfis_sw as P
    m, _ = trelica(comp=1500.0, **(CASO_A if caso == "A" else CASO_B))
    out = []
    for mb in dados_sw(m, marcador=True, partir=True)["membros"]:
        ent = P.perfil(mb["segs"], "x")
        aneis = [np.asarray(a, float) for a in ent["contorno"]]
        esp = P._transformar(aneis, lambda a: np.c_[-a[:, 0], a[:, 1]])
        for br in mb["barras"][:n_por_membro]:
            S = LS.corte_2d(br)
            out += [(ent["contorno"], S), (esp, S)]
    return out


@pytest.mark.parametrize("caso", ["A", "B"])
def test_encaixe_igual_ao_antigo_com_e_sem_reaproveitar(caso, monkeypatch):
    cortes = _cortes(caso)
    E._VISTOS.clear()
    novos = [LS._encaixar(c, S) for c, S in cortes]                      # 1ª vez: limites calculados
    ruido = [LS._encaixar(c, S + 1e-7) for c, S in cortes]               # quase iguais: limites reaproveitados
    monkeypatch.setattr(LE, "_encaixe_na_linha", _na_linha_antigo)
    for (c, S), r, rr in zip(cortes, novos, ruido):
        for r1, r0 in ((r, LS._encaixar(c, S)), (rr, LS._encaixar(c, S + 1e-7))):
            assert r1["ang"] == r0["ang"] and r1["erro"] == r0["erro"] and np.array_equal(r1["linha"], r0["linha"])


def test_encaixe_sem_girar_e_contorno_pequeno_igual_ao_antigo(monkeypatch):
    c, S = _cortes("B", 1)[0]
    novos = [LS._encaixar(c, S, girar=False), LS._encaixar(c, S + 5.0)]  # sem girar; corte longe (não encaixa)
    monkeypatch.setattr(LE, "_encaixe_na_linha", _na_linha_antigo)
    antigos = [LS._encaixar(c, S, girar=False), LS._encaixar(c, S + 5.0)]
    for r1, r0 in zip(novos, antigos):
        assert r1["ang"] == r0["ang"] and r1["erro"] == r0["erro"] and np.array_equal(r1["linha"], r0["linha"])


def test_fundir_igual_ao_antigo():
    r = np.random.default_rng(3)
    m, t = trelica(comp=3000.0, **CASO_A)
    segs = [(m.juntas[m.barras[f]["i"]], m.juntas[m.barras[f]["j"]]) for f in t["barras"]]
    a = r.uniform(-500, 500, (150, 3)).round(0)                          # e segmentos soltos, alguns colineares
    b = a + r.choice([0.0, 1.0], (150, 3)) * r.uniform(-400, 400, (150, 3)).round(0)
    segs += [(p, q) for p, q in zip(a, b) if np.linalg.norm(q - p) > 1]
    segs += [(np.array([0.0, 0, 0]), np.array([10.0, 0, 0])), (np.array([11.0, 0.5, 0]), np.array([40.0, 0, 0]))]
    assert [ln["idx"] for ln in R.fundir(segs)] == _fundir_antigo(segs)


def test_vizinhos_igual_ao_antigo():
    m, t = trelica(comp=1500.0, **CASO_A)
    X = {f: (np.asarray(m.juntas[m.barras[f]["i"]], float), np.asarray(m.juntas[m.barras[f]["j"]], float))
         for f in t["barras"]}
    banzos = [f for f in X if abs((X[f][1] - X[f][0])[0]) > 1 and abs((X[f][1] - X[f][0])[1:]).max() < 1e-6]
    geo = TO._Geo(X, banzos)
    for f in banzos + list(X)[:10]:
        for v1, v0 in zip(geo.vizinhos(f, *X[f]), _vizinhos_antigo(geo, f, *X[f])):
            assert (v1 is None and v0 is None) or np.array_equal(v1, v0)


# ------------------------------------------------------------------ tempo

@pytest.mark.parametrize("comp,limite", [(1500.0, 8.0), (3000.0, 10.0)])
def test_importar_trelica_do_solidworks_rapido(comp, limite):
    m, t = trelica(comp=comp, **CASO_A)
    d = dados_sw(m, marcador=True, partir=True)
    E._VISTOS.clear()
    t0 = time.perf_counter()
    m2, r = LS.modelo_de_sw(d)
    dt = time.perf_counter() - t0
    assert r["trelicas"] == ["Treliça-1"] and len(m2.barras) == len(t["barras"])
    assert dt < limite, f"importar a treliça de {comp:.0f} mm levou {dt:.1f} s (antes ~27–40 s; hoje ~1,5 s)"
