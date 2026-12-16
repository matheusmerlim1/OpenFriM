"""Arestas dos perfis como referência no esboço (como as arestas do modelo no SOLIDWORKS): cada barra paralela ao plano
do esboço dá as linhas que o sólido do perfil mostra visto de frente para o plano — as faces de fora e as de dentro
(ex.: a borda interna da aba do I). Viram linhas de construção do esboço com ``"ref_perfil": {"barra", "k", "n"}``:
pontas fixas (como as de membro), aceitam snap, cotas (distância ponto–linha / entre linhas) e relações (coincidente,
colinear) iguais às linhas de eixo. Ao trocar o perfil, ``atualizar`` refaz as posições (a k-ésima aresta de n) e o
solver arrasta o que estava preso nelas. Limite: o comprimento é o do eixo da barra (sem o recorte do tratamento de
canto)."""
from __future__ import annotations

import numpy as np

TOL_OFF = 0.05          # mm: offsets iguais = mesma aresta


def offsets(m, f: int, normal) -> tuple[list[float], np.ndarray, np.ndarray, np.ndarray]:
    """(offsets das arestas ao longo de w = n × u, ponto do eixo na ponta i, vetor do eixo, w). Aresta = face do perfil
    perpendicular ao plano (segmento do contorno sem extensão em w) ou o extremo do contorno."""
    from .perfil_3d import solido
    rs, vet = solido(m, f)
    vet = np.asarray(vet, float)
    u = vet / np.linalg.norm(vet)
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    w = np.cross(n, u)
    w /= np.linalg.norm(w)
    P0 = np.asarray(m.juntas[m.barras[f]["i"]], float)
    s_todos, s_faces = [], []
    for r in rs:
        r = np.asarray(r, float)
        s = (r - P0) @ w
        s_todos += list(s)
        for k in range(len(r)):
            a, b = r[k], r[(k + 1) % len(r)]
            if abs(s[k] - s[(k + 1) % len(r)]) < TOL_OFF and np.linalg.norm(b - a) > 0.5:
                s_faces.append(float(s[k]))
    cand = sorted(s_faces + [min(s_todos), max(s_todos)])
    out = []
    for s in cand:
        if not out or s - out[-1] > TOL_OFF:
            out.append(s)
    return out, P0, vet, w


def paralela(m, f: int, plano, tol: float = 1e-6) -> bool:
    b = m.barras[f]
    d = np.asarray(m.juntas[b["j"]], float) - np.asarray(m.juntas[b["i"]], float)
    L = float(np.linalg.norm(d))
    return L > 0 and abs(float(d @ plano.normal)) / L < tol


def arestas(m, f: int, plano) -> list[tuple[np.ndarray, np.ndarray]]:
    """Linhas (a, b), projetadas no plano, das arestas do perfil da barra f, da de menor offset à de maior."""
    ss, P0, vet, w = offsets(m, f, plano.normal)

    def proj(p):
        return p - plano.distancia(p) * plano.normal
    return [(proj(P0 + w * s), proj(P0 + vet + w * s)) for s in ss]


def criar(m, plano, esboco: str | None, barras) -> list[str]:
    """Linhas de referência das arestas das barras (paralelas ao plano) no esboço; as que já existem não repetem."""
    from .esboco import esboco_do_modelo
    from .esboco_modelo.linhas import nova_linha
    e = esboco_do_modelo(m)
    ja = {(ln["ref_perfil"]["barra"], ln["ref_perfil"]["k"]) for ln in e["linhas"]
          if ln.get("ref_perfil") and ln.get("esboco") == esboco and ln.get("plano") == plano.nome}
    novas = []
    for f in barras:
        if f not in m.barras or not paralela(m, f, plano):
            continue
        try:
            ls = arestas(m, f, plano)
        except (KeyError, ValueError, ZeroDivisionError, FloatingPointError):
            continue
        for k, (a, b) in enumerate(ls):
            if (f, k) in ja:
                continue
            ln = nova_linha(e, a, b, plano.nome, construcao=True)
            ln["ref_perfil"] = {"barra": int(f), "k": k, "n": len(ls)}
            if esboco:
                ln["esboco"] = esboco
            novas.append(f"L{ln['id']}")
    return novas


def atualizar(m) -> int:
    """Refaz a posição das arestas (perfil trocado, barra movida). Devolve quantas mudaram. Barra que sumiu: a linha
    fica onde estava, sem referência."""
    from .esboco import esboco_do_modelo, planos_do_modelo
    e = esboco_do_modelo(m)
    planos = {p.nome: p for p in planos_do_modelo(m)}
    mudou = 0
    for ln in e["linhas"]:
        ref = ln.get("ref_perfil")
        if not ref:
            continue
        p = planos.get(ln.get("plano"))
        if ref["barra"] not in m.barras or p is None:
            ln.pop("ref_perfil")
            continue
        try:
            ls = arestas(m, ref["barra"], p)
        except (KeyError, ValueError, ZeroDivisionError, FloatingPointError):
            continue
        n, k = int(ref.get("n", len(ls))), int(ref["k"])
        k2 = k if n == len(ls) else int(round(k * (len(ls) - 1) / max(1, n - 1)))
        a, b = ls[min(max(k2, 0), len(ls) - 1)]
        if not (np.allclose(a, ln["a"], atol=1e-6) and np.allclose(b, ln["b"], atol=1e-6)):
            ln["a"], ln["b"] = a, b
            mudou += 1
        ref.update(k=k2, n=len(ls))
    return mudou


def atualizar_e_resolver(m) -> int:
    """atualizar + o solver do esboço (o que está cotado/preso nas arestas acompanha)."""
    n = atualizar(m)
    if n:
        from .relacoes.operacoes import resolver
        resolver(m)
    return n


def texto(ref: dict) -> str:
    return f"{ref['barra']}:{ref['k']}:{ref.get('n', 0)}"


def ler(txt) -> dict | None:
    s = str(txt or "-")
    if s in ("-", "", "nan"):
        return None
    f, k, n = (int(float(x)) for x in s.split(":"))
    return {"barra": f, "k": k, "n": n}
