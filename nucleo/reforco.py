"""Geometria do Reforço (Gusset dos Weldments do SOLIDWORKS) no canto entre duas barras que chegam ao mesmo nó.

Parâmetros do reforço (dict de nucleo.acessorios, tipo "reforco"), como o PropertyManager Gusset do SW:
- d1, d2: pernas ao longo da 1ª e da 2ª barra, medidas da face do outro perfil (podem ser diferentes);
- forma: "triangular" (d1, d2), "poligonal" (pontas cortadas retas: d3 na ponta da perna 1, d4 na da perna 2 — iguais
  ou diferentes) ou "curva" (pontas d3/d4 e a borda livre em arco côncavo de raio "raio");
- chanfro: canto interno cortado (d5, folga para o cordão de solda dos perfis; 0 = canto reto);
- posicao: "centro" (no meio da seção — a alma, quando a alma fica no plano das barras), "cima"/"baixo" (rente à
  face de cima/baixo da seção — as mesas, quando o plano das barras corta a alma) ou "ambos" (duas chapas, uma
  em cada borda); lado ("meio", "positivo", "negativo") desloca a espessura da chapa de centro;
- espessura.
"Cima" é o lado do plano das barras com Z maior (ou Y, ou X, quando o plano é vertical)."""
from __future__ import annotations

import numpy as np

FORMAS = {"triangular": "Triangular", "poligonal": "Poligonal (pontas retas)", "curva": "Curva (borda em raio)"}
POSICOES = {"centro": "Centro (alma)", "cima": "Mesa de cima", "baixo": "Mesa de baixo", "ambos": "Ambos os lados"}
LADOS = {"meio": "No meio", "positivo": "Para cima", "negativo": "Para baixo"}
PADRAO = {"forma": "triangular", "d3": 0.0, "d4": 0.0, "raio": 0.0, "chanfro": 0.0, "posicao": "centro",
          "lado": "meio"}


def parametros(a: dict) -> dict:
    """Os parâmetros do reforço com os padrões (reforço antigo, sem forma: triangular no centro)."""
    return {**PADRAO, **{k: a[k] for k in PADRAO if k in a}}


def no_comum(m, f1: int, f2: int) -> int:
    """Nó onde as duas barras se encontram (ponta comum)."""
    b1, b2 = m.barras[f1], m.barras[f2]
    comum = {b1["i"], b1["j"]} & {b2["i"], b2["j"]}
    if f1 == f2 or not comum:
        raise ValueError(f"as barras {f1} e {f2} não chegam ao mesmo nó")
    return min(comum)


def _dir(m, f, no):
    b = m.barras[f]
    A, B = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
    d = (B - A) if b["i"] == no else (A - B)
    return d / np.linalg.norm(d)


def par_no(m, no: int, preferidas: list[int] | None = None) -> list[int]:
    """Duas barras do nó que formam canto (não alinhadas), começando pelas preferidas (as clicadas)."""
    from .cantos import barras_no
    bs = [f for f, _ in barras_no(m, no)]
    bs = [f for f in (preferidas or []) if f in bs] + [f for f in bs if f not in (preferidas or [])]
    for i, f in enumerate(bs):
        for g in bs[i + 1:]:
            if np.linalg.norm(np.cross(_dir(m, f, no), _dir(m, g, no))) > 1e-6:
                return [f, g]
    raise ValueError(f"no nó {no} não há duas barras formando canto")


def _normal(u1, u2):
    n = np.cross(u1, u2)
    n /= np.linalg.norm(n)
    for k in (2, 1, 0):                              # "cima" = Z maior; plano vertical: Y; depois X
        if abs(n[k]) > 1e-6:
            return n if n[k] > 0 else -n
    return n


def area_anel(P) -> float:
    """Área de um anel 3D plano (metade da norma da soma dos produtos vetoriais em torno do centro) — também o peso
    das tampas dos acessórios (acessorios._area_anel)."""
    c = P - P.mean(axis=0)
    return float(np.linalg.norm(np.cross(c, np.roll(c, -1, axis=0)).sum(axis=0))) / 2


def anel_externo(m, f):
    """Contorno de fora do perfil na ponta i (3D, o de maior área) e o vetor do eixo (perfil_3d.solido) — o mesmo
    para o reforço e os acessórios (tampa, solda)."""
    from .perfil_3d import solido
    rs, vet = solido(m, f)
    return max(rs, key=area_anel), np.asarray(vet, float)


def _secao_2d(m, f, N, n, p):
    """Contorno de fora do perfil em coordenadas (s ao longo de n, t ao longo de p) a partir do nó."""
    r = np.asarray(anel_externo(m, f)[0], float) - N
    return np.c_[r @ n, r @ p]


def _corte_faixa(P, s0, s1):
    """Polígono 2D (s, t) recortado na faixa s0 ≤ s ≤ s1 (Sutherland–Hodgman com os dois limites)."""
    for lim, sinal in ((s0, 1.0), (s1, -1.0)):
        out = []
        for k in range(len(P)):
            a, b = P[k - 1], P[k]
            da, db = sinal * (a[0] - lim), sinal * (b[0] - lim)
            if db >= 0:
                if da < 0:
                    out.append(a + (b - a) * (da / (da - db)))
                out.append(b)
            elif da >= 0:
                out.append(a + (b - a) * (da / (da - db)))
        P = np.array(out) if out else np.zeros((0, 2))
        if not len(P):
            break
    return P


def _alcance(S2, s0, s1) -> float:
    """Quanto o perfil vai do nó para dentro do canto (t máximo) na faixa da chapa; fora da seção: o perfil todo."""
    P = _corte_faixa(S2, s0, s1)
    return float(P[:, 1].max()) if len(P) else float(S2[:, 1].max())


def faixas(a: dict, smin: float, smax: float) -> list[tuple[float, float]]:
    """Faixas (s0, s1) ao longo da normal ocupadas pelas chapas (uma; duas em "ambos")."""
    q, t = parametros(a), float(a["espessura"])
    if q["posicao"] == "cima":
        return [(smax - t, smax)]
    if q["posicao"] == "baixo":
        return [(smin, smin + t)]
    if q["posicao"] == "ambos":
        return [(smin, smin + t), (smax - t, smax)]
    c = (smin + smax) / 2
    return [{"meio": (c - t / 2, c + t / 2), "positivo": (c, c + t), "negativo": (c - t, c)}[q["lado"]]]


def _arco(A, B, C, R, n_seg=16):
    """Pontos internos do arco de raio R de A a B, côncavo (afundando na direção do canto C)."""
    L = float(np.linalg.norm(B - A))
    if R < L / 2 + 1e-6:
        raise ValueError(f"raio {R:g} mm pequeno: precisa de pelo menos {L / 2:.0f} mm para ligar as pontas")
    M = (A + B) / 2
    fora = M - C - ((M - C) @ (B - A)) / (L * L) * (B - A)
    fora /= np.linalg.norm(fora)
    O = M + fora * np.sqrt(R * R - (L / 2) ** 2)    # centro do lado de fora: o arco entra para o canto
    va, vb = A - O, B - O
    ang = float(np.arccos(np.clip(va @ vb / (R * R), -1, 1)))
    eixo = np.cross(va, vb)
    eixo /= np.linalg.norm(eixo)
    out = []
    for k in range(1, n_seg):
        th = ang * k / n_seg
        out.append(O + va * np.cos(th) + np.cross(eixo, va) * np.sin(th) + eixo * (eixo @ va) * (1 - np.cos(th)))
    return out


def contorno(C, u1, u2, p1, p2, a: dict) -> np.ndarray:
    """Contorno da chapa no plano: canto C nas faces, pernas ao longo de u1 e u2, pontas para dentro (p1, p2)."""
    q, D1, D2 = parametros(a), float(a["d1"]), float(a["d2"])
    d3, d4, d5 = float(q["d3"]), float(q["d4"]), float(q["chanfro"])
    A, B = C + u1 * D1, C + u2 * D2
    pts = [C + u2 * d5, C + u1 * d5] if d5 > 0 else [C]
    if d5 >= min(D1, D2):
        raise ValueError("o chanfro do canto tem de ser menor que as pernas")
    if q["forma"] == "triangular":
        pts += [A, B]
    else:
        if d3 >= D2 or d4 >= D1:
            raise ValueError("as pontas (d3, d4) têm de ser menores que a outra perna")
        A3, B4 = A + p1 * d3, B + p2 * d4
        meio = _arco(A3, B4, C, float(q["raio"])) if q["forma"] == "curva" else []
        pts += [A, A3, *meio, B4, B]
    out = [pts[0]]
    for p in pts[1:]:
        if np.linalg.norm(p - out[-1]) > 1e-6:
            out.append(p)
    return np.array(out)


def geometria(m, a: dict) -> dict:
    """{"chapas": [(anel 3D da face de baixo, vetor da espessura)], "analise": triângulo nó–barra 1–barra 2,
    "contorno": contorno no plano das barras, "normal"}."""
    if float(a["d1"]) <= 0 or float(a["d2"]) <= 0 or float(a["espessura"]) <= 0:
        raise ValueError("reforço: pernas e espessura maiores que zero")
    no = a["no"]
    N = np.asarray(m.juntas[no], float)
    f1, f2 = a["barras"]
    u1, u2 = _dir(m, f1, no), _dir(m, f2, no)
    if np.linalg.norm(np.cross(u1, u2)) < 1e-6:
        raise ValueError("as duas barras do reforço estão alinhadas")
    n = _normal(u1, u2)
    p1, p2 = u2 - (u2 @ u1) * u1, u1 - (u1 @ u2) * u2      # dentro do canto, ⟂ a cada barra
    p1, p2 = p1 / np.linalg.norm(p1), p2 / np.linalg.norm(p2)
    S1, S2 = _secao_2d(m, f1, N, n, p1), _secao_2d(m, f2, N, n, p2)
    smin, smax = max(S1[:, 0].min(), S2[:, 0].min()), min(S1[:, 0].max(), S2[:, 0].max())
    H1, H2 = float(S1[:, 1].max()), float(S2[:, 1].max())   # perfil inteiro (casca da análise)
    chapas, cont = [], None
    for s0, s1 in faixas(a, smin, smax):
        h1, h2 = _alcance(S1, s0, s1), _alcance(S2, s0, s1)
        s, _ = np.linalg.lstsq(np.c_[u1, -u2], p2 * h2 - p1 * h1, rcond=None)[0]
        C = N + p1 * h1 + u1 * s                       # encontro das faces dos dois perfis na altura da chapa
        P = contorno(C, u1, u2, p1, p2, a)
        cont = P if cont is None else cont
        chapas.append((P + n * s0, n * (s1 - s0)))
    analise = np.array([N, N + u1 * (H2 + float(a["d1"])), N + u2 * (H1 + float(a["d2"]))])
    return {"chapas": chapas, "analise": analise, "contorno": cont, "normal": n}


def area(P) -> float:
    """Área do contorno plano."""
    c = np.asarray(P, float) - np.asarray(P, float).mean(axis=0)
    return float(np.linalg.norm(np.cross(c, np.roll(c, -1, axis=0)).sum(axis=0))) / 2


def massa(m, a: dict) -> float:
    """Massa das chapas do reforço (kg)."""
    g = geometria(m, a)
    gama = float(m.materiais[a["material"]]["gama"]) if a.get("material") in m.materiais else 7.69729e-5
    return sum(area(anel) * float(np.linalg.norm(v)) for anel, v in g["chapas"]) * gama / 9.80665e-3


# ---- gravar/ler (coluna Forma do .$2k: "chave=valor;...") ---------------------------------------------------
def texto_forma(a: dict) -> str:
    q = parametros(a)
    return ";".join(f"{k}={q[k]:g}" if isinstance(q[k], float) else f"{k}={q[k]}" for k in PADRAO)


def ler_forma(txt) -> dict:
    out = {}
    for par in str(txt or "").split(";"):
        k, _, v = par.partition("=")
        if k in PADRAO and v:
            out[k] = float(v) if isinstance(PADRAO[k], float) else v
    return out
