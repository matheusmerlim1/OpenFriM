"""Corte do SÓLIDO 3D do Aparar/Estender de perfil (nucleo.aparar_perfil): para cada feature, o plano onde cada corpo
termina — {(barra, ponta): (origem, normal para fora da barra)}, o mesmo formato do Tratamento de canto
(cantos.planos_de_corte junta os dois; perfil_ui.malha_modelo e acessorios cortam com cantos.cortar).

- Aparar no limite com corpos: a face do perfil-limite virada para o corpo (plano ⟂ à direção do corpo tirada a
  componente ao longo do limite, encostado no ponto mais afastado do contorno do limite nessa direção — a mesa do I,
  a parede do tubo).
- Face/plano: o próprio plano.
- Meia-esquadria e topo: cantos.planos_no no ponto onde os eixos se cruzam.
Folga recua o corte. Sem "Permitir extensão", corpo que não chega ao corte fica sem corte.
Calculado da geometria atual (não do que foi aplicado), então a prévia mostra o corte antes do ✓."""
from __future__ import annotations

import numpy as np

from .cantos import _alcance                    # quanto o perfil vai do eixo na direção d (o mesmo dos cantos)


def _sol(m, f, solidos):
    from .perfil_3d import solido
    if f not in solidos:
        solidos[f] = solido(m, f)
    return solidos[f]


def _corte_ok(E, X2, o, nrm, estender) -> bool:
    """O plano (o, nrm) corta a barra de ponta E (outra X2)? Sem extensão: só se o plano não está além da ponta."""
    d = (X2 - E) / np.linalg.norm(X2 - E)
    den = float(d @ nrm)
    if abs(den) < 1e-9:
        return False
    s = float((o - E) @ nrm) / den                       # quanto o corte entra (+) ou sai (−) a partir da ponta
    return estender or s >= -TOL


def _face_do_limite(m, f, g, solidos, folga):
    """(ponta de f, origem, normal) do corte de f na face de g virada para ele."""
    A, B = _eixo(m, f)
    C, D = _eixo(m, g)
    u, v = (B - A) / np.linalg.norm(B - A), (D - C) / np.linalg.norm(D - C)
    r = encontro_retas(A, u, C, v)
    if r is None:
        return None
    Q = r[1]
    ponta, E, X2 = _ponta_mais_perto(m, f, lambda q: float(np.linalg.norm(np.cross(q - C, v))))
    d = (X2 - E) / np.linalg.norm(X2 - E)                # da ponta para dentro do corpo
    n = d - float(d @ v) * v
    if np.linalg.norm(n) < 1e-9:
        return None
    n /= np.linalg.norm(n)
    h = _alcance(_sol(m, g, solidos)[0], Q, n)
    return ponta, E, X2, Q + n * (h + folga), -n


def _feature(m, a: dict, solidos: dict) -> dict:
    out = {}
    folga, est = float(a.get("folga", 0.0)), bool(a.get("estender", True))
    perto = _perto_de_limites(m, a)
    if a["tipo"] != "fim":
        from .cantos import planos_no
        f, g = achar(m, a["corpos"][0], perto), achar(m, a["limites"][0])
        if f is None or g is None or f == g:
            return out
        A, B = _eixo(m, f)
        C, D = _eixo(m, g)
        r = encontro_retas(A, (B - A) / np.linalg.norm(B - A), C, (D - C) / np.linalg.norm(D - C))
        if r is None or np.linalg.norm(r[0] - r[1]) > TOL:
            return out
        P = r[1]
        pontas, dirs = {}, {}
        for h in (f, g):
            ponta, E, X2 = _ponta_mais_perto(m, h, lambda q: float(np.linalg.norm(q - P)))
            if not est and float((P - E) @ (X2 - E)) < -TOL * np.linalg.norm(X2 - E):
                return out
            pontas[h], dirs[h] = ponta, (X2 - P) / np.linalg.norm(X2 - P)
            _sol(m, h, solidos)
        ordem = {"esquadria": [f, g], "topo1": [g, f], "topo2": [f, g]}[a["tipo"]]
        return planos_no(P, ordem, pontas, dirs, solidos, "esquadria" if a["tipo"] == "esquadria" else "topo1",
                         folga)
    for rf in a["corpos"]:
        f = achar(m, rf, perto)
        if f is None:
            continue
        if a["modo"] == "plano":
            pl = a["plano"]
            o, n = np.asarray(pl["o"], float), np.asarray(pl["n"], float)
            ponta, E, X2 = _ponta_mais_perto(m, f, lambda q: abs(float((q - o) @ n)))
            nrm = n if float((X2 - o) @ n) < 0 else -n       # para fora do que fica
            o2 = o - nrm * folga
        else:
            gs = [g for g in (achar(m, x) for x in a["limites"]) if g is not None and g != f]
            res = [x for x in (_face_do_limite(m, f, g, solidos, folga) for g in gs) if x is not None]
            if not res:
                continue
            ponta, E, X2, o2, nrm = min(res, key=lambda x: float(np.linalg.norm(x[3] - x[1])))
        if _corte_ok(E, X2, o2, nrm, est):
            out[(f, ponta)] = (o2, nrm)
    return out


def planos(m, e: dict, solidos: dict | None = None) -> dict:
    """{(barra, ponta): (origem, normal)} de todas as features (a última vale)."""
    solidos = {} if solidos is None else solidos
    out = {}
    for a in e.get("aparos", []):
        if a.get("_oculto"):
            continue                                         # sendo editada: a prévia está no lugar
        try:
            out.update(_feature(m, a, solidos))
        except (KeyError, ValueError, ZeroDivisionError, FloatingPointError, IndexError):
            continue
    return out


# no fim: o aparar_perfil importa planos daqui no fim dele — assim qualquer um dos dois pode ser importado primeiro
from .aparar_perfil import TOL, _eixo, _ponta_mais_perto, _perto_de_limites, achar, encontro_retas  # noqa: E402
