"""Anotações da prancha geral (folha "geral", nucleo/detalhe/geral): malha de eixos com bolhas, níveis com nome,
cadeia parcial dos nós do banzo e rótulos das barras. Entram como cotas (mesmo id estável, arrastar, ocultar,
desfazer — nucleo/detalhe/estado "cotas"):
    gx  — eixos verticais da vista (posições "pos" em x): linha traço-ponto e bolha em cima, a "lado" mm da borda
    gy  — eixos horizontais (posições em y): bolha à esquerda
    hs  — cota horizontal em cima da vista (vão entre nós do banzo)
    rot — rótulos das barras (item da lista e comprimento) ao longo de cada barra
    el com "nome" — nível: triângulo, cota em metros (+6,00) e o nome embaixo (TOPO DO PILAR …)
Os eixos são os de nucleo/detalhe/cotas.pontos_eixo: números na direção com mais eixos (empate: a mais comprida),
letras na outra. Texto da cota de eixos editado ("1, 2, 3") troca os rótulos das bolhas."""
from __future__ import annotations

import math

import numpy as np

from nucleo import idioma as I
from nucleo.detalhe import cotas as C, projecao as P

TIPOS = ("gx", "gy", "hs", "rot")
R_BOLHA = 3.5
H_BOLHA = 3.0
H_ROT = 1.8
PERNA_EIXO = 300.0                   # mm: nó a menos disto do eixo da grade = perna do pilar treliçado (sai da cadeia)
TRACO = (8.0, 1.2, 0.4, 1.2)        # traço-ponto (mm de papel): traço, vão, ponto, vão
# arrastar (dx, dy no papel) → quanto muda o "lado" de cada tipo de cota (nucleo/detalhe/cotas e este)
ARRASTO = {"h": lambda dx, dy: -dy, "v": lambda dx, dy: -dx, "el": lambda dx, dy: dx, "hs": lambda dx, dy: dy,
           "gx": lambda dx, dy: dy, "gy": lambda dx, dy: -dx, "rot": lambda dx, dy: 0.0}


def letras(n: int) -> list[str]:
    """A, B, …, Z, A1, B1, … (sem I e O, que se confundem com 1 e 0)."""
    ab = [c for c in "ABCDEFGHJKLMNPQRSTUVWXYZ"]
    return [ab[k % len(ab)] + (str(k // len(ab)) if k >= len(ab) else "") for k in range(n)]


def rotulos(m, barras) -> dict:
    """{"x": [(posição X, rótulo)], "y": [(posição Y, rótulo)]} dos eixos do modelo (pés dos pilares)."""
    pts = C.pontos_eixo(m, barras)
    if not pts:
        return {"x": [], "y": []}
    nos = np.array([m.juntas[n] for f in barras for n in (m.barras[f]["i"], m.barras[f]["j"])], float)
    ext = nos.max(axis=0) - nos.min(axis=0)
    pa = np.asarray(pts, float)
    xs, ys = C.eixos(pa[:, 0], ext[0]), C.eixos(pa[:, 1], ext[1])
    num_x = len(xs) > len(ys) or (len(xs) == len(ys) and ext[0] >= ext[1])
    nx = [str(k + 1) for k in range(len(xs))] if num_x else letras(len(xs))
    ny = letras(len(ys)) if num_x else [str(k + 1) for k in range(len(ys))]
    return {"x": list(zip(xs, nx)), "y": list(zip(ys, ny)), "numeros": "x" if num_x else "y"}


def grade(vnome: str, vid: str, rot: dict, lado_x: float, lado_y: float) -> list[dict]:
    """Cotas de eixos da vista: as posições do modelo que caem na horizontal (gx) ou na vertical (gy) dela."""
    r, u = P.base(vnome)
    out = []
    for k, d in (("x", (1.0, 0, 0)), ("y", (0, 1.0, 0))):
        if not rot.get(k):
            continue
        for tipo, vec, lado in (("gx", r, lado_x), ("gy", u, lado_y)):
            s = float(np.dot(vec, d))
            if abs(s) < 0.999:
                continue
            ps = sorted((s * p, t) for p, t in rot[k])
            out.append({"id": f"{vid}:{tipo}", "tipo": tipo, "pos": [p for p, _ in ps],
                        "rotulos": [t for _, t in ps], "a": ps[0][0], "b": ps[-1][0], "lado": lado,
                        "texto": ", ".join(t for _, t in ps)})
    return out


def texto_m(z: float) -> str:
    """Nível em metros como na planta: ±0,00 · +6,00 · -1,25."""
    if abs(z) < 0.5:
        return "±0" + I.decimal() + "00"
    t = f"{z / 1000:+.3f}"                                # exato em mm: +6,68 · +4,584 (nunca arredonda)
    return (t[:-1] if t.endswith("0") else t).replace(".", I.decimal())


def niveis_nomeados(m, barras) -> list[tuple[float, str]]:
    """(Z, nome) — nucleo/detalhe/niveis: base, topo dos pilares, banzos das treliças, cumeeira."""
    from nucleo.detalhe import niveis as NV
    return NV.nomeados(m, barras)


def niveis(m, vid: str, barras) -> list[dict]:
    """EL dos níveis da vista com o nome do nível no MODELO (o mesmo em todas as vistas: o pórtico e a lateral não
    dão nomes diferentes ao mesmo Z)."""
    nomes = {round(z): nome for z, nome in niveis_nomeados(m, list(m.barras))}
    proprios = dict(niveis_nomeados(m, barras))
    for z in C.niveis(m, barras):                    # nível da vista que só tem nome no modelo (banzo inferior)
        if round(z) in nomes and not any(abs(z - p) <= C.TOL for p in proprios):
            proprios[float(round(z))] = nomes[round(z)]
    out = []
    for z, nome in sorted(proprios.items()):
        nome = nomes.get(round(z), nome)
        out.append({"id": f"{vid}:el:{z:.0f}", "tipo": "el", "a": z, "b": z, "lado": C.PASSO, "texto": texto_m(z),
                    "nome": " / ".join(I.t(p) for p in nome.split(" / ")) if nome else ""})
    return out


def parciais(m, vg, vid: str, lado: float, maximo: int = 24, eixos_h=()) -> list[dict]:
    """Cadeia em cima da vista entre os nós (x distintos, os a menos de 1 % da largura juntos) — os vãos do banzo da
    treliça; vãos iguais seguidos viram uma cota só ("6 × 250 = 1500"). Com os eixos da grade (eixos_h), a cadeia
    fecha NO EIXO: as pernas do pilar treliçado (a menos de PERNA_EIXO do eixo) saem e o eixo entra; cada cota
    leva a extensão até o nó mais alto dela ("pa", "pb"). Nada se forem só os eixos ou muitos trechos."""
    pts = np.asarray(vg.eixos, float).reshape(-1, 2)
    xs = C.eixos([float(p[0]) for p in pts], 0.01 / 0.06 * max(vg.largura, 1.0))
    es: list = []
    if eixos_h and xs:
        es = [float(e) for e in eixos_h if xs[0] - C.TOL <= e <= xs[-1] + C.TOL]
        xs = sorted({round(x, 3) for x in xs if all(abs(x - e) > PERNA_EIXO for e in es)} | set(es))
    if len(xs) < 3:
        return []
    vaos: list = []                                       # [início, fim, nº de vãos, vão]
    eixo = set(xs) & set(es) if eixos_h else set()
    for a, b in zip(xs[:-1], xs[1:]):
        if vaos and abs((b - a) - vaos[-1][3]) <= 2.0 and a not in eixo:      # nunca junta através de um eixo
            vaos[-1][1] = b
            vaos[-1][2] += 1
        else:
            vaos.append([a, b, 1, b - a])
    if len(vaos) > maximo or len(vaos) < 2:
        return []
    def topo(x):
        perto = pts[np.abs(pts[:, 0] - x) <= C.TOL]
        if not len(perto) and x in eixo:                  # eixo do pilar treliçado: até o topo das pernas
            perto = pts[np.abs(pts[:, 0] - x) <= PERNA_EIXO]
        return float(perto[:, 1].max()) if len(perto) else None
    out = []
    for k, (a, b, n, v) in enumerate(vaos):
        c = {"id": f"{vid}:hs:{a:.0f}:{b:.0f}", "tipo": "hs", "a": a, "b": b, "lado": lado, "k": k,
             "texto": f"{n} × {v:.0f} = {b - a:.0f}" if n > 1 else f"{v:.0f}"}
        for k, x in (("pa", a), ("pb", b)):
            if topo(x) is not None:
                c[k] = topo(x)
        out.append(c)
    return out


def rotulos_barras(m, vg, vid: str, por_barra: dict) -> dict | None:
    """Um texto por peça (nº do item da lista de corte e comprimento em m; a peça contínua — banzo, pilar — é uma
    só, como na lista) — opção "Rótulos das barras"."""
    from nucleo.lista_material import pecas
    idx = {f: k for k, f in enumerate(vg.barras)}
    its, feitas = [], set()
    for g in pecas(m, "continuo"):
        ks = [idx[f] for f in g if f in idx]
        if not ks or g[0] in feitas:
            continue
        feitas.update(g)
        pts = vg.eixos[ks].reshape(-1, 2)
        L = sum(float(np.linalg.norm(np.asarray(m.juntas[m.barras[f]["j"]], float)
                                     - np.asarray(m.juntas[m.barras[f]["i"]], float))) for f in g)
        a = vg.eixos[ks[0]][1] - vg.eixos[ks[0]][0]
        s = pts @ (a / (np.linalg.norm(a) or 1.0))
        (x1, y1), (x2, y2) = pts[int(np.argmin(s))], pts[int(np.argmax(s))]
        n = por_barra.get(g[0])
        t = (f"{n}  " if n is not None else "") + f"{L / 1000:.2f} m".replace(".", I.decimal())
        its.append((float(x1), float(y1), float(x2), float(y2), t))
    if not its:
        return None
    return {"id": f"{vid}:rot", "tipo": "rot", "itens": its, "a": 0.0, "b": 0.0, "lado": 1.2, "texto": ""}


# ---- desenho -------------------------------------------------------------------------------------------------------
def tracejado(x1, y1, x2, y2, w: float = 0.13) -> tuple | None:
    """Linha traço-ponto (eixo da malha) — primitiva "le" (a pintura e o DXF fazem o traço-ponto)."""
    if math.hypot(x2 - x1, y2 - y1) < 1e-6:
        return None
    return ("le", np.array([[[x1, y1], [x2, y2]]], float), w)


def _bolha(x, y, t) -> list:
    return [("c", x, y, R_BOLHA, 0.25), ("t", x, y, H_BOLHA, t, "cm", 0.0)]


def _rotulos_editados(c) -> list:
    t = [s.strip() for s in str(c.get("texto") or "").split(",")]
    return t if len(t) == len(c["pos"]) and all(t) else list(c["rotulos"])


def prims(c: dict, hw: float, hh: float, escala: float, cx: float, cy: float) -> list:
    """Primitivas (papel, relativo ao centro da vista) dos tipos deste módulo."""
    tp, lado = c["tipo"], float(c["lado"])
    out: list = []
    if tp in ("gx", "gy"):
        for p, t in zip(c["pos"], _rotulos_editados(c)):
            if tp == "gx":
                x = (p - cx) / escala
                ln = tracejado(x, -hh - 3.0, x, hh + lado)
                out += ([ln] if ln else []) + _bolha(x, hh + lado + R_BOLHA, t)
            else:
                y = (p - cy) / escala
                ln = tracejado(hw + 3.0, y, -hw - lado, y)
                out += ([ln] if ln else []) + _bolha(-hw - lado - R_BOLHA, y, t)
        return out
    if tp == "hs":
        from nucleo.detalhe.conferir_textos import H_MIN_PADRAO as H_MIN
        from nucleo.detalhe.primitivas import FINA, H_COTA, SETA, _seta
        a, b = (c["a"] - cx) / escala, (c["b"] - cx) / escala
        pos = hh + lado
        fora = abs(b - a) < 2.4 * SETA
        for v, s, k in ((a, -1.0, "pa"), (b, 1.0, "pb")):      # extensão do nó (pa/pb) até além da cota
            y0 = (float(c[k]) - cy) / escala + 1.5 if c.get(k) is not None else hh + 1.0
            out += [("l", v, min(y0, pos - 1.0), v, pos + 1.5, FINA), _seta(v, pos, -s if fora else s, 0.0)]
        h = min(H_COTA, max(H_MIN, abs(b - a) / max(1, len(c["texto"])) * 1.6))      # nunca < 2 mm (29/dez)
        sobe = (h + 1.0) * (int(c.get("k", 0)) % 2) if 0.62 * h * len(c["texto"]) > abs(b - a) - 1.0 else 0.0
        return out + [("l", a, pos, b, pos, FINA), ("t", (a + b) / 2, pos + 0.7 + sobe, h, c["texto"], "cb", 0.0)]
    if tp == "rot":
        postos: list = []                                  # (x, y, texto) já escritos: peças sobrepostas na vista
        for x1, y1, x2, y2, t in c["itens"]:
            p1 = ((x1 - cx) / escala, (y1 - cy) / escala)
            p2 = ((x2 - cx) / escala, (y2 - cy) / escala)
            L = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            if L < 0.62 * H_ROT * len(t) + 2.0:          # o texto não cabe ao longo da barra
                continue
            ang = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
            if ang > 90.0001 or ang < -89.9999:
                ang += -180.0 if ang > 0 else 180.0
            nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))
            mx, my = (p1[0] + p2[0]) / 2 + nx * lado, (p1[1] + p2[1]) / 2 + ny * lado
            if any(tt == t and math.hypot(mx - xx, my - yy) < 4 * H_ROT for xx, yy, tt in postos):
                continue
            postos.append((mx, my, t))
            out.append(("t", mx, my, H_ROT, t, "cb", ang))
        return out
    return out
