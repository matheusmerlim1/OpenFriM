"""Desenho das cotas como no SOLIDWORKS: linhas de chamada (com folga na peça e passando um pouco da linha de cota),
linha de cota com setas cheias nas pontas e o valor no meio da linha, girado junto com ela, sem caixa. Tudo em
coordenadas (u, v) do plano do esboço; os tamanhos fixos na tela (setas, folgas) vêm em `px` = tamanho de 1 pixel
no mundo. A posição da cota é o ponto onde o usuário a colocou (c['pos'], 3D) ou um afastamento padrão.

Também decide o tipo da cota entre dois pontos pela posição do clique (como o SOLIDWORKS: acima/abaixo → horizontal,
ao lado → vertical, na diagonal → alinhada)."""
from __future__ import annotations

import math

import numpy as np

from . import esboco_rel as R

SETA = 11.0        # px: comprimento da seta
SETA_L = 4.0       # px: meia largura da seta
FOLGA = 3.0        # px: folga entre a peça e a linha de chamada
PASSA = 6.0        # px: quanto a linha de chamada passa da linha de cota
AFASTA = 34.0      # px: afastamento padrão da linha de cota
TEXTO_ACIMA = 9.0  # px: texto acima da linha de cota quando não cabe nela
LETRA = 7.5        # px: largura média de um caractere (para abrir a linha de cota em volta do texto)


def texto_valor(c: dict) -> str:
    """Valor como o SOLIDWORKS mostra em pt-BR: vírgula decimal, até 3 casas; R/Ø e °."""
    v = float(c["valor"])
    t = f"{v:.3f}".rstrip("0").rstrip(".").replace(".", ",")
    if c["tipo"] in ("angulo", "angulo_eixo"):
        return t + "°"
    return {"raio": "R", "diametro": "Ø"}.get(c["tipo"], "") + t


def _u(d):
    n = float(np.linalg.norm(d))
    return d / n if n > 1e-12 else np.array([1.0, 0.0])


def _perp(d):
    return np.array([-d[1], d[0]])


def _ang_texto(d) -> float:
    """Ângulo do texto (graus) para ficar ao longo de d e legível (entre -90 e 90, vertical lê de baixo p/ cima)."""
    a = math.degrees(math.atan2(d[1], d[0]))
    while a > 90.0 + 1e-6:
        a -= 180.0
    while a <= -90.0 + 1e-6:
        a += 180.0
    return a


def _p2(plano, e, ref):
    return plano.para_2d(np.asarray(R.coord(e, ref), float))


def _alinhada(a, b, d, off, px, txt, pos_txt=None):
    """Cota entre a e b medida na direção d (unitária), linha de cota deslocada `off` na normal n de d."""
    n = _perp(d)
    t0, t1 = float(a @ d), float(b @ d)
    s = float(a @ n) + off                                      # posição da linha de cota na normal
    A, B = t0 * d + s * n, t1 * d + s * n
    sg = 1.0 if off >= 0 else -1.0
    segs = []
    for p in (a, b):                                             # linhas de chamada (da peça até passar da linha)
        h0 = float(p @ n)
        if abs(s - h0) > FOLGA * px:
            dirc = 1.0 if s > h0 else -1.0
            q = p - h0 * n + s * n
            segs.append((p + dirc * FOLGA * px * n, q + dirc * PASSA * px * n))
    meio = (A + B) / 2 if pos_txt is None else pos_txt
    L = float(np.linalg.norm(B - A))
    larg = (len(txt) * LETRA + 10.0) * px
    dd = _u(B - A) if L > 1e-9 else d
    setas = []
    nn = _perp(dd)
    if float(nn @ n) * (1.0 if off >= 0 else -1.0) < 0:
        nn = -nn                                                 # normal para o lado de fora (longe da peça)
    if nn[1] < -1e-9 and abs(dd[0]) > 0.5:
        nn = -nn                                                 # cota horizontal: texto sempre acima da linha
    cabe = larg < L - 2 * SETA * px
    if L > 2 * SETA * px + 2 * px:                               # setas por dentro, apontando para as linhas de chamada
        setas = [(A, -dd), (B, dd)]
        tm = float((meio - A) @ dd)
        if cabe and 0 < tm < L:
            segs += [(A, A + dd * max(tm - larg / 2, 0.0)), (A + dd * min(tm + larg / 2, L), B)]
        else:
            segs.append((A, B))
    else:                                                        # pouco espaço: setas por fora
        setas = [(A, dd), (B, -dd)]
        segs += [(A - dd * 3 * SETA * px, A), (B, B + dd * 3 * SETA * px)]
    del sg
    if not cabe:                                                 # não cabe na linha: texto por cima, linha inteira
        meio = meio + nn * TEXTO_ACIMA * px
    return {"segs": segs, "setas": setas, "texto": txt, "pos": meio, "ang": _ang_texto(dd)}


def _off_padrao(a, b, n, pos, px, lado=1.0):
    if pos is not None:
        return float(pos @ n) - float(a @ n)
    return lado * AFASTA * px


def geometria(m, c: dict, plano, px: float) -> dict | None:
    """{'segs': [(uv, uv)], 'setas': [(ponta uv, direção uv)], 'texto', 'pos': uv do texto, 'ang': graus}."""
    e = m.esboco
    txt = texto_valor(c)
    tipo, refs = c["tipo"], c["refs"]
    pos = None if c.get("pos") is None else plano.para_2d(np.asarray(c["pos"], float))
    try:
        if tipo == "comprimento":
            ln = R.entidade(e, refs[0])
            a, b = plano.para_2d(ln["a"]), plano.para_2d(ln["b"])
            d = _u(b - a)
            n = _perp(d)
            lado = 1.0 if (n[1] > 1e-9 or (abs(n[1]) <= 1e-9 and n[0] < 0)) else -1.0   # acima / à esquerda
            off = _off_padrao(a, b, n, pos, px, lado)
            return _alinhada(a, b, d, off, px, txt, _txt_na_linha(a, b, d, off, pos))
        if tipo in ("distancia", "distancia_h", "distancia_v"):
            a, b = _p2(plano, e, refs[0]), _p2(plano, e, refs[1])
            if tipo == "distancia":
                d = _u(b - a)
            else:
                base = c.get("base")
                if base is not None:
                    w3 = base[1] if tipo == "distancia_h" else base[2]
                    d = _u(plano.para_2d(plano.origem + np.asarray(w3, float)) - plano.para_2d(plano.origem))
                else:
                    d = np.array([1.0, 0.0]) if tipo == "distancia_h" else np.array([0.0, 1.0])
                if float((b - a) @ d) < 0:
                    d = -d
            n = _perp(d)
            if pos is None:
                ref_n = max(float(a @ n), float(b @ n))
                off = ref_n - float(a @ n) + AFASTA * px
            else:
                off = float(pos @ n) - float(a @ n)
            return _alinhada(a, b, d, off, px, txt, _txt_na_linha(a, b, d, off, pos))
        if tipo in ("distancia_ponto_linha", "distancia_linhas"):
            if tipo == "distancia_ponto_linha":
                pref = next(r for r in refs if R.eh_ponto(r))
                lref = next(r for r in refs if not R.eh_ponto(r))
                p = _p2(plano, e, pref)
            else:
                l1 = R.entidade(e, refs[0])
                lref = refs[1]
                p = (plano.para_2d(l1["a"]) + plano.para_2d(l1["b"])) / 2
            ln = R.entidade(e, lref)
            a, b = plano.para_2d(ln["a"]), plano.para_2d(ln["b"])
            t = _u(b - a)
            f = a + float((p - a) @ t) * t                       # pé da perpendicular
            d = _u(p - f)
            n = _perp(d)
            off = _off_padrao(f, p, n, pos, px, 0.0) if pos is not None else 0.0
            g = _alinhada(f, p, d, off, px, txt, _txt_na_linha(f, p, d, off, pos))
            ext = min((a, b), key=lambda q: float(np.linalg.norm(q - f)))
            if float(np.linalg.norm(ext - f)) > FOLGA * px and not (min(a @ t, b @ t) <= f @ t <= max(a @ t, b @ t)):
                g["segs"].append((ext + _u(f - ext) * FOLGA * px, f + _u(f - ext) * PASSA * px))
            return g
        if tipo in ("raio", "diametro"):
            o = R.entidade(e, refs[0])
            ctr, r = plano.para_2d(o["c"]), R.raio(o)
            d = _u(pos - ctr) if pos is not None else _u(np.array([1.0, 1.0]))
            borda = ctr + d * r
            fim = pos if (pos is not None and float(np.linalg.norm(pos - ctr)) > r) else borda + d * 30 * px
            segs = [(ctr if tipo == "raio" else ctr - d * r, fim)]
            setas = [(borda, d)] + ([(ctr - d * r, -d)] if tipo == "diametro" else [])
            return {"segs": segs, "setas": setas, "texto": txt, "pos": fim + d * (len(txt) * LETRA / 2 + 6) * px,
                    "ang": 0.0}
        if tipo in ("angulo", "angulo_eixo"):
            if tipo == "angulo":
                l1, l2 = R.entidade(e, refs[0]), R.entidade(e, refs[1])
                a1, b1 = plano.para_2d(l1["a"]), plano.para_2d(l1["b"])
                a2, b2 = plano.para_2d(l2["a"]), plano.para_2d(l2["b"])
                o = _intersecao(a1, b1, a2, b2)
                if o is None:
                    return None
                d1 = _u(((a1 + b1) / 2) - o) if np.linalg.norm((a1 + b1) / 2 - o) > 1e-6 else _u(b1 - a1)
                d2 = _u(((a2 + b2) / 2) - o) if np.linalg.norm((a2 + b2) / 2 - o) > 1e-6 else _u(b2 - a2)
                segs_ext = []
            else:
                ln = R.entidade(e, refs[0])
                a, b = plano.para_2d(ln["a"]), plano.para_2d(ln["b"])
                o, d2 = a, _u(b - a)
                base = c.get("base")
                d1 = np.array([1.0, 0.0]) if base is None else \
                    _u(plano.para_2d(plano.origem + np.asarray(base[1], float)) - plano.para_2d(plano.origem))
                segs_ext = []
            rr = float(np.linalg.norm(pos - o)) if pos is not None else 45 * px
            t1, t2 = math.atan2(d1[1], d1[0]), math.atan2(d2[1], d2[0])
            dt = (t2 - t1 + math.pi) % (2 * math.pi) - math.pi      # menor giro de d1 até d2
            if tipo == "angulo_eixo":
                segs_ext.append((o, o + d1 * (rr + PASSA * px)))  # referência (eixo u) até passar do arco
            n_arco = max(8, int(abs(dt) / math.radians(6)) + 1)
            T = [t1 + dt * k / n_arco for k in range(n_arco + 1)]
            P = [o + rr * np.array([math.cos(t), math.sin(t)]) for t in T]
            segs = segs_ext + [(P[k], P[k + 1]) for k in range(n_arco)]
            sgn = 1.0 if dt >= 0 else -1.0
            tg = lambda t: np.array([-math.sin(t), math.cos(t)]) * sgn  # noqa: E731
            setas = [(P[0], -tg(T[0])), (P[-1], tg(T[-1]))]
            tm = t1 + dt / 2
            ptxt = o + (rr + 12 * px) * np.array([math.cos(tm), math.sin(tm)])
            return {"segs": segs, "setas": setas, "texto": txt, "pos": ptxt, "ang": 0.0}
    except (KeyError, StopIteration, TypeError, IndexError):
        return None
    return None


def _txt_na_linha(a, b, d, off, pos):
    """Texto na linha de cota: no meio, ou onde o usuário arrastou (projetado na linha). Lugar gravado fora do vão
    da cota (ex.: no pé da coluna, cota posta no plano do piso) → no meio."""
    n = _perp(d)
    s = float(a @ n) + off
    t0, t1 = sorted((float(a @ d), float(b @ d)))
    t = (t0 + t1) / 2
    if pos is not None and t0 + 0.02 * (t1 - t0) < float(pos @ d) < t1 - 0.02 * (t1 - t0):
        t = float(pos @ d)
    return t * d + s * n


def _intersecao(a1, b1, a2, b2):
    d1, d2 = b1 - a1, b2 - a2
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-12:
        return None
    t = ((a2[0] - a1[0]) * d2[1] - (a2[1] - a1[1]) * d2[0]) / den
    return a1 + t * d1


def triangulo_seta(ponta, direcao, px: float):
    """3 vértices (uv) da seta cheia com a ponta em `ponta`, apontando para `direcao`."""
    d = _u(np.asarray(direcao, float))
    n = _perp(d)
    base = np.asarray(ponta, float) - d * SETA * px
    return [np.asarray(ponta, float), base + n * SETA_L * px, base - n * SETA_L * px]


def tipo_pela_posicao(m, refs: list[str], plano, pos_uv, possiveis: list[str]) -> str:
    """Cota entre dois pontos: o lugar do clique escolhe (SOLIDWORKS). Entre as pontas na horizontal → horizontal
    (cota acima/abaixo); entre as pontas na vertical → vertical (cota ao lado); fora das duas faixas → alinhada."""
    if not possiveis:
        raise ValueError("não há cota entre essas entidades")
    if not {"distancia_h", "distancia_v"} & set(possiveis) or len(refs) != 2:
        return possiveis[0]
    e = m.esboco
    a, b = _p2(plano, e, refs[0]), _p2(plano, e, refs[1])
    q = np.asarray(pos_uv, float)
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    dentro_u = lo[0] <= q[0] <= hi[0]
    dentro_v = lo[1] <= q[1] <= hi[1]
    if dentro_u and not dentro_v and "distancia_h" in possiveis and hi[0] - lo[0] > 1e-6:
        return "distancia_h"
    if dentro_v and not dentro_u and "distancia_v" in possiveis and hi[1] - lo[1] > 1e-6:
        return "distancia_v"
    if "distancia" in possiveis:
        return "distancia"
    return possiveis[0]


def tipo_e_refs(m, refs: list[str], plano, pos_uv) -> tuple[str, list[str]]:
    """Cota inteligente: (tipo, referências) conforme o lugar do cursor, como no SOLIDWORKS. Linha sozinha: cursor
    acima/abaixo da linha → horizontal (largura), ao lado → vertical (altura), perto dela/na diagonal → comprimento
    (alinhada); linha já horizontal ou vertical → sempre comprimento. Arco: raio ou diâmetro. Dois pontos: idem pela
    posição. Demais pares: a cota possível."""
    e = m.esboco
    if len(refs) == 1 and refs[0][0] == "A" and "." not in refs[0]:
        return ("diametro" if R.entidade(e, refs[0]).get("circulo") else "raio"), list(refs)
    if len(refs) == 1 and refs[0][0] == "L" and "." not in refs[0]:
        pts = [refs[0] + ".a", refs[0] + ".b"]
        a, b = _p2(plano, e, pts[0]), _p2(plano, e, pts[1])
        d = b - a
        if min(abs(d[0]), abs(d[1])) <= 1e-6 * max(1.0, float(np.linalg.norm(d))):
            return "comprimento", list(refs)
        t = tipo_pela_posicao(m, pts, plano, pos_uv, ["distancia", "distancia_h", "distancia_v"])
        return ("comprimento", list(refs)) if t == "distancia" else (t, pts)
    return tipo_pela_posicao(m, refs, plano, pos_uv, R.cotas_possiveis(m, refs)), list(refs)


def _pts_refs(e, refs) -> list:
    """Pontos 3D das referências da cota: pontas das linhas, pontos, centros de arco."""
    pts = []
    for r in refs:
        if R.eh_ponto(r):
            pts.append(np.asarray(R.coord(e, r), float))
            continue
        o = R.entidade(e, r) or {}
        if "a" in o:
            pts += [np.asarray(o["a"], float), np.asarray(o["b"], float)]
        elif "c" in o:
            pts.append(np.asarray(o["c"], float))
    return pts


def no_plano(m, refs, plano, tol: float = 1e-3) -> bool:
    """Todas as referências da cota (pontas, pontos, centros) estão no plano? Referência apagada conta como sim."""
    try:
        pts = _pts_refs(m.esboco, refs)
    except Exception:  # noqa: BLE001
        return True
    return all(abs(plano.distancia(q)) <= tol for q in pts)


def plano_cota(m, refs, base, pos=None):
    """Esboço 3D: plano em que a cota é desenhada — passa pela própria entidade (a cota sai da linha, não da
    projeção dela no plano base). Com `pos` (onde a cota foi posta, sempre no plano dela): o plano que contém a
    entidade e o `pos` — o Tab não gira cotas já feitas. Sem ele: entidade paralela ao plano base → o plano base
    levado até a entidade; fora disso, o plano que contém a entidade (e as demais referências) ou o eixo do plano
    base mais perpendicular a ela."""
    from .esboco_modelo.planos import Plano
    try:
        pts = _pts_refs(m.esboco, refs)
    except Exception:  # noqa: BLE001 — referência apagada: fica no plano base
        pts = []
    if not pts or base is None:
        return base
    p0 = pts[0]
    u = next((q - p0 for q in pts[1:] if np.linalg.norm(q - p0) > 1e-6), None)
    normal = None
    if pos is not None and u is not None:
        w = np.asarray(pos, float) - p0
        w = w - float(w @ u) / float(u @ u) * u
        if np.linalg.norm(w) > 1e-6:
            normal = np.cross(u, w)
    n = base.normal
    levado = Plano(base.nome, base.origem + n * float((p0 - base.origem) @ n), base.u, base.v)
    if normal is not None:
        nn = normal / np.linalg.norm(normal)
        if abs(float(n @ nn)) > 1 - 1e-9:                   # mesmo plano do base: mantém os eixos dele
            return levado
        uu = u / np.linalg.norm(u)
        return Plano(base.nome, p0, uu, np.cross(nn, uu))
    if u is None:
        return levado
    u = u / np.linalg.norm(u)
    for q in pts[2:]:
        w = (q - p0) - float((q - p0) @ u) * u
        if np.linalg.norm(w) > 1e-6:
            v = w / np.linalg.norm(w)
            if abs(float(u @ n)) < 1e-6 and abs(float(v @ n)) < 1e-6:
                return levado
            return Plano(base.nome, p0, u, v)
    if abs(float(u @ n)) < 1e-6:
        return levado
    w = max((a - float(a @ u) * u for a in (base.u, base.v)), key=lambda x: float(np.linalg.norm(x)))
    return Plano(base.nome, p0, u, w / np.linalg.norm(w))
