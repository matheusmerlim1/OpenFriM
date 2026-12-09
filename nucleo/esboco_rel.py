"""Relações e cotas do esboço (como no SOLIDWORKS) e o resolvedor que as mantém.

Entidades do esboço (m.esboco): linhas {id, a, b, plano, perfil, construcao, centro}, arcos {id, c, a, b, n, circulo,
plano, construcao, perfil} (círculo: a = b = ponto do contorno; arco de a até b no sentido anti-horário em torno de n)
e pontos {id, p, plano}. Referências: "L5" (linha), "L5.a"/"L5.b" (ponta), "A2" (arco), "A2.c"/"A2.a"/"A2.b",
"P3" (ponto do esboço), "O" (origem). Pontas no mesmo lugar (até 0,5 mm) são um ponto só (relação coincidente
implícita), como já era no esboço.

Relações {tipo, refs, base}: horizontal, vertical (no plano), ao_longo_x/y/z (esboço 3D), coincidente, ponto_medio,
colinear, paralela, perpendicular, igual, fixa, simetrica, tangente, concentrica, coradial.
Cotas (cotas de comando) {tipo, refs, valor, base, alvo}: comprimento, distancia, distancia_h, distancia_v,
distancia_ponto_linha, distancia_linhas, angulo, angulo_eixo, raio, diametro.

Resolvedor: Gauss-Newton de norma mínima (cada ponto anda o mínimo para satisfazer tudo). Ficam parados: pontas de
linhas que já são membro (barras), pontos sobre nós do modelo, a origem e os pontos com relação 'fixa'.
Estado (como as cores do SOLIDWORKS): 'sub' (subdefinido, azul), 'def' (totalmente definido, preto), 'conf'
(relação/cota que não dá para cumprir, vermelho); graus de liberdade restantes pelo posto do jacobiano.
"""
from __future__ import annotations

import math

import numpy as np

TOL = 0.5           # mm: pontos a menos disso são o mesmo ponto
LREF = 1000.0       # mm: escala dos resíduos de ângulo (fica comparável aos de comprimento)
TOL_RES = 1e-7      # resíduo aceito (mm)

RELACOES = {
    "horizontal": "Horizontal", "vertical": "Vertical", "ao_longo_x": "Ao longo de X", "ao_longo_y": "Ao longo de Y",
    "ao_longo_z": "Ao longo de Z", "coincidente": "Coincidente", "ponto_medio": "Ponto médio", "colinear": "Colinear",
    "paralela": "Paralela", "perpendicular": "Perpendicular", "igual": "Igual", "fixa": "Fixa",
    "simetrica": "Simétrica", "tangente": "Tangente", "concentrica": "Concêntrica", "coradial": "Coradial",
}
GLIFO = {"horizontal": "—", "vertical": "|", "ao_longo_x": "X", "ao_longo_y": "Y", "ao_longo_z": "Z",
         "coincidente": "◆", "ponto_medio": "M", "colinear": "≡", "paralela": "∥", "perpendicular": "⊥",
         "igual": "=", "fixa": "⚓", "simetrica": "⇋", "tangente": "T", "concentrica": "◎", "coradial": "◎="}
COTAS = {"comprimento": "Comprimento", "distancia": "Distância", "distancia_h": "Distância horizontal",
         "distancia_v": "Distância vertical", "distancia_ponto_linha": "Distância ponto–linha",
         "distancia_linhas": "Distância entre linhas", "angulo": "Ângulo", "angulo_eixo": "Ângulo com o eixo u",
         "raio": "Raio", "diametro": "Diâmetro"}


# ---------------------------------------------------------------- entidades e referências

def garantir(e: dict) -> dict:
    """Completa o esboço com as listas novas e dá id às entidades que não têm (arquivos antigos)."""
    for k in ("planos", "linhas", "arcos", "pontos", "relacoes", "cotas"):
        e.setdefault(k, [])
    usados = [o["id"] for k in ("linhas", "arcos", "pontos") for o in e[k] if "id" in o]
    e["prox_id"] = max([e.get("prox_id", 1)] + [i + 1 for i in usados])
    for k in ("linhas", "arcos", "pontos"):
        for o in e[k]:
            if "id" not in o:
                o["id"] = e["prox_id"]
                e["prox_id"] += 1
            o.setdefault("plano", "")
            if k != "pontos":
                o.setdefault("construcao", False)
                o.setdefault("perfil", "")
            if k == "linhas":
                o.setdefault("centro", False)
    return e


def novo_id(e: dict) -> int:
    garantir(e)
    i = e["prox_id"]
    e["prox_id"] += 1
    return i


def _indice(e) -> dict:
    return {("L", o["id"]): o for o in e["linhas"]} | {("A", o["id"]): o for o in e["arcos"]} | \
           {("P", o["id"]): o for o in e["pontos"]}


def separar(ref: str) -> tuple[str, int | None, str]:
    """'L5.a' → ('L', 5, 'a'); 'A2' → ('A', 2, ''); 'O' → ('O', None, '')."""
    if ref == "O":
        return "O", None, ""
    base, _, ext = ref.partition(".")
    return base[0], int(base[1:]), ext


def ref_linha(o) -> str:
    return f"L{o['id']}"


def eh_ponto(ref: str) -> bool:
    k, _, ext = separar(ref)
    return k in ("O", "P") or bool(ext)


def entidade(e, ref):
    k, i, _ = separar(ref)
    return None if k == "O" else _indice(e).get((k, i))


def existe(e, ref) -> bool:
    return ref == "O" or entidade(e, ref) is not None


def coord(e, ref) -> np.ndarray:
    k, i, ext = separar(ref)
    if k == "O":
        return np.zeros(3)
    o = _indice(e)[(k, i)]
    if k == "P":
        return np.asarray(o["p"], float)
    if ext == "m" and k == "L":
        return (np.asarray(o["a"], float) + np.asarray(o["b"], float)) / 2
    return np.asarray(o[ext or "a"], float)


def raio(arco) -> float:
    return float(np.linalg.norm(np.asarray(arco["a"], float) - np.asarray(arco["c"], float)))


# ---------------------------------------------------------------- base (plano) das relações 2D

def base_de(m, ref_ou_nome) -> tuple | None:
    """(origem, u, v) do plano da entidade (pelo nome do plano dela); None se for do esboço 3D/modelo/IGES."""
    from .esboco import planos_do_modelo
    e = m.esboco
    nome = ref_ou_nome
    if isinstance(ref_ou_nome, str) and ref_ou_nome and (ref_ou_nome == "O" or ref_ou_nome[0] in "LAP") and \
            ref_ou_nome[1:2].isdigit():
        o = entidade(e, ref_ou_nome)
        nome = o.get("plano", "") if o else ""
    for p in planos_do_modelo(m):
        if p.nome == nome:
            return (np.asarray(p.origem, float), np.asarray(p.u, float), np.asarray(p.v, float))
    return None


def _base(m, rel_ou_cota):
    b = rel_ou_cota.get("base")
    if b is not None:
        return tuple(np.asarray(x, float) for x in b)
    for r in rel_ou_cota["refs"]:
        bb = base_de(m, r.split(".")[0] if r != "O" else r)
        if bb is not None:
            return bb
    return None


# ---------------------------------------------------------------- grupos de pontos (variáveis)

class Sistema:
    """Pontos do esboço agrupados (coincidentes) → variáveis; relações/cotas → resíduos."""

    def __init__(self, m, fixar_extra: dict | None = None):
        self.m = m
        e = garantir(m.esboco)
        self.e = e
        slots = [("O", np.zeros(3))]
        for o in e["linhas"]:
            slots += [(f"L{o['id']}.a", np.asarray(o["a"], float)), (f"L{o['id']}.b", np.asarray(o["b"], float))]
        for o in e["arcos"]:
            slots += [(f"A{o['id']}.{x}", np.asarray(o[x], float)) for x in ("c", "a", "b")]
        for o in e["pontos"]:
            slots.append((f"P{o['id']}", np.asarray(o["p"], float)))
        P = np.array([s[1] for s in slots]) if slots else np.zeros((0, 3))
        # agrupar por proximidade (união-busca)
        pai = list(range(len(slots)))

        def acha(i):
            while pai[i] != i:
                pai[i] = pai[pai[i]]
                i = pai[i]
            return i
        if len(slots) > 1:
            from scipy.spatial import cKDTree
            for i, j in cKDTree(P).query_pairs(TOL):
                ri, rj = acha(i), acha(j)
                if ri != rj:
                    pai[max(ri, rj)] = min(ri, rj)
        raiz = [acha(i) for i in range(len(slots))]
        ordem = {r: k for k, r in enumerate(dict.fromkeys(raiz))}
        self.grupo = {slots[i][0]: ordem[raiz[i]] for i in range(len(slots))}
        self.X = np.zeros((len(ordem), 3))
        for i in range(len(slots)):
            if raiz[i] == i:
                self.X[ordem[i]] = P[i]
        self.slots = slots
        # fixos: origem, pontas de membro, pontos sobre nós do modelo, relação 'fixa'
        fixo = np.zeros(len(ordem), bool)
        fixo[self.grupo["O"]] = True
        for o in e["linhas"]:
            if o.get("perfil"):
                fixo[self.grupo[f"L{o['id']}.a"]] = fixo[self.grupo[f"L{o['id']}.b"]] = True
        for o in e["arcos"]:
            if o.get("perfil"):
                for x in ("c", "a", "b"):
                    fixo[self.grupo[f"A{o['id']}.{x}"]] = True
        nos = np.array(list(getattr(m, "juntas", {}).values()), float).reshape(-1, 3)
        if len(nos) and len(self.X):
            from scipy.spatial import cKDTree
            d, _ = cKDTree(nos).query(self.X)
            fixo |= d <= TOL
        for r in e["relacoes"]:
            if r["tipo"] == "fixa":
                for g in self.grupos_de(r["refs"][0]):
                    fixo[g] = True
        self.fixo = fixo
        self.alvo = {}
        for g, q in (fixar_extra or {}).items():
            self.fixo[g] = True
            self.alvo[g] = np.asarray(q, float)
        self.restricoes = self._montar()

    # ---- referências → grupos
    def grupos_de(self, ref) -> list[int]:
        k, i, ext = separar(ref)
        if k == "O":
            return [self.grupo["O"]]
        if k == "P":
            return [self.grupo[f"P{i}"]]
        if ext in ("a", "b", "c"):
            return [self.grupo[f"{k}{i}.{ext}"]]
        if k == "L":
            return [self.grupo[f"L{i}.a"], self.grupo[f"L{i}.b"]]
        return [self.grupo[f"A{i}.c"], self.grupo[f"A{i}.a"], self.grupo[f"A{i}.b"]]

    def grupo_em(self, q, tol=TOL) -> int | None:
        if not len(self.X):
            return None
        d = np.linalg.norm(self.X - np.asarray(q, float), axis=1)
        k = int(np.argmin(d))
        return k if d[k] <= tol else None

    # ---- resíduos
    def _montar(self) -> list[dict]:
        m, e = self.m, self.e
        R = []

        def add(grupos, f, origem, n=None):
            R.append({"g": list(grupos), "f": f, "origem": origem})

        # implícitas: pontos no plano da entidade; arco com raio único e no plano de n
        planos = {}
        for kind, lista in (("L", e["linhas"]), ("A", e["arcos"]), ("P", e["pontos"])):
            for o in lista:
                b = base_de(m, o.get("plano", ""))
                if b is None:
                    continue
                nrm = np.cross(b[1], b[2])
                for g in self.grupos_de(f"{kind}{o['id']}"):
                    planos.setdefault(g, {})[tuple(np.round(nrm, 9)), round(float(b[0] @ nrm), 6)] = (b[0], nrm)
        for g, ps in planos.items():
            for (o, nrm) in ps.values():
                add([g], lambda P, o=o, n=nrm: np.array([(P[0] - o) @ n]), ("plano", g))
        for o in e["arcos"]:
            c, a, b = self.grupos_de(f"A{o['id']}")
            n = np.asarray(o["n"], float)
            add([c, a], lambda P, n=n: np.array([(P[1] - P[0]) @ n]), ("arco", o["id"]))
            if not o.get("circulo"):
                add([c, b], lambda P, n=n: np.array([(P[1] - P[0]) @ n]), ("arco", o["id"]))
                add([c, a, b], lambda P: np.array([np.linalg.norm(P[1] - P[0]) - np.linalg.norm(P[2] - P[0])]),
                    ("arco", o["id"]))
        for k, r in enumerate(e["relacoes"]):
            for gs, f in _residuos_relacao(self, r):
                add(gs, f, ("rel", k))
        for k, c in enumerate(e["cotas"]):
            for gs, f in _residuos_cota(self, c):
                add(gs, f, ("cota", k))
        return R

    def _res(self, X, R=None) -> np.ndarray:
        R = self.restricoes if R is None else R
        out = [r["f"](X[r["g"]]) for r in R]
        return np.concatenate(out) if out else np.zeros(0)

    def _jac(self, X, cols: dict, R=None) -> np.ndarray:
        """Jacobiano por diferenças finitas, só nos grupos livres de cada restrição (cada uma usa poucos pontos)."""
        R = self.restricoes if R is None else R
        linhas = []
        for r in R:
            P = X[r["g"]].copy()
            f0 = r["f"](P)
            J = np.zeros((len(f0), 3 * len(cols)))
            for g in dict.fromkeys(r["g"]):
                if g not in cols:
                    continue
                pos = [i for i, gg in enumerate(r["g"]) if gg == g]
                for d in range(3):
                    h = 1e-4 * max(1.0, abs(P[pos[0], d]) * 1e-3)
                    Q, Q2 = P.copy(), P.copy()
                    Q[pos, d] += h
                    Q2[pos, d] -= h
                    J[:, 3 * cols[g] + d] = (r["f"](Q) - r["f"](Q2)) / (2 * h)    # central: sem derivada falsa
            linhas.append(J)
        return np.vstack(linhas) if linhas else np.zeros((0, 3 * len(cols)))

    # ---- resolver
    def resolver(self, pesos: dict | None = None, max_it: int = 80) -> bool:
        X = self.X.copy()
        for g, q in self.alvo.items():
            X[g] = q
        envolvidos = sorted({g for r in self.restricoes for g in r["g"] if not self.fixo[g]})
        cols = {g: k for k, g in enumerate(envolvidos)}
        R = [r for r in self.restricoes if any(g in cols for g in r["g"]) or r["origem"][0] in ("rel", "cota")]
        s = np.ones(3 * len(cols))
        for g, w in (pesos or {}).items():
            if g in cols:
                s[3 * cols[g]:3 * cols[g] + 3] = 1.0 / math.sqrt(w)
        r = self._res(X, R)
        for _ in range(max_it):
            if not len(r) or np.abs(r).max() < TOL_RES:
                self.X = X
                return True
            if not cols:
                break
            J = self._jac(X, cols, R) * s
            dy = np.linalg.lstsq(J, -r, rcond=1e-9)[0]
            dx = (s * dy).reshape(-1, 3)
            passo = 1.0
            for _ in range(8):
                Xn = X.copy()
                Xn[envolvidos] += passo * dx
                rn = self._res(Xn, R)
                if np.linalg.norm(rn) < np.linalg.norm(r) * (1 - 1e-4 * passo) or np.abs(rn).max() < TOL_RES:
                    break
                passo /= 2
            else:
                break
            X, r = Xn, rn
        self.X = X
        return bool(not len(r) or np.abs(r).max() < TOL_RES)

    def residuos_por_origem(self) -> dict:
        out = {}
        for r in self.restricoes:
            v = float(np.abs(r["f"](self.X[r["g"]])).max()) if len(r["g"]) else 0.0
            out[r["origem"]] = max(out.get(r["origem"], 0.0), v)
        return out

    def aplicar(self) -> list[tuple[np.ndarray, np.ndarray]]:
        """Grava as posições resolvidas nas entidades; devolve [(antes, depois)] dos grupos que andaram."""
        e = self.e
        andou = []
        antes = {}
        for ref, q in self.slots:
            antes.setdefault(self.grupo[ref], q)
        for g, q0 in antes.items():
            if np.linalg.norm(self.X[g] - q0) > 1e-6:
                andou.append((q0.copy(), self.X[g].copy()))
        idx = _indice(e)
        for ref, q0 in self.slots:
            if ref == "O":
                continue
            k, i, ext = separar(ref)
            o = idx[(k, i)]
            novo = self.X[self.grupo[ref]].copy()
            if np.linalg.norm(novo - antes[self.grupo[ref]]) <= 1e-6:
                continue                                    # não andou: sem ruído numérico
            if k == "P":
                o["p"] = novo
            else:
                o[ext] = novo
        return andou

    # ---- estado (cores do SOLIDWORKS)
    def estado(self) -> dict:
        livres = [g for g in range(len(self.X)) if not self.fixo[g]]
        cols = {g: k for k, g in enumerate(livres)}
        res = self.residuos_por_origem()
        conflitos = sorted({o for o, v in res.items() if v > 1e-4 and o[0] in ("rel", "cota")})
        gl, livre = 0, set()
        if cols:
            J = self._jac(self.X, cols)
            if len(J):
                # componentes desacoplados: só faz SVD de quem tem restrição
                ativos = np.where(np.abs(J).sum(axis=0) > 0)[0]
                sem = sorted(set(range(3 * len(cols))) - set(ativos.tolist()))
                gl += len(sem)
                for c in sem:
                    livre.add(livres[c // 3])
                if len(ativos):
                    Ja = J[:, ativos]
                    sv = np.linalg.svd(Ja, compute_uv=True, full_matrices=True)
                    smax = sv[1][0] if len(sv[1]) else 1.0
                    posto = int((sv[1] > 1e-8 * max(smax, 1.0)).sum())
                    gl += len(ativos) - posto
                    N = sv[2][posto:].T
                    if N.size:
                        mov = np.abs(N).max(axis=1) > 1e-6
                        for k in np.where(mov)[0]:
                            livre.add(livres[ativos[k] // 3])
            else:
                gl = 3 * len(cols)
                livre = set(livres)
        return {"gl": gl, "livres": livre, "conflitos": conflitos}


# ---------------------------------------------------------------- resíduos de cada relação / cota

def _u(d):
    n = np.linalg.norm(d)
    return d / n if n > 1e-12 else d


def _cross2(a, b, u, v):
    return (a @ u) * (b @ v) - (a @ v) * (b @ u)


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def _residuos_relacao(S: Sistema, r) -> list:
    t, refs = r["tipo"], r["refs"]
    b = _base(S.m, r)
    u, v = (b[1], b[2]) if b is not None else (None, None)
    G = S.grupos_de
    out = []
    if t in ("horizontal", "vertical"):
        if b is None:
            return []
        eixo = v if t == "horizontal" else u
        g = G(refs[0]) if len(refs) == 1 else G(refs[0]) + G(refs[1])
        out.append((g[:2], lambda P, w=eixo: np.array([(P[1] - P[0]) @ w])))
    elif t.startswith("ao_longo_"):
        k = "xyz".index(t[-1])
        outros = [i for i in range(3) if i != k]
        g = G(refs[0]) if len(refs) == 1 else G(refs[0]) + G(refs[1])
        out.append((g[:2], lambda P, o=outros: (P[1] - P[0])[o]))
    elif t == "coincidente":
        p, q = refs
        if not eh_ponto(p):
            p, q = q, p
        if eh_ponto(q):
            out.append((G(p) + G(q), lambda P: P[1] - P[0]))
        elif q[0] == "L":
            if b is not None:
                out.append((G(p) + G(q), lambda P, u=u, v=v: np.array([_cross2(P[0] - P[1], _u(P[2] - P[1]), u, v)])))
            else:
                out.append((G(p) + G(q), lambda P: np.cross(P[0] - P[1], _u(P[2] - P[1]))))
        else:
            out.append((G(p) + G(q)[:2], lambda P: np.array([np.linalg.norm(P[0] - P[1]) - np.linalg.norm(P[2] - P[1])])))
    elif t == "ponto_medio":
        p, ln = (refs if eh_ponto(refs[0]) else refs[::-1])
        out.append((G(p) + G(ln), lambda P: P[0] - (P[1] + P[2]) / 2))
    elif t == "colinear":
        for k in (0, 1):
            if b is not None:
                out.append((G(refs[0]) + [G(refs[1])[k]],
                            lambda P, u=u, v=v: np.array([_cross2(P[2] - P[0], _u(P[1] - P[0]), u, v)])))
            else:
                out.append((G(refs[0]) + [G(refs[1])[k]], lambda P: np.cross(P[2] - P[0], _u(P[1] - P[0]))))
    elif t in ("paralela", "perpendicular"):
        g = G(refs[0])[:2] + G(refs[1])[:2]
        if t == "perpendicular":
            out.append((g, lambda P: np.array([_u(P[1] - P[0]) @ _u(P[3] - P[2]) * LREF])))
        elif b is not None:
            out.append((g, lambda P, u=u, v=v: np.array([_cross2(_u(P[1] - P[0]), _u(P[3] - P[2]), u, v) * LREF])))
        else:
            out.append((g, lambda P: np.cross(_u(P[1] - P[0]), _u(P[3] - P[2])) * LREF))
    elif t == "igual":
        g = G(refs[0])[:2] + G(refs[1])[:2]
        out.append((g, lambda P: np.array([np.linalg.norm(P[1] - P[0]) - np.linalg.norm(P[3] - P[2])])))
    elif t == "simetrica":
        p, q, ln = refs
        if b is not None:
            out.append((G(p) + G(q) + G(ln), lambda P, u=u, v=v: np.array([
                _cross2((P[0] + P[1]) / 2 - P[2], _u(P[3] - P[2]), u, v), (P[1] - P[0]) @ _u(P[3] - P[2])])))
        else:
            out.append((G(p) + G(q) + G(ln), lambda P: np.r_[np.cross((P[0] + P[1]) / 2 - P[2], _u(P[3] - P[2])),
                                                               (P[1] - P[0]) @ _u(P[3] - P[2])]))
    elif t == "tangente":
        x, y = refs
        if x[0] == "A" and y[0] == "L":
            x, y = y, x
        if x[0] == "L":                                     # linha–arco: distância do centro à linha = raio
            if b is not None:
                out.append((G(x) + G(y)[:2], lambda P, u=u, v=v: np.array([
                    abs(_cross2(P[2] - P[0], _u(P[1] - P[0]), u, v)) - np.linalg.norm(P[3] - P[2])])))
            else:
                out.append((G(x) + G(y)[:2], lambda P: np.array([
                    np.linalg.norm(np.cross(P[2] - P[0], _u(P[1] - P[0]))) - np.linalg.norm(P[3] - P[2])])))
        else:                                                # arco–arco: externa ou interna, a mais próxima agora
            ext = r.get("modo", "externa") == "externa"
            out.append((G(x)[:2] + G(y)[:2], lambda P, ext=ext: np.array([
                np.linalg.norm(P[2] - P[0]) - (np.linalg.norm(P[1] - P[0]) + np.linalg.norm(P[3] - P[2]) if ext
                                               else abs(np.linalg.norm(P[1] - P[0]) - np.linalg.norm(P[3] - P[2])))])))
    elif t in ("concentrica", "coradial"):
        x, y = refs
        gx = G(x)[:1] if x[0] == "A" and "." not in x else G(x)
        gy = G(y)[:1] if y[0] == "A" and "." not in y else G(y)
        out.append((gx + gy, lambda P: P[1] - P[0]))
        if t == "coradial":
            out.append((G(x)[:2] + G(y)[:2], lambda P: np.array([np.linalg.norm(P[1] - P[0]) - np.linalg.norm(P[3] - P[2])])))
    return out


def _residuos_cota(S: Sistema, c) -> list:
    t, refs, val = c["tipo"], c["refs"], float(c["valor"])
    b = _base(S.m, c)
    G = S.grupos_de
    if t == "comprimento":
        return [(G(refs[0])[:2], lambda P: np.array([np.linalg.norm(P[1] - P[0]) - val]))]
    if t == "distancia":
        return [(G(refs[0])[:1] + G(refs[1])[:1], lambda P: np.array([np.linalg.norm(P[1] - P[0]) - val]))]
    if t in ("distancia_h", "distancia_v"):
        w = b[1] if t == "distancia_h" else b[2]
        # lado atual (sinal) fixo nesta resolução: abs() trava o Gauss–Newton quando a distância está em 0
        d0 = (coord(S.m.esboco, refs[1]) - coord(S.m.esboco, refs[0])) @ w
        sg = -1.0 if d0 < -1e-9 else 1.0
        return [(G(refs[0])[:1] + G(refs[1])[:1], lambda P, sg=sg: np.array([(P[1] - P[0]) @ w - sg * val]))]
    if t in ("distancia_ponto_linha", "distancia_linhas"):
        p, ln = (refs[0], refs[1]) if t == "distancia_ponto_linha" else (refs[1] + ".a", refs[0])
        if t == "distancia_ponto_linha" and not eh_ponto(p):
            p, ln = ln, p
        if b is not None:
            e = S.m.esboco
            a0 = coord(e, ln + ".a")
            d0 = _cross2(coord(e, p) - a0, _u(coord(e, ln + ".b") - a0), b[1], b[2])
            sg = -1.0 if d0 < -1e-9 else 1.0                 # lado atual fixo (abs trava em 0)
            return [(G(p)[:1] + G(ln)[:2], lambda P, sg=sg: np.array([
                _cross2(P[0] - P[1], _u(P[2] - P[1]), b[1], b[2]) - sg * val]))]
        return [(G(p)[:1] + G(ln)[:2], lambda P: np.array([np.linalg.norm(np.cross(P[0] - P[1], _u(P[2] - P[1]))) - val]))]
    if t == "angulo":
        alvo = math.radians(float(c["alvo"]))
        u, v = b[1], b[2]
        return [(G(refs[0])[:2] + G(refs[1])[:2], lambda P: np.array([_wrap(
            math.atan2(_cross2(P[1] - P[0], P[3] - P[2], u, v), (P[1] - P[0]) @ (P[3] - P[2])) - alvo) * LREF]))]
    if t == "angulo_eixo":
        alvo = math.radians(float(c["alvo"]))
        u, v = b[1], b[2]
        return [(G(refs[0])[:2], lambda P: np.array([_wrap(math.atan2((P[1] - P[0]) @ v, (P[1] - P[0]) @ u) - alvo) * LREF]))]
    if t in ("raio", "diametro"):
        k = 1.0 if t == "raio" else 2.0
        return [(G(refs[0])[:2], lambda P: np.array([k * np.linalg.norm(P[1] - P[0]) - val]))]
    raise ValueError(f"cota desconhecida: {t}")


# ---------------------------------------------------------------- API

def _todas_existem(e, refs) -> bool:
    return all(existe(e, r.split(".")[0] if r != "O" else r) for r in refs)


def limpar_referencias(e: dict) -> int:
    """Tira relações e cotas que apontam para entidades que não existem mais. Devolve quantas saíram."""
    garantir(e)
    n0 = len(e["relacoes"]) + len(e["cotas"])
    e["relacoes"] = [r for r in e["relacoes"] if _todas_existem(e, r["refs"])]
    e["cotas"] = [c for c in e["cotas"] if _todas_existem(e, c["refs"])]
    return n0 - len(e["relacoes"]) - len(e["cotas"])


def resolver(m, fixar: dict | None = None, pesos_pontos: dict | None = None) -> list:
    """Resolve o esboço inteiro e grava. fixar {ponto 3D antigo: novo} (arrasto); pesos_pontos {ponto: peso} (âncora).
    ValueError se não houver solução (o esboço não muda)."""
    S = Sistema(m)
    fx = {}
    for antigo, novo in (fixar or {}).items():
        g = S.grupo_em(antigo)
        if g is not None:
            fx[g] = novo
    if fx:
        S = Sistema(m, fx)
    pesos = {}
    for q, w in (pesos_pontos or {}).items():
        g = S.grupo_em(q)
        if g is not None:
            pesos[g] = w
    if not S.resolver(pesos):
        raise ValueError("as relações e cotas não podem ser cumpridas juntas (superdefinido/conflito)")
    return S.aplicar()


def _testar_e_gravar(m, lista: str, item: dict, ancoras=None) -> dict:
    """Acrescenta a relação/cota, resolve; recusa (e desfaz) se conflitar ou se não acrescentar nada (redundante)."""
    import copy
    e = garantir(m.esboco)
    if not _todas_existem(e, item["refs"]):
        raise ValueError("entidade inexistente na seleção")
    copia = copy.deepcopy(e)
    gl_antes = Sistema(m).estado()["gl"]
    e[lista].append(item)
    try:
        S = Sistema(m)
        fixos = {}
        for q in (ancoras or {}):                       # âncora = ponto que fica parado nesta operação
            g = S.grupo_em(q)
            if g is not None:
                fixos[g] = S.X[g].copy()
        if fixos:
            S = Sistema(m, fixos)
        if not S.resolver():
            raise ValueError("conflita com as relações/cotas que já existem (ficaria superdefinido)")
        andou = S.aplicar()
        if not andou and lista == "relacoes" and Sistema(m).estado()["gl"] >= gl_antes and item["tipo"] != "fixa":
            raise ValueError("redundante: o esboço já cumpre essa relação por outras relações/cotas")
    except Exception:
        m.esboco.clear()
        m.esboco.update(copia)
        raise
    _mover_nos(m, andou)
    return item


def _mover_nos(m, andou):
    """Nós do modelo que estavam num ponto que andou vão junto (barras acompanham)."""
    for q0, q1 in andou:
        for j, q in m.juntas.items():
            if np.linalg.norm(q - q0) <= TOL:
                m.juntas[j] = q1.copy()


def adicionar_relacao(m, tipo: str, refs: list[str], base=None, **extra) -> dict:
    if tipo not in RELACOES:
        raise ValueError(f"relação desconhecida: {tipo}")
    e = garantir(m.esboco)
    if tipo not in relacoes_possiveis(m, refs):
        raise ValueError(f"{RELACOES[tipo]} não se aplica a essa seleção ({', '.join(refs)})")
    if tipo in ("horizontal", "vertical", "paralela", "colinear", "simetrica", "tangente") and base is None:
        base = base_de(m, refs[0].split(".")[0]) or next((base_de(m, r.split(".")[0]) for r in refs[1:]
                                                          if base_de(m, r.split(".")[0]) is not None), None)
        if base is None and tipo in ("horizontal", "vertical"):
            raise ValueError("horizontal/vertical precisam de um plano — no esboço 3D use Ao longo de X/Y/Z")
    item = {"tipo": tipo, "refs": list(refs), "base": None if base is None else [np.asarray(x, float) for x in base]}
    item.update(extra)
    if tipo == "tangente" and all(r[0] == "A" for r in refs):
        a, b = entidade(e, refs[0]), entidade(e, refs[1])
        dc = np.linalg.norm(np.asarray(a["c"]) - np.asarray(b["c"]))
        item["modo"] = "externa" if abs(dc - raio(a) - raio(b)) <= abs(dc - abs(raio(a) - raio(b))) else "interna"
    for r in e["relacoes"]:
        if r["tipo"] == tipo and sorted(r["refs"]) == sorted(refs):
            raise ValueError("essa relação já existe")
    return _testar_e_gravar(m, "relacoes", item)


def remover_relacao(m, k: int) -> dict:
    return garantir(m.esboco)["relacoes"].pop(k)


def remover_cota(m, k: int) -> dict:
    return garantir(m.esboco)["cotas"].pop(k)


def adicionar_cota(m, tipo: str, refs: list[str], valor: float, base=None, ancoras: dict | None = None,
                   alvo: float | None = None, pos=None) -> dict:
    """Cota de comando: grava e resolve (o que estiver nas âncoras anda o mínimo). Troca a cota igual que já existir."""
    if tipo not in COTAS:
        raise ValueError(f"cota desconhecida: {tipo}")
    e = garantir(m.esboco)
    if tipo in ("angulo", "angulo_eixo", "distancia_h", "distancia_v") and base is None:
        base = next((base_de(m, r.split(".")[0]) for r in refs if r != "O" and base_de(m, r.split(".")[0]) is not None),
                    None)
        if base is None:
            raise ValueError("cota de ângulo/horizontal/vertical precisa de um plano")
    if tipo not in ("angulo", "angulo_eixo") and valor <= 0:
        raise ValueError("o valor da cota tem de ser positivo")
    item = {"tipo": tipo, "refs": list(refs), "valor": float(valor),
            "base": None if base is None else [np.asarray(x, float) for x in base]}
    if tipo in ("angulo", "angulo_eixo"):
        item["alvo"] = float(valor) if alvo is None else float(alvo)
    velha = next((c for c in e["cotas"] if c["tipo"] == tipo and c["refs"] == list(refs)), None)
    if pos is not None:                                    # onde a cota foi colocada na tela (3D); mudar o valor mantém
        item["pos"] = np.asarray(pos, float)
    elif velha is not None and velha.get("pos") is not None:
        item["pos"] = velha["pos"]
    e["cotas"] = [c for c in e["cotas"] if not (c["tipo"] == tipo and c["refs"] == list(refs))]
    return _testar_e_gravar(m, "cotas", item, ancoras)


def alvo_angulo(m, refs: list[str], graus: float, base) -> float:
    """Ângulo (com sinal, graus) mais perto do atual entre ±θ e ±(180 − θ) — as linhas não têm sentido."""
    e = m.esboco
    u, v = np.asarray(base[1]), np.asarray(base[2])
    if len(refs) == 1:
        d = coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")
        atual = math.degrees(math.atan2(d @ v, d @ u))
        cands = [graus, graus - 180, graus + 180, -graus, 180 - graus, -180 - graus]
    else:
        d1 = coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")
        d2 = coord(e, refs[1] + ".b") - coord(e, refs[1] + ".a")
        atual = math.degrees(math.atan2(_cross2(d1, d2, u, v), d1 @ d2))
        cands = [graus, -graus, 180 - graus, graus - 180]
    return min(cands, key=lambda c: abs((c - atual + 180) % 360 - 180))


def valor_atual(m, tipo: str, refs: list[str], base=None) -> float:
    e = garantir(m.esboco)
    P = [coord(e, r) for r in refs] if all(eh_ponto(r) for r in refs) else None
    if tipo == "comprimento":
        return float(np.linalg.norm(coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")))
    if tipo == "distancia":
        return float(np.linalg.norm(P[1] - P[0]))
    if tipo in ("distancia_h", "distancia_v"):
        return float(abs((P[1] - P[0]) @ np.asarray(base[1 if tipo == "distancia_h" else 2])))
    if tipo in ("distancia_ponto_linha", "distancia_linhas"):
        p, ln = (refs[0], refs[1]) if tipo == "distancia_ponto_linha" else (refs[1] + ".a", refs[0])
        if not eh_ponto(p):
            p, ln = ln, p
        a, b = coord(e, ln + ".a"), coord(e, ln + ".b")
        return float(np.linalg.norm(np.cross(coord(e, p) - a, _u(b - a))))
    if tipo in ("raio", "diametro"):
        return raio(entidade(e, refs[0])) * (1 if tipo == "raio" else 2)
    if tipo == "angulo":
        u, v = np.asarray(base[1]), np.asarray(base[2])
        d1 = coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")
        d2 = coord(e, refs[1] + ".b") - coord(e, refs[1] + ".a")
        a = abs(math.degrees(math.atan2(_cross2(d1, d2, u, v), d1 @ d2)))
        return min(a, 180 - a) if a > 90 else a
    if tipo == "angulo_eixo":
        u, v = np.asarray(base[1]), np.asarray(base[2])
        d = coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")
        return math.degrees(math.atan2(d @ v, d @ u)) % 180.0
    raise ValueError(tipo)


def cotas_possiveis(m, refs: list[str]) -> list[str]:
    """Cotas inteligentes para a seleção (1 ou 2 entidades), na ordem em que o SOLIDWORKS as oferece."""
    e = garantir(m.esboco)
    tipos = [r[0] if not eh_ponto(r) else "p" for r in refs]
    if tipos == ["L"]:
        return ["comprimento", "angulo_eixo"]
    if tipos == ["A"]:
        return ["raio", "diametro"]
    if tipos == ["p", "p"]:
        return ["distancia", "distancia_h", "distancia_v"]
    if sorted(tipos) == ["L", "p"]:
        return ["distancia_ponto_linha"]
    if tipos == ["L", "L"]:
        d1 = coord(e, refs[0] + ".b") - coord(e, refs[0] + ".a")
        d2 = coord(e, refs[1] + ".b") - coord(e, refs[1] + ".a")
        par = np.linalg.norm(np.cross(_u(d1), _u(d2))) < 1e-6
        return ["distancia_linhas"] if par else ["angulo"]
    if sorted(tipos) == ["A", "p"] or tipos == ["A", "A"]:
        return ["distancia"]
    return []


def relacoes_possiveis(m, refs: list[str]) -> list[str]:
    """Relações que se aplicam à seleção (o SOLIDWORKS só mostra essas no PropertyManager Adicionar relações)."""
    e = garantir(m.esboco)
    if not refs or not _todas_existem(e, refs):
        return []
    tipos = ["p" if eh_ponto(r) else r[0] for r in refs]
    n = len(refs)
    out = []
    so_l = all(t == "L" for t in tipos)
    so_a = all(t == "A" for t in tipos)
    plano = all(base_de(m, r.split(".")[0]) is not None for r in refs if r != "O")
    if so_l and n == 1:
        out += (["horizontal", "vertical"] if plano else []) + ["ao_longo_x", "ao_longo_y", "ao_longo_z", "fixa"]
    if tipos == ["p", "p"]:
        out += (["horizontal", "vertical"] if plano else []) + ["coincidente", "ao_longo_x", "ao_longo_y",
                                                               "ao_longo_z"]
    if n == 1 and tipos[0] in ("p", "A") and refs[0] != "O":
        out.append("fixa")
    if sorted(tipos) == ["L", "p"]:
        out += ["coincidente", "ponto_medio"]
    if sorted(tipos) == ["A", "p"]:
        out += ["coincidente", "concentrica"]
    if so_l and n == 2:
        out += ["colinear", "paralela", "perpendicular", "igual"]
    if so_a and n == 2:
        out += ["igual", "tangente", "concentrica", "coradial"]
    if sorted(tipos) == ["A", "L"]:
        out.append("tangente")
    if n == 3 and sorted(tipos) == ["L", "p", "p"]:
        out.append("simetrica")
    return out


def descricao(rel: dict) -> str:
    return f"{RELACOES.get(rel['tipo'], rel['tipo'])}: {', '.join(rel['refs'])}"


def descricao_cota(c: dict) -> str:
    v = c["valor"]
    un = "°" if c["tipo"] in ("angulo", "angulo_eixo") else " mm"
    return f"{COTAS.get(c['tipo'], c['tipo'])} {', '.join(c['refs'])} = {v:g}{un}"


def estado(m) -> dict:
    """{'gl': graus de liberdade, 'texto', 'linhas'/'arcos'/'pontos': {índice: 'sub'|'def'|'conf'}, 'conflitos'}."""
    e = garantir(m.esboco)
    S = Sistema(m)
    st = S.estado()
    conf_refs = set()
    for o in st["conflitos"]:
        item = e["relacoes" if o[0] == "rel" else "cotas"][o[1]]
        conf_refs |= {r.split(".")[0] for r in item["refs"]}

    def cor(ref):
        if ref in conf_refs:
            return "conf"
        return "sub" if any(g in st["livres"] for g in S.grupos_de(ref)) else "def"
    out = {"gl": st["gl"], "conflitos": st["conflitos"],
           "linhas": {k: cor(f"L{o['id']}") for k, o in enumerate(e["linhas"])},
           "arcos": {k: cor(f"A{o['id']}") for k, o in enumerate(e["arcos"])},
           "pontos": {k: cor(f"P{o['id']}") for k, o in enumerate(e["pontos"])}}
    if st["conflitos"]:
        out["texto"] = f"Superdefinido — {len(st['conflitos'])} relação(ões)/cota(s) em conflito"
    elif st["gl"] == 0:
        out["texto"] = "Totalmente definido"
    else:
        out["texto"] = f"Subdefinido ({st['gl']} grau(s) de liberdade)"
    return out


def arrastar(m, antigo, novo) -> dict:
    """Arrasto de um ponto respeitando as relações e cotas (o resto do esboço se acomoda). Sem relação envolvida,
    é o mover simples. ValueError se o ponto está preso (fixo, membro) ou não dá para chegar lá."""
    from .esboco import mover_ponto
    e = garantir(m.esboco)
    if not e["relacoes"] and not e["cotas"]:
        return mover_ponto(m, antigo, novo)
    S = Sistema(m)
    g = S.grupo_em(antigo)
    if g is None:
        return {"pontas": 0, "no": None}
    if S.fixo[g] and not any(np.linalg.norm(q - np.asarray(antigo)) <= TOL for q in m.juntas.values()):
        raise ValueError("ponto fixo (relação Fixa, origem ou ponta de membro)")
    S2 = Sistema(m, {g: novo})
    if not S2.resolver():
        raise ValueError("as relações/cotas não deixam o ponto ir até aí")
    andou = S2.aplicar()
    no = next((j for j, q in m.juntas.items() if np.linalg.norm(q - np.asarray(antigo)) <= TOL), None)
    if no is not None:
        m.juntas[no] = np.asarray(novo, float).copy()
    _mover_nos(m, [(a, b) for a, b in andou if np.linalg.norm(a - np.asarray(antigo)) > TOL])
    return {"pontas": len(andou), "no": no}


def glifos(m) -> list[tuple[np.ndarray, str]]:
    """Posição e símbolo de cada relação (para desenhar ao lado da entidade, como os ícones do SOLIDWORKS)."""
    e = garantir(m.esboco)
    out = []
    for r in e["relacoes"]:
        P = []
        for ref in r["refs"]:
            if ref == "O":
                P.append(np.zeros(3))
            elif eh_ponto(ref):
                P.append(coord(e, ref))
            elif ref[0] == "L":
                P.append(coord(e, ref + ".m"))
            else:
                P.append(coord(e, ref + ".c"))
        out.append((np.mean(P, axis=0), GLIFO.get(r["tipo"], "?")))
    return out


def ao_dividir_linha(e: dict, id_velho: int, id_novo: int):
    """Linha dividida em duas: relações de direção valem para as duas; cotas de comprimento saem."""
    novas = []
    for r in e.get("relacoes", []):
        if f"L{id_velho}" in r["refs"] and r["tipo"] in ("horizontal", "vertical", "ao_longo_x", "ao_longo_y",
                                                          "ao_longo_z", "paralela", "perpendicular", "colinear", "fixa"):
            novas.append({**r, "refs": [f"L{id_novo}" if x == f"L{id_velho}" else x for x in r["refs"]]})
    e.setdefault("relacoes", []).extend(novas)
    e["relacoes"] = [r for r in e["relacoes"] if not (r["tipo"] in ("igual", "ponto_medio", "simetrica")
                                                      and f"L{id_velho}" in r["refs"])]
    e["cotas"] = [c for c in e.get("cotas", []) if f"L{id_velho}" not in c["refs"]]
