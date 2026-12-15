"""Ferramentas de esboço por cliques, como no SOLIDWORKS — sem Qt (testável à parte).

Cada ferramenta pede um número fixo de cliques (CLIQUES); a prévia "elástica" usa os cliques já dados + o cursor; o
último clique cria a geometria (nucleo.esboco_geo) com as relações que o SOLIDWORKS cria sozinho.
Também: relações automáticas ao desenhar uma linha (H/V travada → Horizontal/Vertical; encaixe no meio de uma linha
→ Ponto médio; encaixe sobre uma linha ou arco → Coincidente), e a direção tangente para o Arco tangente.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from . import esboco_geo as G
from .esboco import Plano, esboco_vazio

# ferramenta: (nome, nº de cliques, ajuda)
FERRAMENTAS = {
    "linha_centro": ("Linha de centro", 0, "Linha de centro: como a Linha (cliques encadeados); é de construção "
                     "(traço-ponto), não vira membro e serve de eixo para Espelhar."),
    "linha_meio": ("Linha pelo ponto médio", 2, "Linha pelo ponto médio: 1º clique no meio, 2º numa ponta; a linha "
                   "sai simétrica (relação Ponto médio)."),
    "ret_centro": ("Retângulo pelo centro", 2, "Retângulo pelo centro: 1º clique no centro, 2º num canto (diagonais "
                   "de construção e ponto central, como no SOLIDWORKS)."),
    "ret_3p": ("Retângulo por 3 pontos", 3, "Retângulo por 3 pontos: 1º e 2º cliques dão um lado (pode ser inclinado); "
               "o 3º dá a largura."),
    "ponto": ("Ponto", 1, "Ponto: clique onde fica o ponto de esboço (serve para cotas e relações; não vira nó). "
              "Clicado sobre uma linha, divide a linha ali (Dividir entidades do SOLIDWORKS)."),
    "circulo": ("Círculo", 2, "Círculo: 1º clique no centro, 2º na borda (raio)."),
    "arco_centro": ("Arco pelo centro", 3, "Arco pelo centro: centro, início (dá o raio) e fim (dá o ângulo; sentido "
                    "anti-horário)."),
    "arco_3p": ("Arco por 3 pontos", 3, "Arco por 3 pontos: início, fim e um ponto do arco (dá a curvatura)."),
    "arco_tangente": ("Arco tangente", 2, "Arco tangente: 1º clique na ponta de uma linha ou arco (o arco sai "
                      "tangente a ela), 2º no fim."),
}
CLIQUES = {k: v[1] for k, v in FERRAMENTAS.items()}


def _vazio():
    return SimpleNamespace(esboco=esboco_vazio(), juntas={}, barras={})


def _criar(m, plano: Plano, ferr: str, pts, construcao=False, tangente=None) -> list:
    P = [np.asarray(p, float) for p in pts]
    if ferr == "linha_meio":
        return G.linha_ponto_medio(m, plano, P[0], P[1], construcao)
    if ferr == "ret_centro":
        return G.retangulo_centro(m, plano, P[0], P[1], construcao)
    if ferr == "ret_3p":
        return G.retangulo_3pontos(m, plano, P[0], P[1], P[2], construcao)
    if ferr == "ponto":
        from .esboco import ligar_ponto
        o = G.ponto(m, plano, P[0])
        ligar_ponto(m, plano.para_3d(P[0]))           # sobre uma linha: divide a linha no ponto
        return [o]
    if ferr == "circulo":
        return [G.circulo(m, plano, P[0], P[1], construcao)]
    if ferr == "arco_centro":
        return [G.arco_centro(m, plano, P[0], P[1], P[2], construcao)]
    if ferr == "arco_3p":
        return [G.arco_3pontos(m, plano, P[0], P[1], P[2], construcao)]
    if ferr == "arco_tangente":
        if tangente is None:
            raise ValueError("comece o arco tangente na ponta de uma linha ou de um arco")
        return [G.arco_tangente(m, plano, P[0], tangente[0], P[1], tangente[1], construcao)]
    raise ValueError(f"ferramenta desconhecida: {ferr}")


def _ref(o) -> str:
    if "p" in o and "a" not in o:
        return f"P{o['id']}"
    return (f"A{o['id']}" if "c" in o else f"L{o['id']}")


def criar(m, plano: Plano, ferr: str, pts, construcao=False, tangente=None) -> list[str]:
    """Cria a geometria da ferramenta com os cliques dados (uv). Devolve as refs novas. ValueError se degenerar."""
    if len(pts) < CLIQUES[ferr]:
        raise ValueError(f"{FERRAMENTAS[ferr][0]}: faltam cliques")
    return [_ref(o) for o in _criar(m, plano, ferr, pts, construcao, tangente) if o is not None]


def previa(plano: Plano, ferr: str, pts, cursor, tangente=None) -> list[np.ndarray]:
    """Polilinhas 3D da prévia (cliques dados + cursor como próximo clique). Faltando cliques além do cursor, mostra o
    que já dá (ex.: arco pelo centro após o centro = o raio)."""
    P = [np.asarray(p, float) for p in pts] + [np.asarray(cursor, float)]
    n = CLIQUES[ferr]
    if len(P) < n:                                    # ainda não dá a forma: linha guia do último clique ao cursor
        return [np.array([plano.para_3d(P[-2]), plano.para_3d(P[-1])])] if len(P) >= 2 else []
    m = _vazio()
    try:
        _criar(m, plano, ferr, P[:n], False, tangente)
    except (ValueError, ZeroDivisionError, FloatingPointError):
        return [np.array([plano.para_3d(P[-2]), plano.para_3d(P[-1])])] if len(P) >= 2 else []
    e = m.esboco
    out = [np.array([ln["a"], ln["b"]]) for ln in e["linhas"]]
    out += [G.pontos_arco(o, 3.0) for o in e["arcos"]]
    return out


def rotulo(plano: Plano, ferr: str, pts, cursor) -> str:
    """Texto ao lado do cursor (raio, lados…)."""
    P = [np.asarray(p, float) for p in pts]
    c = np.asarray(cursor, float)
    if not P:
        return f"({c[0]:.0f}, {c[1]:.0f})"
    if ferr in ("circulo", "arco_centro"):
        return f"R = {np.linalg.norm((P[1] if len(P) > 1 else c) - P[0]):.0f}"
    if ferr == "ret_centro":
        d = np.abs(c - P[0]) * 2
        return f"{d[0]:.0f} × {d[1]:.0f}"
    if ferr == "linha_meio":
        return f"L = {2 * np.linalg.norm(c - P[0]):.0f}"
    if ferr == "ret_3p" and len(P) == 2:
        try:
            k = G.cantos_retangulo_3p(P[0], P[1], c)
            return f"{np.linalg.norm(k[1] - k[0]):.0f} × {np.linalg.norm(k[2] - k[1]):.0f}"
        except ValueError:
            return ""
    if ferr in ("arco_3p", "ret_3p", "arco_tangente"):
        return f"L = {np.linalg.norm(c - P[-1]):.0f}"
    return ""


def tangente_em(m, plano: Plano, uv, tol: float = 1.0):
    """Direção (uv) e ref da entidade cuja ponta está em uv — para o Arco tangente. None se não houver."""
    from .esboco import esboco_do_modelo
    e = esboco_do_modelo(m)
    q = np.asarray(uv, float)
    for ln in e["linhas"]:
        a2, b2 = plano.para_2d(ln["a"]), plano.para_2d(ln["b"])
        if abs(plano.distancia(ln["a"])) > 1 or abs(plano.distancia(ln["b"])) > 1:
            continue
        if np.linalg.norm(b2 - q) <= tol:
            return (b2 - a2) / np.linalg.norm(b2 - a2), f"L{ln['id']}"
        if np.linalg.norm(a2 - q) <= tol:
            return (a2 - b2) / np.linalg.norm(a2 - b2), f"L{ln['id']}"
    for o in e["arcos"]:
        if o.get("circulo") or abs(plano.distancia(o["c"])) > 1:
            continue
        c2 = plano.para_2d(o["c"])
        sinal = 1.0 if np.asarray(o["n"]) @ plano.normal > 0 else -1.0
        for k, saindo in (("b", 1.0), ("a", -1.0)):           # sai pelo fim no sentido do arco, pelo início ao contrário
            p2 = plano.para_2d(o[k])
            if np.linalg.norm(p2 - q) <= tol:
                r = p2 - c2
                t = np.array([-r[1], r[0]]) * sinal * saindo
                return t / np.linalg.norm(t), f"A{o['id']}"
    return None


def hv_alinhada(ini, uv, tol: float = 0.5) -> str:
    """'H'/'V' quando o 2º ponto da linha caiu na mesma altura (ou no mesmo prumo) do 1º — mesmo que tenha grudado
    numa ponta, nó ou interseção (aí a trava H/V não age, mas a linha sai alinhada e ganha a relação, como no
    SOLIDWORKS). '' se inclinada ou curta demais."""
    d = np.asarray(uv, float) - np.asarray(ini, float)
    if np.hypot(*d) <= tol:
        return ""
    if abs(d[1]) <= tol:
        return "H"
    if abs(d[0]) <= tol:
        return "V"
    return ""


def relacoes_automaticas(enc: str, rel_hv: str, ponta: str, ref_linha_nova: str, ref_encaixe: str | None) -> list:
    """Relações que o SOLIDWORKS acrescenta sozinho ao desenhar uma linha: [(tipo, refs)].
    enc = encaixe do clique da ponta ('meio', 'sobre a linha', ...); rel_hv = 'H'/'V'/'' travado no traço;
    ponta = 'a'/'b' (qual ponta da linha nova caiu no encaixe); ref_encaixe = entidade onde caiu."""
    out = []
    if rel_hv == "H":
        out.append(("horizontal", [ref_linha_nova]))
    elif rel_hv == "V":
        out.append(("vertical", [ref_linha_nova]))
    if ref_encaixe and ref_encaixe.split(".")[0] != ref_linha_nova:
        alvo = ref_encaixe.split(".")[0]
        if enc == "meio" and alvo[0] == "L":
            out.append(("ponto_medio", [f"{ref_linha_nova}.{ponta}", alvo]))
        elif enc == "sobre a linha":
            out.append(("coincidente", [f"{ref_linha_nova}.{ponta}", alvo]))
    return out
