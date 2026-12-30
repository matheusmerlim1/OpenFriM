"""Controle de malha das cascas (casca-4, 29/dez — como o "Controle de malha" do SOLIDWORKS Simulation): em nós,
barras ou nos furos das áreas escolhidas, o elemento fica com o tamanho dado e volta ao tamanho geral aos poucos, pela razão de transição.

Campo de tamanhos: h(x) = min(h_geral, min_c [t_c + (r_c − 1)·d_c(x)]), d_c = distância de x aos nós/eixos do
controle c (crescimento linear: cada elemento até r vezes o vizinho, a progressão geométrica com passo h).
Onde vale:
- áreas de casca (nucleo.sap.chapas_sap.malhas_areas): a área que o controle alcança — d < (h_geral − t)/(r − 1)
  — é malhada pelo Delaunay com o campo (nucleo.malha_poligono, pontos internos numa quadtree e bordas partidas
  pela integral de 1/h — a mesma partição dos dois lados da aresta comum, a malha fica conforme);
- paredes das barras convertidas (nucleo.casca_conversao): as estações ao longo do eixo seguem o campo.
Fica no modelo (.$2k, VERIFICACAO "CascaControles", JSON) e só vale no modelo de análise Cascas. O elemento do
controle não fica menor que 3 × a tolerância de união (Configurar cascas): nós mais perto que ela viram um só e o
elemento degeneraria — para elementos de ~1 mm, baixe a tolerância."""
from __future__ import annotations

import json
import math

import numpy as np

K_CTRL = "CascaControles"
TIPOS = ("nos", "barras", "furos")          # furos = as bordas dos furos das áreas escolhidas
RAZAO_MIN = 1.05
MIN_TOL = 3.0                # elemento do controle ≥ 3 × a tolerância de união (senão os nós da malha se fundem)


def listar(m) -> list[dict]:
    from .casca_config import _v
    x = _v(m).get(K_CTRL) or []
    if isinstance(x, str):
        try:
            x = json.loads(x)
        except ValueError:
            x = []
    out = []
    for c in x if isinstance(x, list) else []:
        try:
            tipo, ids = str(c["tipo"]), [int(i) for i in c["ids"]]
            tam, razao = float(c["tam"]), float(c.get("razao", 1.5))
        except (KeyError, TypeError, ValueError):
            continue
        if tipo in TIPOS and ids and tam > 0:
            out.append({"tipo": tipo, "ids": ids, "tam": tam, "razao": max(razao, RAZAO_MIN)})
    return out


def _gravar(m, cs: list) -> None:
    from .casca_config import _v
    if cs:
        _v(m)[K_CTRL] = json.dumps(cs, ensure_ascii=False)
    else:
        _v(m).pop(K_CTRL, None)


def adicionar(m, tipo: str, ids, tam: float, razao: float = 1.5) -> int:
    """Controle novo; devolve o índice. Valida tipo, ids existentes, tamanho > 0 e razão ≥ 1,05."""
    if tipo not in TIPOS:
        raise ValueError(f"controle de malha {tipo!r}: use {', '.join(TIPOS)}")
    ids = sorted({int(i) for i in ids})
    ok = {"nos": m.juntas, "barras": m.barras, "furos": m.areas}[tipo]
    if not ids or any(i not in ok for i in ids):
        raise ValueError("controle de malha: escolha nós ou barras do modelo")
    if not float(tam) > 0:
        raise ValueError("o tamanho do elemento tem de ser maior que zero")
    if not float(razao) >= RAZAO_MIN:
        raise ValueError(f"a razão de transição tem de ser pelo menos {RAZAO_MIN:g}")
    cs = listar(m)
    cs.append({"tipo": tipo, "ids": ids, "tam": float(tam), "razao": float(razao)})
    _gravar(m, cs)
    return len(cs) - 1


def editar(m, k: int, tam: float | None = None, razao: float | None = None) -> None:
    cs = listar(m)
    if tam is not None:
        if not float(tam) > 0:
            raise ValueError("o tamanho do elemento tem de ser maior que zero")
        cs[k]["tam"] = float(tam)
    if razao is not None:
        if not float(razao) >= RAZAO_MIN:
            raise ValueError(f"a razão de transição tem de ser pelo menos {RAZAO_MIN:g}")
        cs[k]["razao"] = float(razao)
    _gravar(m, cs)


def remover(m, k: int) -> None:
    cs = listar(m)
    del cs[k]
    _gravar(m, cs)


class Campo:
    """Campo de tamanhos h(X) dos controles (coordenadas do modelo, (n, 3))."""

    def __init__(self, m, h_geral: float):
        from .casca_config import em_cascas, tolerancia
        self.h = float(h_geral)
        self.minimo = MIN_TOL * tolerancia(m)                 # nós mais perto que a tolerância de união se fundem
        self.itens = []                                       # (pontos (k, 3), segmentos (s, 2, 3), t, r)
        for c in listar(m) if em_cascas(m) else []:
            c["tam"] = max(c["tam"], self.minimo)
            if c["tam"] >= self.h:
                continue
            if c["tipo"] == "nos":
                P = np.array([m.juntas[i] for i in c["ids"] if i in m.juntas], float).reshape(-1, 3)
                S = np.zeros((0, 2, 3))
            elif c["tipo"] == "barras":
                P = np.zeros((0, 3))
                S = np.array([[m.juntas[m.barras[f]["i"]], m.juntas[m.barras[f]["j"]]] for f in c["ids"]
                              if f in m.barras], float).reshape(-1, 2, 3)
            else:
                P = np.zeros((0, 3))
                S = np.array([[F[i], F[(i + 1) % len(F)]] for k in c["ids"] if k in m.areas
                              for F in (np.asarray(x, float) for x in m.areas[k].get("furos") or [])
                              for i in range(len(F))], float).reshape(-1, 2, 3)
            if len(P) or len(S):
                self.itens.append((P, S, c["tam"], c["razao"]))

    def __bool__(self):
        return bool(self.itens)

    @staticmethod
    def _dist(X, P, S):
        d = np.full(len(X), np.inf)
        if len(P):
            d = np.minimum(d, np.linalg.norm(X[:, None, :] - P[None], axis=2).min(axis=1))
        for a, b in S:
            v = b - a
            t = np.clip((X - a) @ v / max(float(v @ v), 1e-12), 0.0, 1.0)
            d = np.minimum(d, np.linalg.norm(X - (a + t[:, None] * v), axis=1))
        return d

    def __call__(self, X) -> np.ndarray:
        X = np.atleast_2d(np.asarray(X, float))
        h = np.full(len(X), self.h)
        for P, S, t, r in self.itens:
            h = np.minimum(h, t + (r - 1.0) * self._dist(X, P, S))
        return h

    def alcanca(self, X) -> bool:
        """Algum controle chega (h < geral) perto dos pontos X (cantos da área / eixo da barra)? Pela caixa
        envolvente aumentada do alcance: conservador (as duas áreas de uma aresta comum entram juntas)."""
        X = np.atleast_2d(np.asarray(X, float))
        lo, hi = X.min(axis=0), X.max(axis=0)
        for P, S, t, r in self.itens:
            alc = (self.h - t) / (r - 1.0)
            Q = np.vstack([P, S.reshape(-1, 3)])
            if (np.all(Q >= lo - alc, axis=1) & np.all(Q <= hi + alc, axis=1)).any():
                return True
            for a, b in S:                                # eixo que atravessa a caixa sem ponta dentro
                if self._dist(np.array([(lo + hi) / 2]), np.zeros((0, 3)), np.array([[a, b]]))[0] <= \
                        alc + 0.5 * float(np.linalg.norm(hi - lo)):
                    return True
        return False


def posicoes(L: float, h_de, n_min: int = 1, par: bool = False) -> np.ndarray:
    """Posições 0..L de um segmento partido pelo campo: n = ⌈∫ 1/h⌉ trechos com ∫ 1/h igual em cada um (inversa da
    integral, por amostras) — a mesma partição nos dois sentidos. h_de(s) = tamanho nas abscissas s."""
    s = np.linspace(0.0, L, 257)
    g = 1.0 / np.maximum(np.asarray(h_de(s), float), 1e-9)
    acum = np.r_[0.0, np.cumsum(0.5 * (g[1:] + g[:-1]) * np.diff(s))]
    n = max(n_min, math.ceil(acum[-1] - 1e-9))
    if par:
        n += n % 2
    return np.interp(np.linspace(0.0, acum[-1], n + 1), acum, s)


def pontos_quadtree(lo, hi, h: float, hf, prof: int = 10) -> np.ndarray:
    """Pontos internos (n, 2) da malha com campo: grade de lado h (a de sempre) e cada célula partida em 4 enquanto
    o lado passa do tamanho pedido no centro (hf((n, 2)) → (n,)). Onde hf = h, os mesmos pontos da grade."""
    xs = np.arange(lo[0] + h / 2, hi[0], h)
    ys = np.arange(lo[1] + h / 2, hi[1], h)
    if not len(xs) or not len(ys):
        return np.zeros((0, 2))
    C = np.array(np.meshgrid(xs, ys)).reshape(2, -1).T
    lado = np.full(len(C), float(h))
    folhas = []
    for _ in range(prof):
        partir = lado > 1.05 * np.asarray(hf(C), float)
        folhas.append(C[~partir])
        if not partir.any():
            break
        C, lado = C[partir], lado[partir] / 2
        d = lado[:, None] / 2
        C = np.vstack([C + d * np.array(s) for s in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        lado = np.tile(lado, 4)
    else:
        folhas.append(C)
    return np.vstack(folhas)


def estacoes_barra(m, tam: float, A, B, L: float):
    """Estações da barra convertida pelo campo (nº par de trechos) quando algum controle a alcança; senão None."""
    if not listar(m):
        return None
    campo = Campo(m, tam)
    if not campo or not campo.alcanca(np.array([A, B])):
        return None
    return posicoes(L, lambda s_: campo(A + np.outer(s_ / L, B - A)), n_min=2, par=True)


def regioes(m, h_geral: float) -> list[dict]:
    """Para o Ver malha: cada controle com os pontos, os segmentos, o tamanho e o alcance (onde a malha afina)."""
    c = Campo(m, h_geral)
    return [{"pontos": P, "segmentos": S, "tam": t, "razao": r, "alcance": (c.h - t) / (r - 1.0)}
            for P, S, t, r in c.itens]
