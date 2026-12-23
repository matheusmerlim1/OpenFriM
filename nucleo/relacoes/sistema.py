"""Sistema de equações das relações e cotas (solver do esboço)."""
from __future__ import annotations
import math
import numpy as np
from nucleo.relacoes.constantes import TOL, TOL_RES
from nucleo.relacoes.referencias import _indice, base_de, garantir, separar
from nucleo.relacoes.residuos import _residuos_cota, _residuos_relacao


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
            from nucleo.proximidade import pares_proximos      # caso pequeno sem SciPy (abertura rápida)
            for i, j in pares_proximos(P, TOL):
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
            if o.get("perfil") or o.get("ref_perfil") or o.get("ref_linha"):   # membro / aresta / convertida
                fixo[self.grupo[f"L{o['id']}.a"]] = fixo[self.grupo[f"L{o['id']}.b"]] = True
        for o in e["arcos"]:
            if o.get("perfil"):
                for x in ("c", "a", "b"):
                    fixo[self.grupo[f"A{o['id']}.{x}"]] = True
        nos = np.array(list(getattr(m, "juntas", {}).values()), float).reshape(-1, 3)
        if len(nos) and len(self.X):
            from nucleo.proximidade import perto_de
            fixo |= perto_de(nos, self.X, TOL)
        for r in e["relacoes"]:
            if r["tipo"] == "fixa" and r.get("linha") is None:   # linha fixa: resíduo (pontas deslizam)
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
        bases = {}                                      # plano → (base, normal): uma conta por plano (17/dez)
        for kind, lista in (("L", e["linhas"]), ("A", e["arcos"]), ("P", e["pontos"])):
            for o in lista:
                nome = o.get("plano", "")
                if nome not in bases:
                    bb = base_de(m, nome)
                    if bb is None:
                        bases[nome] = None
                    else:
                        nrm = np.cross(bb[1], bb[2])
                        bases[nome] = ((tuple(np.round(nrm, 9)), round(float(bb[0] @ nrm), 6)), (bb[0], nrm))
                if bases[nome] is None:
                    continue
                chave, val = bases[nome]
                for g in self.grupos_de(f"{kind}{o['id']}"):
                    planos.setdefault(g, {})[chave] = val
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
        from nucleo.esboco_modelo.regenerar import regenerar
        regenerar(self.m)                                   # planos por referência e linhas convertidas seguem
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
